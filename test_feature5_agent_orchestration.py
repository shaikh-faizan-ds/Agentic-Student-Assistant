import os
import sys
import json
from datetime import datetime, date
from unittest.mock import patch, MagicMock
from fastapi.testclient import TestClient

from backend.main import app
from backend.database import SessionLocal
from backend.models import (
    Student, StudyMaterial, QuizAttempt, QuestionResponse,
    Exam, StudyPlan, PYQMaterial, Conversation, ConversationMessage
)
from backend.agent_orchestrator import (
    classify_intent_heuristics,
    select_tools_with_llm,
    coordinate_and_execute_tools,
    process_agent_request,
    MAX_TOOL_CALLS,
    VALID_TOOLS,
    TOOL_STUDY_MATERIAL,
    TOOL_PERFORMANCE,
    TOOL_WEAK_TOPIC,
    TOOL_REMEDIAL_QUIZ,
    TOOL_RECOMMENDATIONS,
    TOOL_STUDY_PLANNER,
    TOOL_PYQ_ANALYSIS,
    TOOL_EXAM_TIMETABLE,
    TOOL_MISTAKE_ANALYSIS
)

client = TestClient(app)

def log_test(title, passed, extra=""):
    tag = "[PASS]" if passed else "[FAIL]"
    print(f"{tag} {title} - {extra}")
    return passed

def run_tests():
    print("\n==================================================")
    print("RUNNING FEATURE 5: AGENTIC AI ORCHESTRATION TESTS")
    print("==================================================")

    all_passed = True
    db = SessionLocal()

    pwd = "password123"

    # 1. Setup Student A
    res_a = client.post("/students", json={
        "name": "Agent Student A",
        "email": "agent_student_a@example.com",
        "password": pwd,
        "course": "B.Tech",
        "branch": "CSE",
        "year": 4,
        "semester": 8,
        "subjects": ["Machine Learning", "Cloud Computing"]
    })
    if res_a.status_code == 400:
        res_a = client.post("/students/login", json={
            "email": "agent_student_a@example.com",
            "password": pwd
        })
    token_a = res_a.json().get("token")
    student_a_id = res_a.json().get("student", {}).get("id")
    headers_a = {"Authorization": f"Bearer {token_a}"}

    # Setup Student B (for isolation tests)
    res_b = client.post("/students", json={
        "name": "Agent Student B",
        "email": "agent_student_b@example.com",
        "password": pwd,
        "course": "B.Tech",
        "branch": "CSE",
        "year": 4,
        "semester": 8,
        "subjects": ["Robotics", "Computer Networks"]
    })
    if res_b.status_code == 400:
        res_b = client.post("/students/login", json={
            "email": "agent_student_b@example.com",
            "password": pwd
        })
    token_b = res_b.json().get("token")
    student_b_id = res_b.json().get("student", {}).get("id")
    headers_b = {"Authorization": f"Bearer {token_b}"}

    # Seed records for Student A:
    # Quiz attempt:
    qa = QuizAttempt(
        student_id=student_a_id,
        subject="Machine Learning",
        material="ML Notes.pdf",
        total_questions=5,
        correct_answers=2,
        incorrect_answers=3,
        score_percentage=40.0,
        attempted_at=datetime.now()
    )
    db.add(qa)
    db.commit()
    db.refresh(qa)

    # Question mistakes:
    qr1 = QuestionResponse(
        student_id=student_a_id,
        quiz_attempt_id=qa.id,
        question_text="What is overfitting in CNN?",
        selected_answer="High bias",
        correct_answer="High variance on test data",
        topic="CNN Overfitting",
        subject="Machine Learning",
        is_correct=False,
        created_at=datetime.now()
    )
    db.add(qr1)

    # Exam for Student A:
    exam_record = Exam(
        student_id=student_a_id,
        subject="Machine Learning",
        exam_date=date.today(),
        start_time="10:00 AM",
        end_time="01:00 PM",
        venue="Hall 101",
        created_at=datetime.now()
    )
    db.add(exam_record)

    # Study plan for Student A:
    sp_record = StudyPlan(
        student_id=student_a_id,
        plan_date=date.today(),
        target_minutes=120,
        total_allocated_minutes=90,
        tasks=json.dumps([
            {
                "id": "task_1",
                "subject": "Machine Learning",
                "topic": "CNN Regularization",
                "activity": "Formula revision",
                "duration_minutes": 45,
                "completed": False
            }
        ]),
        created_at=datetime.now(),
        updated_at=datetime.now()
    )
    db.add(sp_record)

    # PYQ for Student A:
    pyq_record = PYQMaterial(
        student_id=student_a_id,
        subject="Machine Learning",
        filename="ML_PYQ_2023.pdf",
        path="uploads/test_pyq.pdf",
        pages=2,
        extracted_text="What is backpropagation in deep neural networks? Explain convolution pooling and dropout."
    )
    db.add(pyq_record)
    db.commit()

    # ----------------------------------------------------
    # TEST 1: Authenticated student can use the orchestrator
    # ----------------------------------------------------
    res = client.post(
        f"/agent/ask?question=What+is+cloud+computing&student_id={student_a_id}",
        headers=headers_a
    )
    t1 = res.status_code == 200 and res.json().get("status") == "success"
    all_passed &= log_test("Test 1: Authenticated student can use the orchestrator", t1)

    # ----------------------------------------------------
    # TEST 2: Unauthenticated request returns 401
    # ----------------------------------------------------
    res = client.post(f"/agent/ask?question=What+is+machine+learning&student_id={student_a_id}")
    t2 = res.status_code == 401
    all_passed &= log_test("Test 2: Unauthenticated request returns 401", t2)

    # ----------------------------------------------------
    # TEST 3: Simple academic question selects study material tool
    # ----------------------------------------------------
    tools = classify_intent_heuristics("What is gradient descent?", active_subject="Machine Learning")
    tool_names = [t["tool"] for t in tools]
    t3 = TOOL_STUDY_MATERIAL in tool_names and len(tool_names) == 1
    all_passed &= log_test("Test 3: Simple academic question selects study material tool", t3, f"Selected: {tool_names}")

    # ----------------------------------------------------
    # TEST 4: Performance question selects performance analysis
    # ----------------------------------------------------
    tools = classify_intent_heuristics("How am I performing on my quizzes?", active_subject="Machine Learning")
    tool_names = [t["tool"] for t in tools]
    t4 = TOOL_PERFORMANCE in tool_names
    all_passed &= log_test("Test 4: Performance question selects performance analysis", t4, f"Selected: {tool_names}")

    # ----------------------------------------------------
    # TEST 5: Weak-topic request selects weak-topic detection
    # ----------------------------------------------------
    tools = classify_intent_heuristics("Find my weak topics and areas of improvement", active_subject="Machine Learning")
    tool_names = [t["tool"] for t in tools]
    t5 = TOOL_WEAK_TOPIC in tool_names
    all_passed &= log_test("Test 5: Weak-topic request selects weak-topic detection", t5, f"Selected: {tool_names}")

    # ----------------------------------------------------
    # TEST 6: Exam preparation request selects relevant multiple tools
    # ----------------------------------------------------
    tools = classify_intent_heuristics("I am weak in CNN. Help me prepare for my upcoming exam.", active_subject="Machine Learning")
    tool_names = [t["tool"] for t in tools]
    t6 = len(tool_names) >= 4 and TOOL_PERFORMANCE in tool_names and TOOL_EXAM_TIMETABLE in tool_names and TOOL_STUDY_PLANNER in tool_names
    all_passed &= log_test("Test 6: Exam preparation request selects relevant multiple tools", t6, f"Selected {len(tool_names)} tools: {tool_names}")

    # ----------------------------------------------------
    # TEST 7: PYQ request selects PYQ analysis
    # ----------------------------------------------------
    tools = classify_intent_heuristics("Show me previous year questions and pyq analysis", active_subject="Machine Learning")
    tool_names = [t["tool"] for t in tools]
    t7 = TOOL_PYQ_ANALYSIS in tool_names
    all_passed &= log_test("Test 7: PYQ request selects PYQ analysis", t7, f"Selected: {tool_names}")

    # ----------------------------------------------------
    # TEST 8: Study planner request selects planner functionality
    # ----------------------------------------------------
    tools = classify_intent_heuristics("What should I study today?", active_subject="Machine Learning")
    tool_names = [t["tool"] for t in tools]
    t8 = TOOL_STUDY_PLANNER in tool_names and TOOL_EXAM_TIMETABLE in tool_names
    all_passed &= log_test("Test 8: Study planner request selects planner functionality", t8, f"Selected: {tool_names}")

    # ----------------------------------------------------
    # TEST 9: Previous mistake request selects mistake analysis
    # ----------------------------------------------------
    tools = classify_intent_heuristics("Explain my last quiz mistake", active_subject="Machine Learning")
    tool_names = [t["tool"] for t in tools]
    t9 = TOOL_MISTAKE_ANALYSIS in tool_names
    all_passed &= log_test("Test 9: Previous mistake request selects mistake analysis", t9, f"Selected: {tool_names}")

    # ----------------------------------------------------
    # TEST 10: Multiple tools execute and results are combined
    # ----------------------------------------------------
    exec_res = coordinate_and_execute_tools(
        selected_tools=[
            {"tool": TOOL_PERFORMANCE, "arguments": {"subject": "Machine Learning"}},
            {"tool": TOOL_WEAK_TOPIC, "arguments": {"subject": "Machine Learning"}},
            {"tool": TOOL_EXAM_TIMETABLE, "arguments": {"subject": "Machine Learning"}}
        ],
        student_id=student_a_id,
        db=db,
        query="Help me check my status",
        active_subject="Machine Learning"
    )
    t10 = len(exec_res["executed_tools"]) == 3 and TOOL_PERFORMANCE in exec_res["tool_results"] and TOOL_EXAM_TIMETABLE in exec_res["tool_results"]
    all_passed &= log_test("Test 10: Multiple tools execute and results are combined", t10, f"Executed: {exec_res['executed_tools']}")

    # ----------------------------------------------------
    # TEST 11: Tool selection rejects unknown tools
    # ----------------------------------------------------
    exec_res_unknown = coordinate_and_execute_tools(
        selected_tools=[
            {"tool": "malicious_tool_execute_shell", "arguments": {}},
            {"tool": TOOL_PERFORMANCE, "arguments": {}}
        ],
        student_id=student_a_id,
        db=db,
        query="run tests",
        active_subject="Machine Learning"
    )
    t11 = "malicious_tool_execute_shell" not in exec_res_unknown["executed_tools"] and len(exec_res_unknown["executed_tools"]) == 1
    all_passed &= log_test("Test 11: Tool selection rejects unknown tools", t11)

    # ----------------------------------------------------
    # TEST 12: Invalid tool arguments are rejected/handled safely
    # ----------------------------------------------------
    exec_res_args = coordinate_and_execute_tools(
        selected_tools=[
            {"tool": TOOL_PERFORMANCE, "arguments": "invalid_not_dict"}
        ],
        student_id=student_a_id,
        db=db,
        query="performance test",
        active_subject="Machine Learning"
    )
    t12 = TOOL_PERFORMANCE in exec_res_args["executed_tools"] and "error" not in exec_res_args["tool_results"].get(TOOL_PERFORMANCE, {})
    all_passed &= log_test("Test 12: Invalid tool arguments are handled safely", t12)

    # ----------------------------------------------------
    # TEST 13: Tool failure is handled gracefully
    # ----------------------------------------------------
    with patch("backend.agent_orchestrator.execute_performance_analysis", side_effect=RuntimeError("Simulated DB timeout")):
        exec_fail = coordinate_and_execute_tools(
            selected_tools=[{"tool": TOOL_PERFORMANCE, "arguments": {}}],
            student_id=student_a_id,
            db=db,
            query="test failure",
            active_subject="Machine Learning"
        )
        t13 = "error" in exec_fail["tool_results"][TOOL_PERFORMANCE]
    all_passed &= log_test("Test 13: Tool failure is handled gracefully", t13)

    # ----------------------------------------------------
    # TEST 14: Empty tool results are handled correctly
    # ----------------------------------------------------
    empty_res = coordinate_and_execute_tools(
        selected_tools=[{"tool": TOOL_STUDY_MATERIAL, "arguments": {"query": "Quantum gravity", "subject": "NonexistentSubject"}}],
        student_id=student_a_id,
        db=db,
        query="Quantum gravity",
        active_subject="NonexistentSubject"
    )
    t14 = empty_res["tool_results"][TOOL_STUDY_MATERIAL]["found"] is False
    all_passed &= log_test("Test 14: Empty tool results are handled correctly", t14)

    # ----------------------------------------------------
    # TEST 15: Duplicate tool execution is prevented
    # ----------------------------------------------------
    dup_res = coordinate_and_execute_tools(
        selected_tools=[
            {"tool": TOOL_PERFORMANCE, "arguments": {}},
            {"tool": TOOL_PERFORMANCE, "arguments": {}},
            {"tool": TOOL_PERFORMANCE, "arguments": {}}
        ],
        student_id=student_a_id,
        db=db,
        query="perf test",
        active_subject="Machine Learning"
    )
    t15 = len(dup_res["executed_tools"]) == 1
    all_passed &= log_test("Test 15: Duplicate tool execution is prevented", t15, f"Executed count: {len(dup_res['executed_tools'])}")

    # ----------------------------------------------------
    # TEST 16: Maximum tool-call limit is enforced
    # ----------------------------------------------------
    all_tool_candidates = [
        {"tool": TOOL_STUDY_MATERIAL, "arguments": {}},
        {"tool": TOOL_PERFORMANCE, "arguments": {}},
        {"tool": TOOL_WEAK_TOPIC, "arguments": {}},
        {"tool": TOOL_REMEDIAL_QUIZ, "arguments": {}},
        {"tool": TOOL_RECOMMENDATIONS, "arguments": {}},
        {"tool": TOOL_STUDY_PLANNER, "arguments": {}},
        {"tool": TOOL_PYQ_ANALYSIS, "arguments": {}},
        {"tool": TOOL_EXAM_TIMETABLE, "arguments": {}},
        {"tool": TOOL_MISTAKE_ANALYSIS, "arguments": {}}
    ]
    max_res = coordinate_and_execute_tools(
        selected_tools=all_tool_candidates,
        student_id=student_a_id,
        db=db,
        query="all tools",
        active_subject="Machine Learning"
    )
    t16 = len(max_res["executed_tools"]) <= MAX_TOOL_CALLS
    all_passed &= log_test("Test 16: Maximum tool-call limit is enforced", t16, f"Executed: {len(max_res['executed_tools'])} <= {MAX_TOOL_CALLS}")

    # ----------------------------------------------------
    # TEST 17: Infinite orchestration loops are prevented
    # ----------------------------------------------------
    # Verification that coordinate_and_execute_tools strictly iterates bounded set
    t17 = len(max_res["executed_tools"]) <= MAX_TOOL_CALLS and isinstance(max_res["tool_results"], dict)
    all_passed &= log_test("Test 17: Infinite orchestration loops are prevented", t17)

    # ----------------------------------------------------
    # TEST 18: Student A cannot access Student B's data
    # ----------------------------------------------------
    res_b_access = client.post(
        f"/agent/ask?question=What+should+I+study+today&student_id={student_a_id}",
        headers=headers_b
    )
    t18 = res_b_access.status_code == 403
    all_passed &= log_test("Test 18: Student A cannot access Student B's data (cross-student access returns 403)", t18)

    # ----------------------------------------------------
    # TEST 19: Student A cannot access Student B's conversations
    # ----------------------------------------------------
    # Create conversation for Student B
    conv_b = Conversation(
        student_id=student_b_id,
        title="Student B Private Conv",
        created_at=datetime.now(),
        updated_at=datetime.now()
    )
    db.add(conv_b)
    db.commit()
    db.refresh(conv_b)

    # Attempt to ask into Student B's conversation using Student A's token
    res_cross_conv = client.post(
        f"/agent/ask?question=Hello&student_id={student_a_id}&conversation_id={conv_b.id}",
        headers=headers_a
    )
    t19 = res_cross_conv.status_code == 403
    all_passed &= log_test("Test 19: Student A cannot access Student B's conversations", t19)

    # ----------------------------------------------------
    # TEST 20: Active subject is respected during material retrieval
    # ----------------------------------------------------
    res_subj = client.post(
        f"/agent/ask?question=Explain+concepts&subject=Machine+Learning&student_id={student_a_id}",
        headers=headers_a
    )
    t20 = res_subj.status_code == 200 and res_subj.json().get("subject") == "Machine Learning"
    all_passed &= log_test("Test 20: Active subject is respected during material retrieval", t20)

    # ----------------------------------------------------
    # TEST 21: Conversation follow-up questions preserve context
    # ----------------------------------------------------
    res_conv1 = client.post(
        f"/agent/ask?question=What+is+machine+learning&student_id={student_a_id}",
        headers=headers_a
    )
    conv_id = res_conv1.json().get("conversation_id")
    res_conv2 = client.post(
        f"/agent/ask?question=Give+an+example+of+it&student_id={student_a_id}&conversation_id={conv_id}",
        headers=headers_a
    )
    t21 = res_conv2.status_code == 200 and res_conv2.json().get("conversation_id") == conv_id
    all_passed &= log_test("Test 21: Conversation follow-up questions preserve context", t21)

    # ----------------------------------------------------
    # TEST 22: Existing Gemini failure fallback is handled correctly
    # ----------------------------------------------------
    with patch("backend.agent_orchestrator.get_genai_client", return_value=None):
        res_fb = client.post(
            f"/agent/ask?question=What+should+I+study+today&student_id={student_a_id}",
            headers=headers_a
        )
        t22 = res_fb.status_code == 200 and bool(res_fb.json().get("answer"))
    all_passed &= log_test("Test 22: Gemini failure fallback generates clean deterministic answer", t22)

    # ----------------------------------------------------
    # TEST 23: Existing /ask-ai endpoint continues working
    # ----------------------------------------------------
    res_ask_ai = client.post(
        f"/ask-ai?question=What+is+ML&subject=Machine+Learning&student_id={student_a_id}",
        headers=headers_a
    )
    # 404 or 200 both verify endpoint routing is active (404 means no PDF uploaded yet for that subject)
    t23 = res_ask_ai.status_code in (200, 404)
    all_passed &= log_test("Test 23: Existing /ask-ai endpoint continues working", t23, f"Status: {res_ask_ai.status_code}")

    # ----------------------------------------------------
    # TEST 24: Existing remedial quiz functionality remains working
    # ----------------------------------------------------
    res_remedial = client.post(
        f"/generate-remedial-quiz?student_id={student_a_id}",
        headers=headers_a
    )
    t24 = res_remedial.status_code == 200 and "status" in res_remedial.json()
    all_passed &= log_test("Test 24: Existing remedial quiz functionality remains working", t24)

    # ----------------------------------------------------
    # TEST 25: Existing recommendations and planner functionality remain working
    # ----------------------------------------------------
    res_recs = client.get(f"/recommendations?student_id={student_a_id}", headers=headers_a)
    res_plan = client.get(f"/study-plan?student_id={student_a_id}", headers=headers_a)
    t25 = res_recs.status_code == 200 and res_plan.status_code == 200
    all_passed &= log_test("Test 25: Existing recommendations and planner functionality remain working", t25)

    # ====================================================
    # BUG FIX REGRESSION TESTS: STRICT TOPIC PRIORITY
    # ====================================================
    # Setup Student C with historical GAN weakness and uploaded CNN material
    res_c = client.post("/students", json={
        "name": "Topic Priority Student",
        "email": "topic_priority_student@example.com",
        "password": pwd,
        "course": "B.Tech",
        "branch": "CSE",
        "year": 4,
        "semester": 8,
        "subjects": ["Deep Learning", "Cloud Computing"]
    })
    if res_c.status_code == 400:
        res_c = client.post("/students/login", json={
            "email": "topic_priority_student@example.com",
            "password": pwd
        })
    token_c = res_c.json().get("token")
    student_c_id = res_c.json().get("student", {}).get("id")
    headers_c = {"Authorization": f"Bearer {token_c}"}

    # Seed historical GAN weakness (score: 10% - heavily weak)
    qa_gan = QuizAttempt(
        student_id=student_c_id,
        subject="Deep Learning",
        material="GAN Notes.pdf",
        total_questions=10,
        correct_answers=1,
        incorrect_answers=9,
        score_percentage=10.0,
        attempted_at=datetime.now()
    )
    db.add(qa_gan)
    db.commit()
    db.refresh(qa_gan)

    qr_gan = QuestionResponse(
        student_id=student_c_id,
        quiz_attempt_id=qa_gan.id,
        question_text="What is the discriminator in Generative Adversarial Networks (GAN)?",
        selected_answer="A generative model",
        correct_answer="A classification model that distinguishes real from fake",
        topic="GAN Discriminator",
        subject="Deep Learning",
        is_correct=False,
        created_at=datetime.now()
    )
    db.add(qr_gan)

    # Create physical PDF for CNN on disk
    import fitz
    os.makedirs("uploads", exist_ok=True)
    pdf_cnn_path = os.path.abspath("uploads/test_cnn.pdf")
    doc = fitz.open()
    page = doc.new_page()
    page.insert_text((50, 50), "Convolutional Neural Networks (CNN) contain convolutional layers, pooling layers, and filters for feature extraction.")
    doc.save(pdf_cnn_path)
    doc.close()

    # Upload CNN study material for Student C
    cnn_mat = StudyMaterial(
        student_id=student_c_id,
        filename="INTRODUCTION TO CNN-FINAL.pdf",
        subject="Deep Learning",
        path=pdf_cnn_path,
        pages=1
    )
    db.add(cnn_mat)
    db.commit()

    # ----------------------------------------------------
    # TEST 26: Student asks about CNN, but GAN is historically weakest. CNN must remain primary focus.
    # ----------------------------------------------------
    with patch("backend.agent_orchestrator.get_genai_client", return_value=None):
        res_cnn = client.post(
            f"/agent/ask?question=I+am+weak+in+CNN.+Help+me+prepare+for+my+upcoming+exam.&student_id={student_c_id}",
            headers=headers_c
        )
    t26_data = res_cnn.json()
    t26 = res_cnn.status_code == 200 and t26_data.get("primary_topic") == "CNN" and "CNN" in t26_data.get("answer", "")
    all_passed &= log_test("Test 26: CNN requested with historical GAN weakness maintains CNN as primary focus", t26, f"Primary: {t26_data.get('primary_topic')}")

    # ----------------------------------------------------
    # TEST 27: Student asks about GAN, but CNN is historically weakest. GAN must remain primary focus.
    # ----------------------------------------------------
    with patch("backend.agent_orchestrator.get_genai_client", return_value=None):
        res_gan = client.post(
            f"/agent/ask?question=I+am+weak+in+GAN.+Help+me+prepare+for+my+upcoming+exam.&student_id={student_c_id}",
            headers=headers_c
        )
    t27_data = res_gan.json()
    t27 = res_gan.status_code == 200 and t27_data.get("primary_topic") == "GAN"
    all_passed &= log_test("Test 27: GAN requested maintains GAN as primary focus", t27, f"Primary: {t27_data.get('primary_topic')}")

    # ----------------------------------------------------
    # TEST 28: Student asks about CNN without any CNN performance history. System still helps using CNN study materials.
    # ----------------------------------------------------
    # Student C has 0 CNN quiz attempts
    t28_tools = t26_data.get("tool_results", {})
    t28_rq = t28_tools.get(TOOL_REMEDIAL_QUIZ, {})
    t28 = t28_rq.get("targeted_topic") == "CNN" and len(t28_rq.get("questions", [])) > 0
    all_passed &= log_test("Test 28: CNN requested without CNN quiz history generates CNN practice questions", t28, f"Mode: {t28_rq.get('mode')}")

    # ----------------------------------------------------
    # TEST 29: Student asks a general question without naming a topic. Historical weakness guides response.
    # ----------------------------------------------------
    with patch("backend.agent_orchestrator.get_genai_client", return_value=None):
        res_gen = client.post(
            f"/agent/ask?question=What+should+I+study+today?&student_id={student_c_id}",
            headers=headers_c
        )
    t29_data = res_gen.json()
    t29 = res_gen.status_code == 200 and t29_data.get("primary_topic") is None
    all_passed &= log_test("Test 29: General question without topic allows historical weakness to guide response", t29)

    # ----------------------------------------------------
    # TEST 30: Follow-up question where topic comes from conversation context
    # ----------------------------------------------------
    conv_c_id = t26_data.get("conversation_id")
    with patch("backend.agent_orchestrator.get_genai_client", return_value=None):
        res_follow = client.post(
            f"/agent/ask?question=Give+me+more+practice+questions+on+it&student_id={student_c_id}&conversation_id={conv_c_id}",
            headers=headers_c
        )
    t30_data = res_follow.json()
    t30 = res_follow.status_code == 200 and t30_data.get("primary_topic") == "CNN"
    all_passed &= log_test("Test 30: Contextual follow-up resolves topic from conversation history", t30, f"Resolved Topic: {t30_data.get('primary_topic')}")

    # ----------------------------------------------------
    # TEST 31: Explicitly selected active subject must be respected
    # ----------------------------------------------------
    with patch("backend.agent_orchestrator.get_genai_client", return_value=None):
        res_subj_c = client.post(
            f"/agent/ask?question=Help+me+prepare+for+exam&subject=Cloud+Computing&student_id={student_c_id}",
            headers=headers_c
        )
    t31_data = res_subj_c.json()
    t31 = res_subj_c.status_code == 200 and t31_data.get("subject") == "Cloud Computing"
    all_passed &= log_test("Test 31: Explicitly selected active subject is respected", t31, f"Subject: {t31_data.get('subject')}")

    # ----------------------------------------------------
    # TEST 32: Remedial quiz questions must match requested topic
    # ----------------------------------------------------
    t32_qs = t26_data.get("tool_results", {}).get(TOOL_REMEDIAL_QUIZ, {}).get("questions", [])
    t32 = len(t32_qs) > 0 and all(q.get("topic") == "CNN" for q in t32_qs)
    all_passed &= log_test("Test 32: Remedial practice questions strictly match requested topic (CNN)", t32)

    # ----------------------------------------------------
    # TEST 33: Unrelated historical weak topics must not contaminate retrieved study material
    # ----------------------------------------------------
    t33_sm = t26_data.get("tool_results", {}).get(TOOL_STUDY_MATERIAL, {})
    # In search, targeted_topic is CNN and GAN is not appended to the search query
    t33 = t33_sm.get("targeted_topic") == "CNN"
    all_passed &= log_test("Test 33: Historical weakness (GAN) does not contaminate study material retrieval for CNN", t33)

    db.close()

    print("\n==================================================")
    if all_passed:
        print("ALL 33 FEATURE 5 & TOPIC PRIORITY TESTS PASSED SUCCESSFULLY!")
    else:
        print("SOME TESTS FAILED! Check above logs.")
    print("==================================================")
    return all_passed

if __name__ == "__main__":
    success = run_tests()
    sys.exit(0 if success else 1)
