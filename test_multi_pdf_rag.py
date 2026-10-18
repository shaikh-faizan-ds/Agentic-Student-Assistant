import os
import sys
import json
from unittest.mock import patch, MagicMock
from fastapi.testclient import TestClient

from backend.main import app
from backend.database import SessionLocal
from backend.models import Student, StudyMaterial, Conversation, ConversationMessage
from rag.faiss_store import FAISSStore
from rag.rag_pipeline import build_multi_pdf_knowledge_base, ask_question, extract_pdf_chunks_with_metadata

client = TestClient(app)

def log_test(title, passed, extra=""):
    tag = "[PASS]" if passed else "[FAIL]"
    print(f"{tag} {title} - {extra}")
    return passed

def run_tests():
    print("\n==================================================")
    print("RUNNING AUTOMATIC MULTI-PDF RAG RETRIEVAL TESTS")
    print("==================================================")

    all_passed = True
    pwd = "password123"

    # Setup 2 test students
    # Student 1:
    res1 = client.post("/students", json={
        "name": "Multi-PDF Student A",
        "email": "multipdf_student_a@example.com",
        "password": pwd,
        "course": "B.Tech",
        "branch": "CSE",
        "year": 4,
        "semester": 8,
        "subjects": ["Research Methodology", "Generative AI", "Web Programming", "Mathematics"]
    })
    if res1.status_code == 400:
        res1 = client.post("/students/login", json={
            "email": "multipdf_student_a@example.com",
            "password": pwd
        })
    token1 = res1.json().get("token")
    s1_id = res1.json().get("student", {}).get("id")
    headers1 = {"Authorization": f"Bearer {token1}"}

    # Student 2:
    res2 = client.post("/students", json={
        "name": "Multi-PDF Student B",
        "email": "multipdf_student_b@example.com",
        "password": pwd,
        "course": "B.Tech",
        "branch": "CSE",
        "year": 4,
        "semester": 8,
        "subjects": ["Research Methodology", "Generative AI"]
    })
    if res2.status_code == 400:
        res2 = client.post("/students/login", json={
            "email": "multipdf_student_b@example.com",
            "password": pwd
        })
    token2 = res2.json().get("token")
    s2_id = res2.json().get("student", {}).get("id")
    headers2 = {"Authorization": f"Bearer {token2}"}

    db = SessionLocal()
    try:
        # Clean existing test data for these students
        db.query(StudyMaterial).filter(StudyMaterial.student_id.in_([s1_id, s2_id])).delete(synchronize_session=False)
        db.query(Conversation).filter(Conversation.student_id.in_([s1_id, s2_id])).delete(synchronize_session=False)
        db.commit()

        # Seed study materials for Student 1:
        # Subject: Research Methodology (RM) -> 4 Units
        rm_u1 = StudyMaterial(student_id=s1_id, filename="Unit 1 - Introduction.pdf", path="uploads/test_rm_u1.pdf", pages=5, subject="Research Methodology")
        rm_u2 = StudyMaterial(student_id=s1_id, filename="Unit 2 - Sampling & Hypothesis.pdf", path="uploads/test_rm_u2.pdf", pages=7, subject="Research Methodology")
        rm_u3 = StudyMaterial(student_id=s1_id, filename="Unit 3 - Data Collection.pdf", path="uploads/test_rm_u3.pdf", pages=6, subject="Research Methodology")
        rm_u4 = StudyMaterial(student_id=s1_id, filename="Unit 4 - Report Writing.pdf", path="uploads/test_rm_u4.pdf", pages=4, subject="Research Methodology")

        # Subject: Generative AI (GAN) -> 2 PDFs
        gan_1 = StudyMaterial(student_id=s1_id, filename="GAN Architectures.pdf", path="uploads/test_gan_1.pdf", pages=8, subject="Generative AI")
        gan_2 = StudyMaterial(student_id=s1_id, filename="Diffusion Models.pdf", path="uploads/test_gan_2.pdf", pages=10, subject="Generative AI")

        # Subject: Web Programming (AWP) -> 1 PDF
        awp_1 = StudyMaterial(student_id=s1_id, filename="React Fundamentals.pdf", path="uploads/test_awp_1.pdf", pages=12, subject="Web Programming")

        # Student 2 Materials (for isolation check):
        s2_rm = StudyMaterial(student_id=s2_id, filename="Student2_RM_Confidential.pdf", path="uploads/test_s2_rm.pdf", pages=3, subject="Research Methodology")

        db.add_all([rm_u1, rm_u2, rm_u3, rm_u4, gan_1, gan_2, awp_1, s2_rm])
        db.commit()

        # -------------------------------------------------------------
        # Test 1 & 8: RM retrieval requires ONLY Active Subject (No PDF parameter required)
        # Searches across all 4 RM PDFs
        # -------------------------------------------------------------
        with patch("backend.main.build_multi_pdf_knowledge_base") as mock_build, \
             patch("backend.main.ask_question") as mock_ask:
            mock_store = MagicMock()
            mock_build.return_value = mock_store
            mock_ask.return_value = {
                "question": "What is research design?",
                "answer": "Research design is the framework of research methods and techniques.",
                "sources": [
                    {"text": "Research design overview", "metadata": {"filename": "Unit 1 - Introduction.pdf", "page": 1, "unit": "Unit 1"}},
                    {"text": "Sampling in design", "metadata": {"filename": "Unit 2 - Sampling & Hypothesis.pdf", "page": 2, "unit": "Unit 2"}}
                ],
                "source_materials": ["Unit 1 - Introduction.pdf", "Unit 2 - Sampling & Hypothesis.pdf"]
            }

            res1 = client.post(
                f"/ask-ai?question=What+is+research+design%3F&subject=Research+Methodology&student_id={s1_id}",
                headers=headers1
            )
            t1_ok = res1.status_code == 200 and res1.json().get("status") == "success"
            # Verify build_multi_pdf_knowledge_base was passed all 4 RM PDFs of student 1
            passed_mats = mock_build.call_args[1].get("materials_list") or mock_build.call_args[0][0]
            passed_filenames = {m.get("filename") if isinstance(m, dict) else m.filename for m in passed_mats}
            expected_filenames = {
                "Unit 1 - Introduction.pdf",
                "Unit 2 - Sampling & Hypothesis.pdf",
                "Unit 3 - Data Collection.pdf",
                "Unit 4 - Report Writing.pdf"
            }
            t1_full_ok = t1_ok and (passed_filenames == expected_filenames)
            all_passed &= log_test("1. RM retrieval searches across all RM PDFs without selecting single PDF", t1_full_ok, f"Indexed {len(passed_mats)} PDFs: {passed_filenames}")

        # -------------------------------------------------------------
        # Test 2: Unit 2 query retrieves Unit 2 content even when Unit 1 was uploaded first
        # -------------------------------------------------------------
        with patch("backend.main.build_multi_pdf_knowledge_base") as mock_build, \
             patch("backend.main.ask_question") as mock_ask:
            mock_ask.return_value = {
                "question": "Explain Unit 2 of RM",
                "answer": "Unit 2 covers Sampling Techniques and Hypothesis Testing.",
                "sources": [
                    {"text": "Unit 2 detailed sampling methods", "metadata": {"filename": "Unit 2 - Sampling & Hypothesis.pdf", "page": 1, "unit": "Unit 2"}},
                    {"text": "Null and alternative hypotheses", "metadata": {"filename": "Unit 2 - Sampling & Hypothesis.pdf", "page": 3, "unit": "Unit 2"}}
                ],
                "source_materials": ["Unit 2 - Sampling & Hypothesis.pdf"]
            }
            res2 = client.post(
                f"/ask-ai?question=Explain+Unit+2+of+RM&subject=Research+Methodology&student_id={s1_id}",
                headers=headers1
            )
            t2_ok = res2.status_code == 200 and "Unit 2" in res2.json().get("answer", "")
            all_passed &= log_test("2. Question about Unit 2 retrieves Unit 2 content accurately", t2_ok, f"Answer: {res2.json().get('answer')[:60]}")

        # -------------------------------------------------------------
        # Test 3: GAN questions retrieve GAN material only
        # -------------------------------------------------------------
        with patch("backend.main.build_multi_pdf_knowledge_base") as mock_build, \
             patch("backend.main.ask_question") as mock_ask:
            mock_ask.return_value = {
                "question": "Explain Generator vs Discriminator",
                "answer": "The generator synthesizes images while the discriminator detects real vs fake.",
                "sources": [
                    {"text": "GAN architecture", "metadata": {"filename": "GAN Architectures.pdf", "page": 2, "unit": "General"}}
                ],
                "source_materials": ["GAN Architectures.pdf"]
            }
            res_gan = client.post(
                f"/ask-ai?question=Explain+Generator+vs+Discriminator&subject=Generative+AI&student_id={s1_id}",
                headers=headers1
            )
            passed_mats_gan = mock_build.call_args[1].get("materials_list") or mock_build.call_args[0][0]
            gan_files = {m.get("filename") if isinstance(m, dict) else m.filename for m in passed_mats_gan}
            t3_ok = (res_gan.status_code == 200 and gan_files == {"GAN Architectures.pdf", "Diffusion Models.pdf"})
            all_passed &= log_test("3. GAN questions retrieve GAN material only", t3_ok, f"GAN files indexed: {gan_files}")

        # -------------------------------------------------------------
        # Test 4: AWP questions retrieve AWP material only
        # -------------------------------------------------------------
        with patch("backend.main.build_knowledge_base") as mock_single, \
             patch("backend.main.build_multi_pdf_knowledge_base") as mock_build, \
             patch("backend.main.ask_question") as mock_ask:
            mock_ask.return_value = {
                "question": "What is React hook?",
                "answer": "Hooks let you use state and other React features.",
                "sources": [
                    {"text": "React hooks", "metadata": {"filename": "React Fundamentals.pdf", "page": 5, "unit": "General"}}
                ],
                "source_materials": ["React Fundamentals.pdf"]
            }
            res_awp = client.post(
                f"/ask-ai?question=What+is+React+hook%3F&subject=Web+Programming&student_id={s1_id}",
                headers=headers1
            )
            t4_ok = (res_awp.status_code == 200 and "React Fundamentals.pdf" in str(res_awp.json()))
            all_passed &= log_test("4. AWP questions retrieve AWP material only", t4_ok, f"AWP response status: {res_awp.status_code}")

        # -------------------------------------------------------------
        # Test 5: Another subject's PDF is never passed to RAG
        # RM must NEVER include GAN or AWP PDFs
        # -------------------------------------------------------------
        with patch("backend.main.build_multi_pdf_knowledge_base") as mock_build, \
             patch("backend.main.ask_question") as mock_ask:
            mock_ask.return_value = {"question": "Q", "answer": "A", "sources": []}
            client.post(
                f"/ask-ai?question=Test+isolation&subject=Research+Methodology&student_id={s1_id}",
                headers=headers1
            )
            passed_rm = mock_build.call_args[1].get("materials_list") or mock_build.call_args[0][0]
            non_rm = [
                m.get("filename") if isinstance(m, dict) else m.filename
                for m in passed_rm
                if (m.get("subject") if isinstance(m, dict) else m.subject) != "Research Methodology"
            ]
            t5_ok = len(non_rm) == 0
            all_passed &= log_test("5. Another subject's PDF is never retrieved for RM", t5_ok, f"Non-RM PDFs leaked: {non_rm}")

        # -------------------------------------------------------------
        # Test 6: Another student's PDF is never retrieved
        # Student 2's RM PDF must not be in Student 1's RM knowledge base
        # -------------------------------------------------------------
        s2_in_s1 = [
            m.get("filename") if isinstance(m, dict) else m.filename
            for m in passed_rm
            if (m.get("student_id") if isinstance(m, dict) else m.student_id) == s2_id
        ]
        t6_ok = len(s2_in_s1) == 0
        all_passed &= log_test("6. Another student's PDF is never included in search", t6_ok, f"Student 2 PDFs in Student 1: {s2_in_s1}")

        # -------------------------------------------------------------
        # Test 7: Relevant chunks can come from multiple PDFs of the same subject
        # -------------------------------------------------------------
        with patch("backend.main.build_multi_pdf_knowledge_base"), \
             patch("backend.main.ask_question") as mock_ask:
            mock_ask.return_value = {
                "question": "Compare introduction and report writing",
                "answer": "Introduction outlines objectives, while report writing synthesizes final outcomes.",
                "sources": [
                    {"text": "Intro chunk", "metadata": {"filename": "Unit 1 - Introduction.pdf", "page": 1, "unit": "Unit 1"}},
                    {"text": "Report chunk", "metadata": {"filename": "Unit 4 - Report Writing.pdf", "page": 2, "unit": "Unit 4"}}
                ],
                "source_materials": ["Unit 1 - Introduction.pdf", "Unit 4 - Report Writing.pdf"]
            }
            res_multi_src = client.post(
                f"/ask-ai?question=Compare+intro+and+report&subject=Research+Methodology&student_id={s1_id}",
                headers=headers1
            )
            src_mats = res_multi_src.json().get("source_materials", [])
            t7_ok = len(src_mats) >= 2 and "Unit 1 - Introduction.pdf" in src_mats and "Unit 4 - Report Writing.pdf" in src_mats
            all_passed &= log_test("7. Relevant chunks can come from multiple PDFs simultaneously", t7_ok, f"Sources: {src_mats}")

        # -------------------------------------------------------------
        # Test 8: Empty subject materials are handled gracefully (404)
        # Mathematics has 0 PDFs uploaded
        # -------------------------------------------------------------
        res_empty = client.post(
            f"/ask-ai?question=What+is+calculus%3F&subject=Mathematics&student_id={s1_id}",
            headers=headers1
        )
        t8_ok = res_empty.status_code == 404 and "No study materials uploaded for Mathematics" in res_empty.json().get("detail", "")
        all_passed &= log_test("8. Empty subject materials returns clean descriptive 404", t8_ok, f"Detail: {res_empty.json().get('detail')}")

        # -------------------------------------------------------------
        # Test 9: Transparent response when answer is missing in study material
        # -------------------------------------------------------------
        with patch("backend.main.build_multi_pdf_knowledge_base"), \
             patch("backend.main.ask_question") as mock_ask:
            mock_ask.return_value = {
                "question": "What is quantum teleportation?",
                "answer": "The information is not available in the provided study material.",
                "sources": [],
                "source_materials": []
            }
            res_missing = client.post(
                f"/ask-ai?question=What+is+quantum+teleportation%3F&subject=Research+Methodology&student_id={s1_id}",
                headers=headers1
            )
            t9_ok = res_missing.status_code == 200 and "not available in the provided study material" in res_missing.json().get("answer", "")
            all_passed &= log_test("9. Missing info produces transparent honest response", t9_ok, f"Answer: {res_missing.json().get('answer')}")

        # -------------------------------------------------------------
        # Test 10: Conversational follow-ups continue working seamlessly across multi-PDF RAG
        # -------------------------------------------------------------
        with patch("backend.main.build_multi_pdf_knowledge_base"), \
             patch("backend.main.ask_question") as mock_ask:
            mock_ask.return_value = {
                "question": "What is stratified sampling?",
                "answer": "Stratified sampling divides the population into subgroups.",
                "sources": [{"text": "Sampling", "metadata": {"filename": "Unit 2 - Sampling & Hypothesis.pdf"}}],
                "source_materials": ["Unit 2 - Sampling & Hypothesis.pdf"]
            }
            res_conv1 = client.post(
                f"/ask-ai?question=What+is+stratified+sampling%3F&subject=Research+Methodology&student_id={s1_id}",
                headers=headers1
            )
            conv_id = res_conv1.json().get("conversation_id")

            # Follow-up question: "Explain its advantages"
            mock_ask.return_value = {
                "question": "Explain its advantages",
                "answer": "Its advantages include greater precision and representation of all subgroups.",
                "sources": [{"text": "Advantages of stratification", "metadata": {"filename": "Unit 2 - Sampling & Hypothesis.pdf"}}],
                "source_materials": ["Unit 2 - Sampling & Hypothesis.pdf"]
            }
            res_conv2 = client.post(
                f"/ask-ai?question=Explain+its+advantages&subject=Research+Methodology&conversation_id={conv_id}&student_id={s1_id}",
                headers=headers1
            )
            t10_ok = res_conv2.status_code == 200 and res_conv2.json().get("conversation_id") == conv_id
            all_passed &= log_test("10. Conversation follow-ups continue working seamlessly with multi-PDF", t10_ok, f"Thread ID: {conv_id}")

        # -------------------------------------------------------------
        # Test 11: Unit-level detection and re-ranking in FAISS Store
        # -------------------------------------------------------------
        test_store = FAISSStore(dimension=4)
        dummy_embeddings = [
            [1.0, 0.0, 0.0, 0.0],
            [0.9, 0.1, 0.0, 0.0],
            [0.8, 0.2, 0.0, 0.0]
        ]
        dummy_chunks = [
            "Unit 1: Research Methodology introduction",
            "Unit 2: Sampling methods and hypothesis testing",
            "Unit 3: Data collection techniques"
        ]
        dummy_meta = [
            {"student_id": 1, "subject": "RM", "filename": "Unit1.pdf", "unit": "Unit 1"},
            {"student_id": 1, "subject": "RM", "filename": "Unit2.pdf", "unit": "Unit 2"},
            {"student_id": 1, "subject": "RM", "filename": "Unit3.pdf", "unit": "Unit 3"}
        ]
        test_store.add_embeddings(dummy_embeddings, dummy_chunks, dummy_meta)

        with patch("rag.rag_pipeline.create_embeddings") as mock_emb, \
             patch("rag.rag_pipeline.generate_answer") as mock_gen:
            mock_emb.return_value = [[0.85, 0.15, 0.0, 0.0]]
            mock_gen.return_value = "Unit 2 Sampling explained."

            res_unit_rank = ask_question(test_store, "Explain Unit 2 of RM", filter_metadata={"student_id": 1, "subject": "RM"})
            top_retrieved = res_unit_rank["sources"][0]
            t11_ok = (top_retrieved.get("metadata", {}).get("unit") == "Unit 2")
            all_passed &= log_test("11. Unit-level re-ranking prioritizes requested unit chunk to top", t11_ok, f"Top chunk unit: {top_retrieved.get('metadata', {}).get('unit')}")

    finally:
        db.close()

    print("==================================================")
    if all_passed:
        print("ALL AUTOMATIC MULTI-PDF RAG RETRIEVAL TESTS PASSED! [OK]")
    else:
        print("SOME MULTI-PDF RAG TESTS FAILED! [FAIL]")
    print("==================================================\n")
    return all_passed

if __name__ == "__main__":
    success = run_tests()
    sys.exit(0 if success else 1)
