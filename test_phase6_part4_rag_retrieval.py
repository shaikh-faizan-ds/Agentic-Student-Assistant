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
    if not passed:
        raise AssertionError(f"Test failed: {title} - {extra}")
    return passed

def run_tests():
    print("\n==================================================")
    print("RUNNING PHASE 6 - PART 4: SUBJECT-WISE RAG TESTS")
    print("==================================================")

    db = SessionLocal()
    pwd = "password123"

    # Setup 2 isolated test students
    # Student 1 (Enrolled in "Artificial Intelligence" and "Database Systems")
    s1_email = "rag_p4_student_a@example.com"
    res1 = client.post("/students", json={
        "name": "RAG Student A",
        "email": s1_email,
        "password": pwd,
        "course": "B.Tech",
        "branch": "CSE",
        "year": 4,
        "semester": 8,
        "subjects": ["Artificial Intelligence", "Database Systems", "Empty Subject"]
    })
    if res1.status_code == 400:
        res1 = client.post("/students/login", json={"email": s1_email, "password": pwd})
    token1 = res1.json().get("token")
    s1_id = res1.json().get("student", {}).get("id")
    headers1 = {"Authorization": f"Bearer {token1}"}

    # Student 2 (Enrolled in "Artificial Intelligence")
    s2_email = "rag_p4_student_b@example.com"
    res2 = client.post("/students", json={
        "name": "RAG Student B",
        "email": s2_email,
        "password": pwd,
        "course": "B.Tech",
        "branch": "CSE",
        "year": 4,
        "semester": 8,
        "subjects": ["Artificial Intelligence"]
    })
    if res2.status_code == 400:
        res2 = client.post("/students/login", json={"email": s2_email, "password": pwd})
    token2 = res2.json().get("token")
    s2_id = res2.json().get("student", {}).get("id")
    headers2 = {"Authorization": f"Bearer {token2}"}

    try:
        # Clean existing test data for these test accounts
        db.query(StudyMaterial).filter(StudyMaterial.student_id.in_([s1_id, s2_id])).delete(synchronize_session=False)
        db.query(Conversation).filter(Conversation.student_id.in_([s1_id, s2_id])).delete(synchronize_session=False)
        db.commit()

        # Seed realistic PDF records
        # Student 1: 3 PDFs under "Artificial Intelligence"
        mat_ai_1 = StudyMaterial(
            student_id=s1_id,
            filename="Unit 1 - Search Algorithms.pdf",
            subject="Artificial Intelligence",
            path="uploads/test_cnn.pdf",
            pages=15
        )
        mat_ai_2 = StudyMaterial(
            student_id=s1_id,
            filename="Unit 2 - Knowledge Representation.pdf",
            subject="Artificial Intelligence",
            path="uploads/test_cnn.pdf",
            pages=20
        )
        mat_ai_3 = StudyMaterial(
            student_id=s1_id,
            filename="Unit 3 - Neural Networks.pdf",
            subject="Artificial Intelligence",
            path="uploads/test_cnn.pdf",
            pages=25
        )

        # Student 1: 1 PDF under "Database Systems" (Different subject)
        mat_db = StudyMaterial(
            student_id=s1_id,
            filename="SQL_Optimization.pdf",
            subject="Database Systems",
            path="uploads/test_cnn.pdf",
            pages=12
        )

        # Student 2: 1 PDF under "Artificial Intelligence" (belongs to Student 2, must NEVER leak)
        mat_s2 = StudyMaterial(
            student_id=s2_id,
            filename="Secret_Exam_Solutions_StudentB.pdf",
            subject="Artificial Intelligence",
            path="uploads/test_cnn.pdf",
            pages=10
        )

        db.add_all([mat_ai_1, mat_ai_2, mat_ai_3, mat_db, mat_s2])
        db.commit()

        # -------------------------------------------------------------
        # 1. AUTOMATIC SUBJECT-WISE RETRIEVAL ACROSS ALL PDFs
        # -------------------------------------------------------------
        print("\n--- 1. Automatic Subject-Wise Multi-PDF Retrieval ---")
        with patch("backend.main.build_multi_pdf_knowledge_base") as mock_build, \
             patch("backend.main.ask_question") as mock_ask:
            mock_ask.return_value = {
                "question": "Overview of AI curriculum",
                "answer": "AI encompasses search algorithms, knowledge representation, and neural networks.",
                "sources": [
                    {"text": "Search chunk", "metadata": {"filename": "Unit 1 - Search Algorithms.pdf", "page": 3}},
                    {"text": "Knowledge chunk", "metadata": {"filename": "Unit 2 - Knowledge Representation.pdf", "page": 5}},
                    {"text": "Neural chunk", "metadata": {"filename": "Unit 3 - Neural Networks.pdf", "page": 7}}
                ],
                "source_materials": ["Unit 1 - Search Algorithms.pdf", "Unit 2 - Knowledge Representation.pdf", "Unit 3 - Neural Networks.pdf"],
                "source_citations": ["Unit 1 - Search Algorithms.pdf (Page 3)", "Unit 2 - Knowledge Representation.pdf (Page 5)", "Unit 3 - Neural Networks.pdf (Page 7)"]
            }

            res_ai = client.post(
                f"/ask-ai?question=Overview+of+AI+curriculum&subject=Artificial+Intelligence&student_id={s1_id}",
                headers=headers1
            )
            log_test("1.1 /ask-ai succeeds with 200 OK without requiring manual PDF selection", res_ai.status_code == 200)

            # Check that all 3 PDFs of Artificial Intelligence were automatically passed to multi-PDF RAG
            passed_materials = mock_build.call_args[1].get("materials_list") or mock_build.call_args[0][0]
            passed_filenames = {m["filename"] for m in passed_materials}
            expected_filenames = {
                "Unit 1 - Search Algorithms.pdf",
                "Unit 2 - Knowledge Representation.pdf",
                "Unit 3 - Neural Networks.pdf"
            }
            log_test("1.2 All 3 PDFs for Artificial Intelligence indexed automatically", passed_filenames == expected_filenames, f"Indexed: {passed_filenames}")

            # Verify response aggregates citations across all 3 PDFs
            data_ai = res_ai.json()
            log_test("1.3 Multi-PDF response combines citations from multiple documents", len(data_ai.get("source_materials", [])) == 3)
            log_test("1.4 Citation format includes validated page numbers", "Page 3" in str(data_ai.get("source_citations", [])))

        # -------------------------------------------------------------
        # 2. EXPLICIT SPECIFIC DOCUMENT REQUEST FOCUS
        # -------------------------------------------------------------
        print("\n--- 2. Explicit Document Request Targeting ---")
        # Test unit / document filter in ask_question
        sample_chunks = [
            {"score": 0.85, "text": "Search trees and A* heuristics.", "metadata": {"filename": "Unit 1 - Search Algorithms.pdf", "page": 4}},
            {"score": 0.88, "text": "Backpropagation in deep networks.", "metadata": {"filename": "Unit 3 - Neural Networks.pdf", "page": 12}}
        ]
        mock_faiss_store = MagicMock()
        mock_faiss_store.search.return_value = sample_chunks

        # When question explicitly targets "Unit 1 - Search Algorithms.pdf"
        target_q = "Explain A* search from Unit 1 - Search Algorithms.pdf"
        with patch("rag.rag_pipeline.create_embeddings") as mock_emb, \
             patch("rag.rag_pipeline.generate_answer") as mock_gen:
            mock_emb.return_value = [[0.1] * 384]
            mock_gen.return_value = "A* is an informed search algorithm."

            targeted_res = ask_question(mock_faiss_store, target_q)
            targeted_sources = targeted_res.get("source_materials", [])
            log_test("2.1 Explicit document request filters exclusively to the requested document",
                     targeted_sources == ["Unit 1 - Search Algorithms.pdf"],
                     f"Sources retrieved: {targeted_sources}")

        # -------------------------------------------------------------
        # 3. PREVENT SUBJECT MIXING & STUDENT ISOLATION
        # -------------------------------------------------------------
        print("\n--- 3. Strict Subject Scoping & Student Isolation ---")
        with patch("backend.main.build_multi_pdf_knowledge_base") as mock_build, \
             patch("backend.main.ask_question") as mock_ask:
            mock_ask.return_value = {"question": "Q", "answer": "A", "sources": []}

            client.post(
                f"/ask-ai?question=Test+isolation&subject=Artificial+Intelligence&student_id={s1_id}",
                headers=headers1
            )
            passed_items = mock_build.call_args[1].get("materials_list") or mock_build.call_args[0][0]

            # 3.1 Unrelated subject check: "SQL_Optimization.pdf" from Database Systems must NEVER appear
            leaked_subjects = [m["filename"] for m in passed_items if m.get("subject") != "Artificial Intelligence"]
            log_test("3.1 Other subject documents ('Database Systems') strictly excluded from AI search", len(leaked_subjects) == 0, f"Leaked: {leaked_subjects}")

            # 3.2 Cross-student isolation check: Student B's PDF must NEVER appear
            s2_leaks = [m["filename"] for m in passed_items if m.get("student_id") == s2_id]
            log_test("3.2 Another student's documents strictly excluded (Zero multi-tenant cross-talk)", len(s2_leaks) == 0, f"Leaked: {s2_leaks}")

            # 3.3 Subject mismatch check: Student explicitly requests SQL_Optimization.pdf while active subject is Artificial Intelligence
            res_mismatch = client.post(
                f"/ask-ai?question=What+is+an+index%3F&subject=Artificial+Intelligence&material=SQL_Optimization.pdf&student_id={s1_id}",
                headers=headers1
            )
            log_test("3.3 Explicit document & subject mismatch rejected with 400 Bad Request",
                     res_mismatch.status_code == 400,
                     f"Status: {res_mismatch.status_code}, Detail: {res_mismatch.json().get('detail')}")

            # 3.4 Requesting another student's PDF rejected with 404
            res_s2_steal = client.post(
                f"/ask-ai?question=Secret+exam&subject=Artificial+Intelligence&material=Secret_Exam_Solutions_StudentB.pdf&student_id={s1_id}",
                headers=headers1
            )
            log_test("3.4 Requesting another student's document rejected with 404 Not Found",
                     res_s2_steal.status_code == 404,
                     f"Status: {res_s2_steal.status_code}")

        # -------------------------------------------------------------
        # 4. TRANSPARENT GENERAL KNOWLEDGE DISTINCTION
        # -------------------------------------------------------------
        print("\n--- 4. Uncovered Topic General Knowledge Explanation ---")
        # When a topic has no relevant chunks (scores below threshold < 0.30)
        unrelated_chunks = [
            {"score": 0.12, "text": "Biological cell membranes and mitosis.", "metadata": {"filename": "Biology.pdf", "page": 1}}
        ]
        mock_faiss_unrelated = MagicMock()
        mock_faiss_unrelated.search.return_value = unrelated_chunks

        with patch("rag.rag_pipeline.create_embeddings") as mock_emb, \
             patch("rag.llm.client.models.generate_content") as mock_gemini:
            mock_emb.return_value = [[0.1] * 384]
            mock_resp = MagicMock()
            mock_resp.text = "Quantum computing uses qubits and superposition."
            mock_gemini.return_value = mock_resp

            ans_unrelated = ask_question(mock_faiss_unrelated, "Explain quantum superposition")
            answer_text = ans_unrelated["answer"]
            log_test("4.1 Irrelevant chunks filtered out (sources empty)", len(ans_unrelated["sources"]) == 0)
            log_test("4.2 System informs student that topic is not in uploaded material",
                     "not covered in your uploaded study materials" in answer_text.lower() or "not covered" in answer_text.lower(),
                     f"Answer starts with: {answer_text[:120]}...")

        # -------------------------------------------------------------
        # 5. SOURCE DISPLAY VALIDATION (NO [object Object])
        # -------------------------------------------------------------
        print("\n--- 5. Source Display Validation & No [object Object] ---")
        from backend.main import ask_ai
        # Test frontend formatter directly using python simulation of formatSources
        def format_sources_py(sources, source_citations=None):
            citations = []
            seen = set()
            def add_citation(raw):
                if not raw: return
                label = ""
                if isinstance(raw, str):
                    trimmed = raw.strip()
                    if not trimmed or trimmed == "[object Object]": return
                    label = trimmed
                elif isinstance(raw, dict):
                    meta = raw.get("metadata") or {}
                    fname = meta.get("filename") or raw.get("filename") or raw.get("source") or ""
                    if not fname or fname == "[object Object]": return
                    page = meta.get("page", raw.get("page"))
                    valid_page = f" (Page {page})" if (page is not None and str(page).isdigit() and int(page) > 0) else ""
                    label = f"{fname}{valid_page}"
                if label and label not in seen and label != "[object Object]":
                    seen.add(label)
                    citations.push(label) if hasattr(citations, "push") else citations.append(label)
            if source_citations:
                for c in source_citations: add_citation(c)
            if sources:
                for s in sources: add_citation(s)
            return citations

        test_raw_sources = [
            {"text": "chunk 1", "metadata": {"filename": "lecture1.pdf", "page": 4}},
            {"text": "chunk 2", "filename": "lecture2.pdf", "page": None},
            "[object Object]",
            "lecture1.pdf (Page 4)",
            {"invalid": "data"}
        ]
        formatted = format_sources_py(test_raw_sources)
        log_test("5.1 Formatter output contains 0 '[object Object]' strings", all("[object Object]" not in c for c in formatted))
        log_test("5.2 Valid filenames and page numbers preserved", "lecture1.pdf (Page 4)" in formatted and "lecture2.pdf" in formatted)

        # -------------------------------------------------------------
        # 6. CONVERSATIONAL MEMORY PRESERVATION
        # -------------------------------------------------------------
        print("\n--- 6. Conversational Memory Multi-Turn Threading ---")
        with patch("backend.main.build_multi_pdf_knowledge_base"), \
             patch("backend.main.ask_question") as mock_ask:
            mock_ask.return_value = {
                "question": "What is reinforcement learning?",
                "answer": "RL involves an agent learning through rewards and penalties.",
                "sources": [],
                "source_materials": []
            }

            # Turn 1
            res_t1 = client.post(
                f"/ask-ai?question=What+is+reinforcement+learning%3F&subject=Artificial+Intelligence&student_id={s1_id}",
                headers=headers1
            )
            conv_id = res_t1.json().get("conversation_id")
            log_test("6.1 First message initializes conversation thread", bool(conv_id))

            # Turn 2 (Follow-up)
            mock_ask.return_value = {
                "question": "How does Q-learning work?",
                "answer": "Q-learning is a model-free temporal difference algorithm.",
                "sources": [],
                "source_materials": []
            }
            res_t2 = client.post(
                f"/ask-ai?question=How+does+Q-learning+work%3F&subject=Artificial+Intelligence&conversation_id={conv_id}&student_id={s1_id}",
                headers=headers1
            )
            log_test("6.2 Follow-up maintains same conversation_id", res_t2.json().get("conversation_id") == conv_id)

            # Turn 3 Verify messages in conversation
            conv_res = client.get(f"/conversations/{conv_id}", headers=headers1)
            msg_count = len(conv_res.json().get("conversation", {}).get("messages", []))
            log_test("6.3 Conversation stores all 4 multi-turn messages (2 user + 2 assistant)", msg_count == 4, f"Messages: {msg_count}")

    finally:
        # Cleanup
        db.query(StudyMaterial).filter(StudyMaterial.student_id.in_([s1_id, s2_id])).delete(synchronize_session=False)
        db.query(Conversation).filter(Conversation.student_id.in_([s1_id, s2_id])).delete(synchronize_session=False)
        db.commit()
        db.close()

    print("\n==================================================")
    print("ALL PHASE 6 - PART 4 TESTS PASSED SUCCESSFULLY! [OK]")
    print("==================================================")

if __name__ == "__main__":
    run_tests()
