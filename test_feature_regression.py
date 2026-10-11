import requests
import json
import sys

BASE_URL = "http://127.0.0.1:8000"

def run_feature_regression():
    print("==================================================")
    print("RUNNING FEATURE REGRESSION & COMPATIBILITY CHECKS")
    print("==================================================")
    all_passed = True

    # Login as an existing student (e.g., student 4)
    # Let's inspect student 4 in DB
    from backend.database import SessionLocal
    from backend.models import Student, StudyMaterial, QuizAttempt
    db = SessionLocal()
    student4 = db.query(Student).filter(Student.id == 4).first()
    print(f"Targeting student {student4.id} ({student4.email}) for feature tests")
    
    # We can create a direct session for student 4 using backend auth helper
    from backend.auth import create_student_session
    token = create_student_session(db, student4.id)
    headers = {"Authorization": f"Bearer {token}"}
    print(f"Created direct test session for student 4: {token[:12]}...")

    # 1. Profile retrieval / me
    res_me = requests.get(f"{BASE_URL}/students/me", headers=headers)
    p1 = (res_me.status_code == 200 and res_me.json().get("student", {}).get("id") == 4)
    print(f"[{'PASS' if p1 else 'FAIL'}] GET /students/me - {res_me.json().get('student', {}).get('email')}")
    all_passed &= p1

    # 2. Study materials
    res_mat = requests.get(f"{BASE_URL}/study-materials?student_id=4", headers=headers)
    p2 = (res_mat.status_code == 200 and res_mat.json().get("status") == "success")
    materials = res_mat.json().get("materials", [])
    print(f"[{'PASS' if p2 else 'FAIL'}] GET /study-materials - count={len(materials)}")
    all_passed &= p2

    # 3. Question history
    res_hist = requests.get(f"{BASE_URL}/question-history?student_id=4", headers=headers)
    p3 = (res_hist.status_code == 200 and res_hist.json().get("status") == "success")
    print(f"[{'PASS' if p3 else 'FAIL'}] GET /question-history - count={len(res_hist.json().get('history', []))}")
    all_passed &= p3

    # 4. Performance history
    res_perf = requests.get(f"{BASE_URL}/performance-history?student_id=4", headers=headers)
    p4 = (res_perf.status_code == 200 and res_perf.json().get("status") == "success")
    print(f"[{'PASS' if p4 else 'FAIL'}] GET /performance-history - count={len(res_perf.json().get('attempts', []))}")
    all_passed &= p4

    # 5. Question-Level Mistakes
    res_mist = requests.get(f"{BASE_URL}/mistakes?student_id=4&incorrect_only=true", headers=headers)
    p5 = (res_mist.status_code == 200 and res_mist.json().get("status") == "success")
    print(f"[{'PASS' if p5 else 'FAIL'}] GET /mistakes - count={len(res_mist.json().get('mistakes', []))}")
    all_passed &= p5

    # 6. PYQ Materials
    res_pyq = requests.get(f"{BASE_URL}/pyq-materials?student_id=4", headers=headers)
    p6 = (res_pyq.status_code == 200 and res_pyq.json().get("status") == "success")
    print(f"[{'PASS' if p6 else 'FAIL'}] GET /pyq-materials - count={len(res_pyq.json().get('pyqs', []))}")
    all_passed &= p6

    # 7. Exam Timetable
    res_exam = requests.get(f"{BASE_URL}/exams?student_id=4", headers=headers)
    p7 = (res_exam.status_code == 200 and res_exam.json().get("status") == "success")
    print(f"[{'PASS' if p7 else 'FAIL'}] GET /exams - count={len(res_exam.json().get('exams', []))}")
    all_passed &= p7

    # 8. Adaptive Study Plan
    res_plan = requests.get(f"{BASE_URL}/study-plan?student_id=4", headers=headers)
    p8 = (res_plan.status_code == 200 and res_plan.json().get("status") == "success")
    print(f"[{'PASS' if p8 else 'FAIL'}] GET /study-plan - status={res_plan.status_code}")
    all_passed &= p8

    # 9. Verify cross-student IDOR on student 8's data when authenticated as student 4
    res_cross_mistakes = requests.get(f"{BASE_URL}/mistakes?student_id=8&incorrect_only=true", headers=headers)
    p9 = (res_cross_mistakes.status_code == 403)
    print(f"[{'PASS' if p9 else 'FAIL'}] IDOR Protection: Student 4 cannot view Student 8 mistakes (403 Forbidden)")
    all_passed &= p9

    db.close()
    print("==================================================")
    if all_passed:
        print("ALL REGRESSION & COMPATIBILITY CHECKS PASSED!")
    else:
        print("SOME CHECKS FAILED!")
    print("==================================================")
    return all_passed

if __name__ == "__main__":
    success = run_feature_regression()
    sys.exit(0 if success else 1)
