import os
import sys
import json
from datetime import datetime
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
    print("RUNNING FEATURE 4: CONVERSATIONAL MEMORY TESTS")
    print("==================================================")

    all_passed = True
    pwd = "password123"

    # Setup 2 test students
    # Student 1:
    res1 = client.post("/students", json={
        "name": "Conv Student A",
        "email": "conv_student_a@example.com",
        "password": pwd,
        "course": "B.Tech",
        "branch": "CSE",
        "year": 4,
        "semester": 8,
        "subjects": ["Machine Learning", "Cloud Computing"]
    })
    if res1.status_code == 400:
        res1 = client.post("/students/login", json={
            "email": "conv_student_a@example.com",
            "password": pwd
        })
    t1 = res1.json().get("token")
    id1 = res1.json().get("student", {}).get("id")
    headers1 = {"Authorization": f"Bearer {t1}"}

    # Student 2:
    res2 = client.post("/students", json={
        "name": "Conv Student B",
        "email": "conv_student_b@example.com",
        "password": pwd,
        "course": "B.Tech",
        "branch": "CSE",
        "year": 4,
        "semester": 8,
        "subjects": ["Machine Learning", "Database Systems"]
    })
    if res2.status_code == 400:
        res2 = client.post("/students/login", json={
            "email": "conv_student_b@example.com",
            "password": pwd
        })
    t2 = res2.json().get("token")
    id2 = res2.json().get("student", {}).get("id")
    headers2 = {"Authorization": f"Bearer {t2}"}

    # TEST 1: Authenticated student can create a conversation
    res_c1 = client.post("/conversations", headers=headers1, json={
        "title": "CNN Follow-up Exploration",
        "subject": "Machine Learning",
        "material": "ml_notes.pdf"
    })
    all_passed &= log_test("1. Authenticated student can create conversation", res_c1.status_code == 200 and res_c1.json().get("conversation", {}).get("title") == "CNN Follow-up Exploration", f"status={res_c1.status_code}")
    c1 = res_c1.json().get("conversation", {})
    c1_id = c1.get("id")

    # TEST 2: Unauthenticated request returns 401
    res_unauth = client.post("/conversations", json={"title": "Hack"})
    all_passed &= log_test("2. Unauthenticated request returns 401", res_unauth.status_code == 401, f"status={res_unauth.status_code}")

    res_unauth_get = client.get("/conversations")
    all_passed &= log_test("2b. Unauthenticated GET /conversations returns 401", res_unauth_get.status_code == 401)

    # TEST 3: Student can list their conversations
    res_list1 = client.get("/conversations", headers=headers1)
    convs1 = res_list1.json().get("conversations", [])
    found_c1 = any(c.get("id") == c1_id for c in convs1)
    all_passed &= log_test("3. Student can list their conversations", res_list1.status_code == 200 and found_c1, f"count={len(convs1)}")

    # TEST 4: Student can retrieve their own conversation
    res_get_c1 = client.get(f"/conversations/{c1_id}", headers=headers1)
    all_passed &= log_test("4. Student can retrieve their own conversation", res_get_c1.status_code == 200 and res_get_c1.json().get("conversation", {}).get("id") == c1_id)

    # TEST 14: Student A cannot access Student B's conversation (403 IDOR)
    res_s2_access = client.get(f"/conversations/{c1_id}", headers=headers2)
    all_passed &= log_test("14. Student A cannot access Student B conversation (403)", res_s2_access.status_code == 403, f"status={res_s2_access.status_code}")

    # TEST 15: Student A cannot delete Student B's conversation (403 IDOR)
    res_s2_del = client.delete(f"/conversations/{c1_id}", headers=headers2)
    all_passed &= log_test("15. Student A cannot delete Student B conversation (403)", res_s2_del.status_code == 403, f"status={res_s2_del.status_code}")

    # TEST 16: Invalid conversation IDs are handled safely (404)
    res_inv = client.get("/conversations/999999", headers=headers1)
    all_passed &= log_test("16. Invalid conversation IDs handled safely (404)", res_inv.status_code == 404, f"status={res_inv.status_code}")

    # TEST 17: Empty conversation is handled correctly
    c1_data = res_get_c1.json().get("conversation", {})
    all_passed &= log_test("17. Empty conversation handled correctly", len(c1_data.get("messages", [])) == 0)

    # Setup mock study material in DB for Student 1 to test Ask AI
    db = SessionLocal()
    mat = db.query(StudyMaterial).filter(StudyMaterial.student_id == id1, StudyMaterial.filename == "Sample_ML.pdf").first()
    if not mat:
        mat = StudyMaterial(
            student_id=id1,
            filename="Sample_ML.pdf",
            subject="Machine Learning",
            path="uploads/UNIT1.pdf",
            pages=10
        )
        db.add(mat)
        db.commit()
        db.refresh(mat)

    # TEST 5, 6, 7: Continue conversation, User & Assistant messages persisted
    with patch("backend.main.build_knowledge_base") as mock_kb, \
         patch("backend.main.ask_question") as mock_ask:

        mock_ask.return_value = {
            "question": "What is CNN?",
            "answer": "CNN stands for Convolutional Neural Network.",
            "sources": [{"text": "CNN is a neural network for vision.", "score": 0.95}]
        }

        # Step 1: Initial Question
        res_ask1 = client.post(
            f"/ask-ai?question=What+is+CNN?&material=Sample_ML.pdf&subject=Machine+Learning&student_id={id1}&conversation_id={c1_id}",
            headers=headers1
        )
        all_passed &= log_test("5. Student can continue an existing conversation", res_ask1.status_code == 200, f"status={res_ask1.status_code}")

        # TEST 6 & 7: Check messages persisted
        res_c1_after_q1 = client.get(f"/conversations/{c1_id}", headers=headers1)
        msgs_q1 = res_c1_after_q1.json().get("conversation", {}).get("messages", [])
        has_user1 = any(m.get("role") == "user" and "What is CNN?" in m.get("content") for m in msgs_q1)
        has_asst1 = any(m.get("role") == "assistant" and "Convolutional Neural Network" in m.get("content") for m in msgs_q1)
        all_passed &= log_test("6. User message persisted", has_user1)
        all_passed &= log_test("7. Assistant response persisted", has_asst1)

        # TEST 8: Follow-up question receives previous conversation context
        mock_ask.return_value = {
            "question": "Explain its layers.",
            "answer": "CNN layers include Convolutional layer, Pooling layer, and Fully Connected layer.",
            "sources": [{"text": "Layers of CNN...", "score": 0.9}]
        }

        res_ask2 = client.post(
            f"/ask-ai?question=Explain+its+layers.&material=Sample_ML.pdf&subject=Machine+Learning&student_id={id1}&conversation_id={c1_id}",
            headers=headers1
        )
        all_passed &= log_test("8. Follow-up questions receive previous conversation context", res_ask2.status_code == 200)

        # Inspect that ask_question received conversation_history keyword argument containing previous message
        called_args, called_kwargs = mock_ask.call_args
        hist = called_kwargs.get("conversation_history", [])
        all_passed &= log_test("8b. Prior message chain passed into RAG pipeline", len(hist) >= 2 and any("What is CNN?" in m.get("content", "") for m in hist))

    # TEST 9: RAG retrieval continues working with study material sources
    all_passed &= log_test("9. RAG retrieval continues working (sources included)", "sources" in res_ask2.json())

    # TEST 10: A new conversation starts without previous conversation context
    res_c2 = client.post("/conversations", headers=headers1, json={
        "title": "Fresh Topic Conversation",
        "subject": "Machine Learning"
    })
    c2_id = res_c2.json().get("conversation", {}).get("id")

    with patch("backend.main.build_knowledge_base"), patch("backend.main.ask_question") as mock_ask2:
        mock_ask2.return_value = {
            "question": "What is overfitting?",
            "answer": "Overfitting occurs when a model learns noise.",
            "sources": []
        }
        client.post(
            f"/ask-ai?question=What+is+overfitting?&material=Sample_ML.pdf&subject=Machine+Learning&student_id={id1}&conversation_id={c2_id}",
            headers=headers1
        )
        _, kw2 = mock_ask2.call_args
        hist2 = kw2.get("conversation_history", [])
        all_passed &= log_test("10. A new conversation starts without previous conversation context", len(hist2) == 0, f"hist_len={len(hist2)}")

    # TEST 11: Conversation history persists after application restart or reconnect
    res_c1_reconnect = client.get(f"/conversations/{c1_id}", headers=headers1)
    msgs_reconnect = res_c1_reconnect.json().get("conversation", {}).get("messages", [])
    all_passed &= log_test("11. Conversation history persists across queries", len(msgs_reconnect) == 4, f"msgs_count={len(msgs_reconnect)}")

    # TEST 12: Student can delete their own conversation
    res_del_c2 = client.delete(f"/conversations/{c2_id}", headers=headers1)
    all_passed &= log_test("12. Student can delete their own conversation", res_del_c2.status_code == 200)

    # TEST 13: Deleted conversations cannot be retrieved (404)
    res_get_del = client.get(f"/conversations/{c2_id}", headers=headers1)
    all_passed &= log_test("13. Deleted conversations cannot be retrieved (404)", res_get_del.status_code == 404)

    # TEST 18: Gemini API failure is handled gracefully (500 clean JSON)
    with patch("backend.main.build_knowledge_base"), patch("backend.main.ask_question", side_effect=RuntimeError("AI answer generation failed: Connection timeout")):
        res_fail = client.post(
            f"/ask-ai?question=Test+failure&material=Sample_ML.pdf&subject=Machine+Learning&student_id={id1}&conversation_id={c1_id}",
            headers=headers1
        )
        all_passed &= log_test("18. Gemini API failure is handled gracefully", res_fail.status_code == 500 and "AI answer generation failed" in res_fail.json().get("detail", ""))

    # TEST 19: Long conversation history is limited appropriately (10 most recent messages)
    now = datetime.now()
    for i in range(12):
        db.add(ConversationMessage(
            conversation_id=c1_id,
            student_id=id1,
            role="user" if i % 2 == 0 else "assistant",
            content=f"Message {i}",
            created_at=now
        ))
    db.commit()

    with patch("backend.main.build_knowledge_base"), patch("backend.main.ask_question") as mock_ask_limit:
        mock_ask_limit.return_value = {"question": "Follow-up", "answer": "Answer", "sources": []}
        client.post(
            f"/ask-ai?question=Follow-up&material=Sample_ML.pdf&subject=Machine+Learning&student_id={id1}&conversation_id={c1_id}",
            headers=headers1
        )
        _, kw_limit = mock_ask_limit.call_args
        hist_limited = kw_limit.get("conversation_history", [])
        all_passed &= log_test("19. Long conversation history is limited appropriately (<= 10)", len(hist_limited) <= 10, f"hist_len={len(hist_limited)}")

    # TEST 20: Existing Ask AI functionality still works without conversation_id
    with patch("backend.main.build_knowledge_base"), patch("backend.main.ask_question") as mock_ask_legacy:
        mock_ask_legacy.return_value = {"question": "What is AI?", "answer": "Artificial Intelligence", "sources": []}
        res_legacy = client.post(
            f"/ask-ai?question=What+is+AI?&material=Sample_ML.pdf&subject=Machine+Learning&student_id={id1}",
            headers=headers1
        )
        all_passed &= log_test("20. Existing Ask AI still works and auto-creates conversation", res_legacy.status_code == 200 and res_legacy.json().get("conversation_id") is not None)

    # Clean up test data
    db.query(ConversationMessage).filter(ConversationMessage.student_id == id1).delete()
    db.query(Conversation).filter(Conversation.student_id == id1).delete()
    db.commit()
    db.close()

    print("\n==================================================")
    print(f"FEATURE 4 TESTS: {'ALL 20 PASSED' if all_passed else 'SOME FAILED'}")
    print("==================================================")
    return all_passed

if __name__ == "__main__":
    success = run_tests()
    sys.exit(0 if success else 1)
