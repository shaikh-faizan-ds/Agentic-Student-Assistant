import os
import sys
import json
from datetime import date, timedelta, datetime
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from backend.database import Base
from backend.models import Student, Exam, QuizAttempt, QuestionResponse, StudyMaterial, PYQMaterial, StudyPlan, Conversation
from backend.agent_orchestrator import (
    process_agent_request,
    classify_intent_heuristics,
    extract_available_minutes,
    execute_personalized_recommendations,
    execute_adaptive_study_planner,
    TOOL_REMEDIAL_QUIZ,
    TOOL_RECOMMENDATIONS,
    TOOL_STUDY_PLANNER,
    TOOL_EXAM_TIMETABLE,
    TOOL_WEAK_TOPIC,
    TOOL_PERFORMANCE
)
from backend.recommendation import generate_recommendations, generate_deterministic_fallback

def log_test(title, passed, extra=""):
    tag = "[PASS]" if passed else "[FAIL]"
    print(f"{tag} {title} - {extra}", flush=True)
    if not passed:
        raise AssertionError(f"Test failed: {title} - {extra}")
    return passed

def run_tests():
    print("\n==================================================")
    print("RUNNING PHASE 6 - PART 5: PERSONALIZED STUDY RECOMMENDATIONS TESTS")
    print("==================================================")

    # In-memory SQLite for testing
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    Base.metadata.create_all(bind=engine)
    db = TestingSessionLocal()

    passed_count = 0

    try:
        # TEST 1: Extract Available Minutes
        print("\n--- TEST 1: Available Study Time Extraction ---")
        t1_a = extract_available_minutes("What should I study today? I have 90 minutes available.") == 90
        t1_b = extract_available_minutes("I have 2 hours to study today.") == 120
        t1_c = extract_available_minutes("Available study time is 1.5 hrs.") == 90
        t1_d = extract_available_minutes("I only have 45 min.") == 45
        t1_e = extract_available_minutes("What should I study today?") is None
        log_test("Extract minutes and hours accurately", t1_a and t1_b and t1_c and t1_d and t1_e, "Parsed 90m, 120m, 90m, 45m, and None correctly")
        passed_count += 1

        # TEST 2: Study Today Intent Avoids Unsolicited Quiz Generation
        print("\n--- TEST 2: Avoid Unsolicited Quiz Generation on General Query ---")
        tools = classify_intent_heuristics("What should I study today based on my performance?")
        tool_names = [t["tool"] for t in tools]
        log_test("TOOL_REMEDIAL_QUIZ not selected for general query", TOOL_REMEDIAL_QUIZ not in tool_names, f"Selected: {tool_names}")
        log_test("Planning and recommendation tools present", TOOL_STUDY_PLANNER in tool_names and TOOL_RECOMMENDATIONS in tool_names and TOOL_EXAM_TIMETABLE in tool_names, f"Included: {tool_names}")
        passed_count += 1

        # TEST 3: Explicit Quiz Request Invokes Quiz Tool
        print("\n--- TEST 3: Explicit Practice Request Invokes Quiz Tool ---")
        drill_tools = classify_intent_heuristics("Give me a practice quiz on my weak topics")
        drill_names = [t["tool"] for t in drill_tools]
        log_test("TOOL_REMEDIAL_QUIZ called when explicitly requested", TOOL_REMEDIAL_QUIZ in drill_names, f"Selected: {drill_names}")
        passed_count += 1

        # TEST 4: Recommendation Prioritizes Imminent Exam and Weak Topic
        print("\n--- TEST 4: Multi-Signal Priority: Imminent Exam & Weak Topic ---")
        today = date.today()
        student1 = Student(id=1, email="alice@test.edu", name="Alice", password_hash="pw", course="B.Tech", semester=6)
        student1.subjects = json.dumps(["Deep Learning", "Operating Systems"])
        db.add(student1)

        # Imminent exam in 2 days for Deep Learning
        dl_exam = Exam(student_id=1, subject="Deep Learning", exam_date=today + timedelta(days=2), created_at=datetime.now())
        os_exam = Exam(student_id=1, subject="Operating Systems", exam_date=today + timedelta(days=14), created_at=datetime.now())
        db.add_all([dl_exam, os_exam])

        # Weak score attempt in Deep Learning (35%)
        qa = QuizAttempt(student_id=1, subject="Deep Learning", score_percentage=35.0, total_questions=10, correct_answers=3, incorrect_answers=7, attempted_at=datetime.now())
        db.add(qa)
        db.flush()

        # Question mistake
        qr = QuestionResponse(
            student_id=1,
            quiz_attempt_id=qa.id,
            subject="Deep Learning",
            topic="CNN Backprop",
            question_text="How does backprop update convolution filters?",
            selected_answer="Direct summation",
            correct_answer="Chain rule gradient descent",
            is_correct=False,
            created_at=datetime.now()
        )
        db.add(qr)
        db.commit()

        rec_res = execute_personalized_recommendations(student_id=1, db=db)
        recs = rec_res.get("recommendations", [])
        log_test("Recommendations generated", len(recs) > 0, f"Total recs: {len(recs)}")

        top_rec = recs[0]
        has_dl = "Deep Learning" in top_rec.get("subject", "") or "Deep Learning" in top_rec.get("title", "")
        log_test("Imminent exam and weak topic prioritized", has_dl and top_rec.get("priority") == "High", f"Top rec title: {top_rec.get('title')}, prio: {top_rec.get('priority')}")
        
        has_why = bool(top_rec.get("reason") or top_rec.get("explanation"))
        log_test("Clear evidence-based rationale provided", has_why, f"Reason: {top_rec.get('reason')}")
        passed_count += 1

        # TEST 5: Distinguishing Completed from Pending Tasks
        print("\n--- TEST 5: Distinguish Completed Work from Pending Work ---")
        student2 = Student(id=2, email="bob@test.edu", name="Bob", password_hash="pw", course="B.Tech", semester=6)
        student2.subjects = json.dumps(["Algorithms", "Computer Networks"])
        db.add(student2)

        tasks2 = [
            {
                "id": "task_2_1",
                "subject": "Algorithms",
                "topic": "Dynamic Programming",
                "activity": "Solve Knapsack Problems",
                "duration_minutes": 45,
                "priority": "High",
                "completed": True,
                "reason": "Master DP transitions"
            },
            {
                "id": "task_2_2",
                "subject": "Computer Networks",
                "topic": "TCP Congestion Control",
                "activity": "Review Slow Start and AIMD",
                "duration_minutes": 45,
                "priority": "Medium",
                "completed": False,
                "reason": "Emerging gap in transport layer protocols"
            }
        ]

        plan2 = StudyPlan(
            student_id=2,
            plan_date=today,
            target_minutes=90,
            total_allocated_minutes=90,
            tasks=json.dumps(tasks2),
            created_at=datetime.now(),
            updated_at=datetime.now()
        )
        db.add(plan2)
        db.commit()

        planner_res = execute_adaptive_study_planner(student_id=2, db=db)
        log_test("Completed and pending task counts differentiated", planner_res["completed_tasks_count"] == 1 and planner_res["pending_tasks_count"] == 1, f"Completed: {planner_res['completed_tasks_count']}, Pending: {planner_res['pending_tasks_count']}")
        log_test("all_completed flag correctly False", planner_res["all_completed"] is False, "Not all completed")

        context2 = {
            "study_plan_tasks": tasks2,
            "upcoming_exams": []
        }
        recs2 = generate_deterministic_fallback(weak_topics=[], context=context2)
        pending_rec_found = any("Computer Networks" in r.get("subject", "") for r in recs2)
        log_test("Recommendations focus on pending work", pending_rec_found, f"Recs targeted pending task")
        passed_count += 1

        # TEST 6: All Tasks Completed Explains Optional Practice
        print("\n--- TEST 6: All Tasks Completed Feedback & Practice Status ---")
        student3 = Student(id=3, email="carol@test.edu", name="Carol", password_hash="pw", course="B.Tech", semester=6)
        student3.subjects = json.dumps(["Database Systems"])
        db.add(student3)

        tasks3 = [
            {
                "id": "task_3_1",
                "subject": "Database Systems",
                "topic": "B-Tree Indexing",
                "activity": "Read Lecture Slides",
                "duration_minutes": 60,
                "priority": "Normal",
                "completed": True,
                "reason": "Core index architectures"
            }
        ]

        plan3 = StudyPlan(
            student_id=3,
            plan_date=today,
            target_minutes=60,
            total_allocated_minutes=60,
            tasks=json.dumps(tasks3),
            created_at=datetime.now(),
            updated_at=datetime.now()
        )
        db.add(plan3)
        db.commit()

        planner_res3 = execute_adaptive_study_planner(student_id=3, db=db)
        log_test("all_completed flag correctly True", planner_res3["all_completed"] is True, "All daily tasks completed")

        context3 = {
            "study_plan_tasks": tasks3,
            "upcoming_exams": []
        }
        recs3 = generate_deterministic_fallback(weak_topics=[], context=context3)
        rec3 = recs3[0]
        is_optional = "optional" in (rec3.get("explanation", "") + " " + rec3.get("reason", "")).lower()
        log_test("Explains that further practice is optional when plan completed", is_optional, f"Rec reason: {rec3.get('reason')}")
        passed_count += 1

        # TEST 7: All Tasks Completed with Imminent Exam Explains Targeted Review
        print("\n--- TEST 7: Completed Plan with Imminent Exam Prioritizes Final Prep ---")
        tasks4 = [
            {
                "id": "task_4_1",
                "subject": "Compiler Design",
                "topic": "LL(1) Parsing",
                "activity": "Grammar transformation practice",
                "duration_minutes": 60,
                "priority": "High",
                "completed": True,
                "reason": "Exam preparation"
            }
        ]
        context4 = {
            "study_plan_tasks": tasks4,
            "upcoming_exams": [
                {
                    "subject": "Compiler Design",
                    "exam_date": (today + timedelta(days=2)).isoformat(),
                    "days_left": 2
                }
            ]
        }
        recs4 = generate_deterministic_fallback(weak_topics=[], context=context4)
        rec4 = recs4[0]
        full_text4 = (rec4.get("title", "") + " " + rec4.get("explanation", "") + " " + rec4.get("reason", "")).lower()
        has_exam_notice = "exam" in full_text4 and "2" in full_text4
        log_test("Recognizes completed plan while highlighting imminent exam", has_exam_notice, f"Title: {rec4.get('title')}")
        passed_count += 1

        # TEST 8: Full End-to-End Orchestrator Pipeline for 'What should I study today?'
        print("\n--- TEST 8: Full End-to-End Pipeline for 'What should I study today?' ---")
        student5 = Student(id=5, email="david@test.edu", name="David", password_hash="pw", course="B.Tech", semester=6)
        student5.subjects = json.dumps(["Machine Learning", "Cloud Computing"])
        db.add(student5)

        ml_exam = Exam(student_id=5, subject="Machine Learning", exam_date=today + timedelta(days=3), created_at=datetime.now())
        db.add(ml_exam)

        qa5 = QuizAttempt(student_id=5, subject="Machine Learning", score_percentage=40.0, total_questions=5, correct_answers=2, incorrect_answers=3, attempted_at=datetime.now())
        db.add(qa5)

        conv5 = Conversation(student_id=5, title="Study Session", created_at=datetime.now(), updated_at=datetime.now())
        db.add(conv5)
        db.commit()

        agent_res = process_agent_request(
            query="What should I study today based on my performance? I have 90 minutes available.",
            student_id=5,
            db=db,
            conversation_id=conv5.id
        )

        executed_tools = agent_res.get("executed_tools", [])
        response_text = agent_res.get("response", "")

        log_test("Remedial quiz tool NOT executed", TOOL_REMEDIAL_QUIZ not in executed_tools, f"Executed: {executed_tools}")
        log_test("Study planner, exam, and recommendations tools executed", TOOL_STUDY_PLANNER in executed_tools and TOOL_EXAM_TIMETABLE in executed_tools and TOOL_RECOMMENDATIONS in executed_tools, f"Executed: {executed_tools}")
        log_test("Response contains subject and study plan guidance", "Machine Learning" in response_text and ("Study Plan" in response_text or "Plan" in response_text or "Recommended" in response_text), "Found subject and plan in synthesized response")
        log_test("Response avoids raw quiz answer dumps", "Correct Answer: Option" not in response_text, "No raw quiz answer dumps present")
        passed_count += 1

        print("\n==================================================")
        print(f"ALL {passed_count}/{passed_count} PHASE 6 - PART 5 TEST SUITES PASSED SUCCESSFULLY!")
        print("==================================================")

    finally:
        db.close()
        Base.metadata.drop_all(bind=engine)

if __name__ == "__main__":
    run_tests()
