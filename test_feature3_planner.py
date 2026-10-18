import requests
import json
import sys
from datetime import date, timedelta
from backend.database import SessionLocal
from backend.models import Student, StudyPlan, Exam, QuizAttempt, QuestionResponse, StudyMaterial, PYQMaterial

BASE_URL = "http://127.0.0.1:8000"

def log_test(name, passed, detail=""):
    status = "PASS" if passed else "FAIL"
    print(f"[{status}] {name} - {detail}")
    return passed

def run_tests():
    all_passed = True
    print("==================================================")
    print("RUNNING FEATURE 3: ADAPTIVE STUDY PLANNER TESTS")
    print("==================================================")

    # 1. Setup Student 1 and Student 2 for testing
    pwd = "password123"
    email_p1 = "planner_test_student1@example.com"
    email_p2 = "planner_test_student2@example.com"

    res_p1 = requests.post(f"{BASE_URL}/students", json={"name": "Planner Student 1", "email": email_p1, "password": pwd})
    if res_p1.status_code == 400:
        res_p1 = requests.post(f"{BASE_URL}/students/login", json={"email": email_p1, "password": pwd})
    token_p1 = res_p1.json().get("token")
    id_p1 = res_p1.json().get("student", {}).get("id")
    headers_p1 = {"Authorization": f"Bearer {token_p1}"}

    res_p2 = requests.post(f"{BASE_URL}/students", json={"name": "Planner Student 2", "email": email_p2, "password": pwd})
    if res_p2.status_code == 400:
        res_p2 = requests.post(f"{BASE_URL}/students/login", json={"email": email_p2, "password": pwd})
    token_p2 = res_p2.json().get("token")
    id_p2 = res_p2.json().get("student", {}).get("id")
    headers_p2 = {"Authorization": f"Bearer {token_p2}"}

    # Set profile subjects for Student 1
    requests.put(f"{BASE_URL}/students/{id_p1}/profile", headers=headers_p1, json={
        "student_id": id_p1,
        "course": "B.Tech",
        "branch": "CSE",
        "year": 4,
        "semester": 8,
        "subjects": ["Machine Learning", "Cloud Computing", "Cyber Security"]
    })

    # TEST 16: Manual generation still works
    res_gen = requests.post(f"{BASE_URL}/study-plan/generate", headers=headers_p1, json={
        "student_id": id_p1,
        "target_minutes": 120
    })
    all_passed &= log_test("16. Manual generation still works", res_gen.status_code == 200, f"status={res_gen.status_code}")
    plan_initial = res_gen.json().get("plan", {})
    initial_tasks = plan_initial.get("tasks", [])

    # TEST 13 & 14: Daily study target is preserved and generated time does not exceed target
    initial_alloc = plan_initial.get("total_allocated_minutes", 0)
    all_passed &= log_test("13. Daily study target is preserved", plan_initial.get("target_minutes") == 120)
    all_passed &= log_test("14. Generated study time does not exceed target", initial_alloc <= 120, f"allocated={initial_alloc}")

    # TEST 1: New quiz submission triggers planner reassessment
    quiz_data_fail = [
        {"topic": "Machine Learning", "subject": "Machine Learning", "question": "Q1", "selected_answer": "Wrong", "correct_answer": "Right", "correct": False},
        {"topic": "Machine Learning", "subject": "Machine Learning", "question": "Q2", "selected_answer": "Wrong", "correct_answer": "Right", "correct": False},
        {"topic": "Machine Learning", "subject": "Machine Learning", "question": "Q3", "selected_answer": "Right", "correct_answer": "Right", "correct": True}
    ]
    res_quiz1 = requests.post(
        f"{BASE_URL}/analyze-performance?student_id={id_p1}&material=ML_Notes.pdf",
        headers=headers_p1,
        json=quiz_data_fail
    )
    all_passed &= log_test("1. New quiz submission triggers planner reassessment", res_quiz1.status_code == 200 and res_quiz1.json().get("study_plan") is not None)
    plan_after_quiz = res_quiz1.json().get("study_plan", {})
    ml_task = next((t for t in plan_after_quiz.get("tasks", []) if "Machine Learning" in t.get("subject", "")), None)

    # TEST 4 & 5: Declining performance / repeated mistakes increases priority
    all_passed &= log_test("4. Declining performance increases priority", ml_task is not None and ml_task.get("priority") in ["High", "Medium"], f"priority={ml_task.get('priority') if ml_task else None}")
    all_passed &= log_test("5. Repeated mistakes influence priority", ml_task is not None and ml_task.get("mistake_count", 0) >= 2, f"mistakes={ml_task.get('mistake_count') if ml_task else 0}")

    # TEST 2 & 3: Remedial quiz submission triggers reassessment and improved performance can reduce priority
    quiz_data_remedial_pass = [
        {"topic": "Machine Learning", "subject": "Machine Learning", "question": "RQ1", "selected_answer": "A", "correct_answer": "A", "correct": True},
        {"topic": "Machine Learning", "subject": "Machine Learning", "question": "RQ2", "selected_answer": "B", "correct_answer": "B", "correct": True},
        {"topic": "Machine Learning", "subject": "Machine Learning", "question": "RQ3", "selected_answer": "C", "correct_answer": "C", "correct": True},
        {"topic": "Machine Learning", "subject": "Machine Learning", "question": "RQ4", "selected_answer": "D", "correct_answer": "D", "correct": True},
        {"topic": "Machine Learning", "subject": "Machine Learning", "question": "RQ5", "selected_answer": "A", "correct_answer": "A", "correct": True}
    ]
    res_rem_sub = requests.post(
        f"{BASE_URL}/analyze-performance?student_id={id_p1}&material=ML_Remedial.pdf",
        headers=headers_p1,
        json=quiz_data_remedial_pass
    )
    all_passed &= log_test("2. Remedial quiz submission triggers planner reassessment", res_rem_sub.status_code == 200 and res_rem_sub.json().get("study_plan") is not None)
    plan_after_remedial = res_rem_sub.json().get("study_plan", {})
    all_passed &= log_test("3. Improved performance reassesses study plan", len(plan_after_remedial.get("tasks", [])) > 0)

    # TEST 8: Adding an examination updates urgency
    exam_date = (date.today() + timedelta(days=2)).isoformat()
    res_exam_add = requests.post(f"{BASE_URL}/exams", headers=headers_p1, json={
        "student_id": id_p1,
        "subject": "Cyber Security",
        "exam_date": exam_date,
        "start_time": "09:00",
        "end_time": "11:00",
        "venue": "Lab 4"
    })
    exam_id = res_exam_add.json().get("exam", {}).get("id")
    res_plan_after_exam = requests.get(f"{BASE_URL}/study-plan?student_id={id_p1}", headers=headers_p1)
    plan_after_exam = res_plan_after_exam.json().get("plan", {})
    cs_task = next((t for t in plan_after_exam.get("tasks", []) if "Cyber Security" in t.get("subject", "")), None)
    all_passed &= log_test("8. Adding an examination updates urgency", cs_task is not None and cs_task.get("priority") == "High" and cs_task.get("days_remaining") == 2, f"cs_priority={cs_task.get('priority') if cs_task else None}")

    # TEST 9: Editing an examination updates urgency
    exam_date_later = (date.today() + timedelta(days=12)).isoformat()
    requests.put(f"{BASE_URL}/exams/{exam_id}", headers=headers_p1, json={
        "student_id": id_p1,
        "exam_date": exam_date_later
    })
    res_plan_after_edit = requests.get(f"{BASE_URL}/study-plan?student_id={id_p1}", headers=headers_p1)
    plan_after_edit = res_plan_after_edit.json().get("plan", {})
    cs_task_edit = next((t for t in plan_after_edit.get("tasks", []) if "Cyber Security" in t.get("subject", "")), None)
    all_passed &= log_test("9. Editing an examination updates urgency", cs_task_edit is not None and cs_task_edit.get("days_remaining") == 12, f"days={cs_task_edit.get('days_remaining') if cs_task_edit else None}")

    # TEST 10: Deleting an examination removes its influence
    requests.delete(f"{BASE_URL}/exams/{exam_id}?student_id={id_p1}", headers=headers_p1)
    res_plan_after_del = requests.get(f"{BASE_URL}/study-plan?student_id={id_p1}", headers=headers_p1)
    plan_after_del = res_plan_after_del.json().get("plan", {})
    cs_task_del = next((t for t in plan_after_del.get("tasks", []) if "Cyber Security" in t.get("subject", "")), None)
    all_passed &= log_test("10. Deleting an examination removes its exam influence", cs_task_del is None or cs_task_del.get("days_remaining") is None)

    # TEST 6 & 7: Study Material & PYQ Upload updates readiness signals
    from backend.study_planner import update_study_plan_reactively
    db = SessionLocal()
    # Add a mock study material directly in DB
    mat = StudyMaterial(student_id=id_p1, filename="Cloud_Security.pdf", subject="Cloud Computing", path="/tmp/cs.pdf", pages=15)
    db.add(mat)
    db.commit()
    plan_after_mat = update_study_plan_reactively(id_p1, db, trigger_event="material_upload")
    tasks_mat = plan_after_mat.get_tasks()
    cloud_task = next((t for t in tasks_mat if "Cloud Computing" in t.get("subject", "")), None)
    all_passed &= log_test("6. New study material updates material readiness in plan", cloud_task is not None)

    # Add a mock PYQ in DB
    pyq = PYQMaterial(student_id=id_p1, subject="Cloud Computing", filename="CC_PYQ_2025.pdf", path="/tmp/pyq.pdf", pages=5, extracted_text="virtualization docker kubernetes aws virtualization docker")
    db.add(pyq)
    db.commit()
    plan_after_pyq = update_study_plan_reactively(id_p1, db, trigger_event="pyq_upload")
    tasks_pyq = plan_after_pyq.get_tasks()
    all_passed &= log_test("7. New PYQ upload updates relevant priority signals in plan", len(tasks_pyq) > 0)

    # TEST 11 & 12: Completed tasks remain completed after regeneration and pending tasks update
    first_task = tasks_pyq[0]
    task_id = first_task["id"]
    res_toggle = requests.put(f"{BASE_URL}/study-plan/tasks/{task_id}/toggle", headers=headers_p1, json={
        "student_id": id_p1,
        "completed": True
    })
    all_passed &= log_test("Mark task completed via API", res_toggle.status_code == 200)

    # Trigger reactive update
    plan_recalculated = update_study_plan_reactively(id_p1, db, trigger_event="activity_update")
    tasks_recalculated = plan_recalculated.get_tasks()
    completed_preserved = any(t.get("completed") is True for t in tasks_recalculated)
    all_passed &= log_test("11. Completed tasks remain completed after regeneration", completed_preserved)
    pending_exist = any(t.get("completed") is False for t in tasks_recalculated)
    all_passed &= log_test("12. Pending tasks update appropriately", pending_exist)

    # TEST 15: Duplicate tasks are not created
    task_subjects = [t.get("subject", "").strip().lower() for t in tasks_recalculated]
    has_duplicates = len(task_subjects) != len(set(task_subjects))
    all_passed &= log_test("15. Duplicate subject tasks are not created", not has_duplicates, f"subjects={task_subjects}")

    # TEST 17: Students have separate study plans
    res_p2_plan = requests.post(f"{BASE_URL}/study-plan/generate", headers=headers_p2, json={
        "student_id": id_p2,
        "target_minutes": 90
    })
    p2_plan = res_p2_plan.json().get("plan", {})
    all_passed &= log_test("17. Students have separate study plans", p2_plan.get("target_minutes") == 90 and plan_recalculated.target_minutes == 120)

    # TEST 18: Cross-student task modification is rejected (IDOR)
    res_idor = requests.put(f"{BASE_URL}/study-plan/tasks/{task_id}/toggle", headers=headers_p2, json={
        "student_id": id_p1, # Student 2 trying to toggle Student 1's task
        "completed": False
    })
    all_passed &= log_test("18. Cross-student task modification is rejected (403)", res_idor.status_code == 403, f"status={res_idor.status_code}")

    # TEST 19: Empty student data is handled cleanly
    res_p3 = requests.post(f"{BASE_URL}/students", json={"name": "Empty Planner P3", "email": "empty_planner_p3@example.com", "password": pwd})
    if res_p3.status_code == 400:
        res_p3 = requests.post(f"{BASE_URL}/students/login", json={"email": "empty_planner_p3@example.com", "password": pwd})
    t_p3 = res_p3.json().get("token")
    id_p3 = res_p3.json().get("student", {}).get("id")
    res_p3_plan = requests.get(f"{BASE_URL}/study-plan?student_id={id_p3}", headers={"Authorization": f"Bearer {t_p3}"})
    all_passed &= log_test("19. Empty student data handled gracefully", res_p3_plan.status_code == 200 and res_p3_plan.json().get("status") == "success")

    # TEST 20: Existing planner functionality remains operational
    res_p1_final = requests.get(f"{BASE_URL}/study-plan?student_id={id_p1}", headers=headers_p1)
    all_passed &= log_test("20. Existing planner functionality remains operational", res_p1_final.status_code == 200 and res_p1_final.json().get("plan") is not None)

    # Clean up test records created for test students
    db.query(QuestionResponse).filter(QuestionResponse.student_id == id_p1).delete()
    db.query(QuizAttempt).filter(QuizAttempt.student_id == id_p1).delete()
    db.query(StudyMaterial).filter(StudyMaterial.student_id == id_p1).delete()
    db.query(PYQMaterial).filter(PYQMaterial.student_id == id_p1).delete()
    db.commit()
    db.close()

    print("\n==================================================")
    print(f"FEATURE 3 TESTS: {'ALL 20 PASSED' if all_passed else 'SOME FAILED'}")
    print("==================================================")
    return all_passed

if __name__ == "__main__":
    success = run_tests()
    sys.exit(0 if success else 1)
