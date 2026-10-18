import os
import sys
import json
from unittest.mock import patch, MagicMock
from fastapi.testclient import TestClient

from backend.main import app
from backend.database import SessionLocal
from backend.models import Student, StudyMaterial, Conversation, ConversationMessage

client = TestClient(app)

def log_test(title, passed, extra=""):
    tag = "[PASS]" if passed else "[FAIL]"
    print(f"{tag} {title} - {extra}")
    return passed

def run_tests():
    print("\n==================================================")
    print("RUNNING SUBJECT-BASED STUDY MATERIAL SELECTION TESTS")
    print("==================================================")

    all_passed = True
    pwd = "password123"

    # Setup student 1 with multiple subjects: GAN, RM, AWP, MATH
    res1 = client.post("/students", json={
        "name": "Subject Selection Student",
        "email": "subject_select_test@example.com",
        "password": pwd,
        "course": "B.Tech",
        "branch": "CSE",
        "year": 4,
        "semester": 8,
        "subjects": ["GAN", "RM", "AWP", "MATH"]
    })
    if res1.status_code == 400:
        res1 = client.post("/students/login", json={
            "email": "subject_select_test@example.com",
            "password": pwd
        })
    token1 = res1.json().get("token")
    student1_id = res1.json().get("student", {}).get("id")
    headers1 = {"Authorization": f"Bearer {token1}"}

    # Setup student 2 (for isolation check)
    res2 = client.post("/students", json={
        "name": "Isolation Test Student",
        "email": "isolation_test_student@example.com",
        "password": pwd,
        "course": "B.Tech",
        "branch": "CSE",
        "year": 4,
        "semester": 8,
        "subjects": ["GAN", "RM"]
    })
    if res2.status_code == 400:
        res2 = client.post("/students/login", json={
            "email": "isolation_test_student@example.com",
            "password": pwd
        })
    token2 = res2.json().get("token")
    student2_id = res2.json().get("student", {}).get("id")
    headers2 = {"Authorization": f"Bearer {token2}"}

    db = SessionLocal()
    try:
        # Clean existing test materials for this student
        db.query(StudyMaterial).filter(StudyMaterial.student_id.in_([student1_id, student2_id])).delete(synchronize_session=False)
        db.query(Conversation).filter(Conversation.student_id.in_([student1_id, student2_id])).delete(synchronize_session=False)
        db.commit()

        # Seed materials for student 1:
        # Subject "GAN": 2 PDFs ("GAN_Intro.pdf", "GAN_Advanced.pdf")
        # Subject "RM": 1 PDF ("RM_Basics.pdf")
        # Subject "AWP": 1 PDF ("AWP_Web.pdf")
        # Subject "MATH": 0 PDFs
        m_gan1 = StudyMaterial(student_id=student1_id, filename="GAN_Intro.pdf", path="dummy/path/GAN_Intro.pdf", pages=10, subject="GAN")
        m_gan2 = StudyMaterial(student_id=student1_id, filename="GAN_Advanced.pdf", path="dummy/path/GAN_Advanced.pdf", pages=15, subject="GAN")
        m_rm1 = StudyMaterial(student_id=student1_id, filename="RM_Basics.pdf", path="dummy/path/RM_Basics.pdf", pages=8, subject="RM")
        m_awp1 = StudyMaterial(student_id=student1_id, filename="AWP_Web.pdf", path="dummy/path/AWP_Web.pdf", pages=12, subject="AWP")

        # Material for student 2:
        m_other = StudyMaterial(student_id=student2_id, filename="Student2_Secret.pdf", path="dummy/path/Student2_Secret.pdf", pages=5, subject="GAN")

        db.add_all([m_gan1, m_gan2, m_rm1, m_awp1, m_other])
        db.commit()

        # -------------------------------------------------------------
        # Test 1: Fetch materials API returns materials with correct subjects
        # -------------------------------------------------------------
        res_mats = client.get(f"/study-materials?student_id={student1_id}", headers=headers1)
        mats_data = res_mats.json().get("materials", [])
        gan_mats = [m for m in mats_data if m["subject"] == "GAN"]
        rm_mats = [m for m in mats_data if m["subject"] == "RM"]
        awp_mats = [m for m in mats_data if m["subject"] == "AWP"]
        math_mats = [m for m in mats_data if m["subject"] == "MATH"]

        t1_ok = (len(gan_mats) == 2 and len(rm_mats) == 1 and len(awp_mats) == 1 and len(math_mats) == 0)
        all_passed &= log_test("1. Materials filtered by subject match assigned counts", t1_ok, f"GAN: {len(gan_mats)}, RM: {len(rm_mats)}, AWP: {len(awp_mats)}, MATH: {len(math_mats)}")

        # -------------------------------------------------------------
        # Test 2: Mismatched Subject & Material is rejected by Backend
        # If student selects RM but passes GAN's PDF, backend must reject with 400
        # -------------------------------------------------------------
        res_mismatch = client.post(
            f"/ask-ai?question=What+is+GAN&material=GAN_Intro.pdf&subject=RM&student_id={student1_id}",
            headers=headers1
        )
        t2_ok = res_mismatch.status_code == 400 and "assigned to a different subject" in res_mismatch.json().get("detail", "")
        all_passed &= log_test("2. Backend rejects mismatched Subject and PDF with 400", t2_ok, f"Status: {res_mismatch.status_code}, Detail: {res_mismatch.json().get('detail')}")

        # -------------------------------------------------------------
        # Test 3: Correct Subject & Material is accepted by Backend
        # -------------------------------------------------------------
        with patch("backend.main.build_knowledge_base") as mock_kb, \
             patch("backend.main.ask_question") as mock_ask:
            mock_ask.return_value = {
                "answer": "Research Methodology is systematic investigation.",
                "question": "What is RM",
                "sources": [{"text": "RM intro", "score": 0.9}]
            }
            res_correct = client.post(
                f"/ask-ai?question=What+is+RM&material=RM_Basics.pdf&subject=RM&student_id={student1_id}",
                headers=headers1
            )
            t3_ok = res_correct.status_code == 200 and res_correct.json().get("status") == "success"
            conv_id1 = res_correct.json().get("conversation_id")
            all_passed &= log_test("3. Backend accepts correctly paired Subject and PDF", t3_ok, f"Conv ID: {conv_id1}, Status: {res_correct.status_code}")

        # -------------------------------------------------------------
        # Test 4: Switching to Subject B (AWP) creates/uses AWP material correctly
        # -------------------------------------------------------------
        with patch("backend.main.build_knowledge_base") as mock_kb, \
             patch("backend.main.ask_question") as mock_ask:
            mock_ask.return_value = {
                "answer": "AWP covers Advanced Web Programming with React.",
                "question": "What is AWP",
                "sources": [{"text": "AWP intro", "score": 0.9}]
            }
            res_awp = client.post(
                f"/ask-ai?question=What+is+AWP&material=AWP_Web.pdf&subject=AWP&student_id={student1_id}",
                headers=headers1
            )
            t4_ok = res_awp.status_code == 200 and res_awp.json().get("status") == "success"
            conv_id2 = res_awp.json().get("conversation_id")
            all_passed &= log_test("4. Switching to AWP with AWP_Web.pdf succeeds", t4_ok, f"Conv ID: {conv_id2}, Status: {res_awp.status_code}")

        # -------------------------------------------------------------
        # Test 5: Verify Conversation records store accurate subject and material
        # -------------------------------------------------------------
        c_rm = db.query(Conversation).filter(Conversation.id == conv_id1).first()
        c_awp = db.query(Conversation).filter(Conversation.id == conv_id2).first()
        t5_ok = (c_rm and c_awp and c_rm.subject == "RM" and c_rm.material == "RM_Basics.pdf" and
                 c_awp.subject == "AWP" and c_awp.material == "AWP_Web.pdf")
        all_passed &= log_test("5. Conversations store exact subject and material", t5_ok, f"c_rm: ({getattr(c_rm, 'subject', None)}, {getattr(c_rm, 'material', None)}), c_awp: ({getattr(c_awp, 'subject', None)}, {getattr(c_awp, 'material', None)})")

        # -------------------------------------------------------------
        # Test 6: Switching back to Conversation 1 restores RM context for follow-up
        # -------------------------------------------------------------
        with patch("backend.main.build_knowledge_base") as mock_kb, \
             patch("backend.main.ask_question") as mock_ask:
            mock_ask.return_value = {
                "answer": "Systematic sampling is a statistical method.",
                "question": "Give an example",
                "sources": [{"text": "Sampling", "score": 0.85}]
            }
            res_followup = client.post(
                f"/ask-ai?question=Give+an+example&material={c_rm.material}&subject={c_rm.subject}&conversation_id={conv_id1}&student_id={student1_id}",
                headers=headers1
            )
            t6_ok = res_followup.status_code == 200 and res_followup.json().get("conversation_id") == conv_id1
            all_passed &= log_test("6. Follow-up query in existing RM conversation works seamlessly", t6_ok, f"Conv ID: {conv_id1}")

        # -------------------------------------------------------------
        # Test 7: Multiple PDFs under one subject (GAN_Intro vs GAN_Advanced)
        # -------------------------------------------------------------
        with patch("backend.main.build_knowledge_base") as mock_kb, \
             patch("backend.main.ask_question") as mock_ask:
            mock_ask.return_value = {
                "answer": "Generative Adversarial Networks contain Generator and Discriminator.",
                "question": "What is GAN",
                "sources": []
            }
            res_gan1 = client.post(
                f"/ask-ai?question=What+is+GAN&material=GAN_Intro.pdf&subject=GAN&student_id={student1_id}",
                headers=headers1
            )
            mock_ask.return_value = {
                "answer": "Wasserstein GAN improves training stability.",
                "question": "What is WGAN",
                "sources": []
            }
            res_gan2 = client.post(
                f"/ask-ai?question=What+is+WGAN&material=GAN_Advanced.pdf&subject=GAN&student_id={student1_id}",
                headers=headers1
            )
            t7_ok = (res_gan1.status_code == 200 and res_gan2.status_code == 200 and
                     res_gan1.json().get("conversation_id") != res_gan2.json().get("conversation_id"))
            all_passed &= log_test("7. Multiple PDFs under GAN can each be queried separately", t7_ok, f"Both queries succeeded")

        # -------------------------------------------------------------
        # Test 8: Subject with 0 PDFs (MATH) cannot query /ask-ai with empty material
        # -------------------------------------------------------------
        res_empty = client.post(
            f"/ask-ai?question=What+is+calculus&material=&subject=MATH&student_id={student1_id}",
            headers=headers1
        )
        t8_ok = res_empty.status_code == 404 or res_empty.status_code == 400
        all_passed &= log_test("8. Querying subject with no study material is safely prevented", t8_ok, f"Status: {res_empty.status_code}")

        # -------------------------------------------------------------
        # Test 9: Cross-student PDF access is blocked
        # Student 1 cannot query Student 2's PDF
        # -------------------------------------------------------------
        res_cross = client.post(
            f"/ask-ai?question=Steal+data&material=Student2_Secret.pdf&subject=GAN&student_id={student1_id}",
            headers=headers1
        )
        t9_ok = res_cross.status_code == 404
        all_passed &= log_test("9. Cross-student study material query rejected with 404", t9_ok, f"Status: {res_cross.status_code}")

        # -------------------------------------------------------------
        # Test 10: RAG retrieval uses exact file_path of selected PDF
        # -------------------------------------------------------------
        with patch("backend.main.build_knowledge_base") as mock_kb, \
             patch("backend.main.ask_question") as mock_ask:
            mock_ask.return_value = {"answer": "Verified correct path.", "question": "Check path"}
            client.post(
                f"/ask-ai?question=Check+path&material=AWP_Web.pdf&subject=AWP&student_id={student1_id}",
                headers=headers1
            )
            # Inspect argument passed to mock_kb
            called_path = mock_kb.call_args[0][0]
            t10_ok = (called_path == "dummy/path/AWP_Web.pdf")
            all_passed &= log_test("10. RAG pipeline is called with exact file_path of selected PDF", t10_ok, f"Called path: {called_path}")
            all_passed &= log_test("10. RAG pipeline is called with exact file_path of selected PDF", t10_ok, f"Called path: {called_path}")

    finally:
        db.close()

    print("==================================================")
    if all_passed:
        print("ALL SUBJECT-BASED STUDY MATERIAL TESTS PASSED! [OK]")
    else:
        print("SOME TESTS FAILED! [FAIL]")
    print("==================================================\n")
    return all_passed

if __name__ == "__main__":
    success = run_tests()
    sys.exit(0 if success else 1)
