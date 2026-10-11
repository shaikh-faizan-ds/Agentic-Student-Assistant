import requests
import json
import sys

BASE_URL = "http://127.0.0.1:8000"

def log_test(name, passed, detail=""):
    status = "PASS" if passed else "FAIL"
    print(f"[{status}] {name} - {detail}")
    if not passed:
        return False
    return True

def run_tests():
    all_passed = True
    print("==================================================")
    print("STARTING SECURITY & REGRESSION VERIFICATION SUITE")
    print("==================================================")

    # 1. Test Login to get tokens for Student A and Student B
    # Let's inspect student 4 and 8 or student emails from DB
    from backend.database import SessionLocal
    from backend.models import Student
    db = SessionLocal()
    students = db.query(Student).all()
    print(f"Found {len(students)} students in DB: {[(s.id, s.email) for s in students]}")
    
    # We will log in as two existing students or create test sessions
    # Let's test with test accounts
    student_a_email = "security_test_a@example.com"
    student_b_email = "security_test_b@example.com"
    pwd = "password123"

    # Register Student A
    res_a = requests.post(f"{BASE_URL}/students", json={"name": "Sec Student A", "email": student_a_email, "password": pwd})
    if res_a.status_code == 400: # already exists, login
        res_a = requests.post(f"{BASE_URL}/students/login", json={"email": student_a_email, "password": pwd})
    
    data_a = res_a.json()
    token_a = data_a.get("token")
    id_a = data_a.get("student", {}).get("id")
    all_passed &= log_test("Student A Auth (Token issued)", token_a is not None and res_a.status_code == 200, f"id={id_a}")

    # Register Student B
    res_b = requests.post(f"{BASE_URL}/students", json={"name": "Sec Student B", "email": student_b_email, "password": pwd})
    if res_b.status_code == 400: # already exists, login
        res_b = requests.post(f"{BASE_URL}/students/login", json={"email": student_b_email, "password": pwd})

    data_b = res_b.json()
    token_b = data_b.get("token")
    id_b = data_b.get("student", {}).get("id")
    all_passed &= log_test("Student B Auth (Token issued)", token_b is not None and res_b.status_code == 200, f"id={id_b}")

    headers_a = {"Authorization": f"Bearer {token_a}"}
    headers_b = {"Authorization": f"Bearer {token_b}"}

    # 2. Test Unauthenticated Access Rejection (HTTP 401)
    res_no_token = requests.get(f"{BASE_URL}/mistakes?student_id={id_a}")
    all_passed &= log_test("Reject unauthenticated /mistakes (401)", res_no_token.status_code == 401, f"status={res_no_token.status_code}")

    res_no_token_exams = requests.get(f"{BASE_URL}/exams?student_id={id_a}")
    all_passed &= log_test("Reject unauthenticated /exams (401)", res_no_token_exams.status_code == 401, f"status={res_no_token_exams.status_code}")

    res_no_token_plan = requests.get(f"{BASE_URL}/study-plan?student_id={id_a}")
    all_passed &= log_test("Reject unauthenticated /study-plan (401)", res_no_token_plan.status_code == 401, f"status={res_no_token_plan.status_code}")

    # 3. Test Invalid & Tampered Token Rejection (HTTP 401)
    res_bad_token = requests.get(f"{BASE_URL}/mistakes?student_id={id_a}", headers={"Authorization": "Bearer invalid_secret_token_12345"})
    all_passed &= log_test("Reject invalid Bearer token (401)", res_bad_token.status_code == 401, f"status={res_bad_token.status_code}")

    # 4. Test Cross-Student IDOR Access Rejection (HTTP 403 Forbidden)
    # Student A attempts to access Student B's mistakes
    res_idor_mistakes = requests.get(f"{BASE_URL}/mistakes?student_id={id_b}", headers=headers_a)
    all_passed &= log_test("Reject Student A reading Student B /mistakes (403 Forbidden)", res_idor_mistakes.status_code == 403, f"status={res_idor_mistakes.status_code}")

    # Student A attempts to access Student B's exams
    res_idor_exams = requests.get(f"{BASE_URL}/exams?student_id={id_b}", headers=headers_a)
    all_passed &= log_test("Reject Student A reading Student B /exams (403 Forbidden)", res_idor_exams.status_code == 403, f"status={res_idor_exams.status_code}")

    # Student A attempts to access Student B's study materials
    res_idor_materials = requests.get(f"{BASE_URL}/study-materials?student_id={id_b}", headers=headers_a)
    all_passed &= log_test("Reject Student A reading Student B /study-materials (403 Forbidden)", res_idor_materials.status_code == 403, f"status={res_idor_materials.status_code}")

    # Student A attempts to access Student B's study plan
    res_idor_plan = requests.get(f"{BASE_URL}/study-plan?student_id={id_b}", headers=headers_a)
    all_passed &= log_test("Reject Student A reading Student B /study-plan (403 Forbidden)", res_idor_plan.status_code == 403, f"status={res_idor_plan.status_code}")

    # Student A attempts to generate a study plan for Student B
    res_idor_gen_plan = requests.post(f"{BASE_URL}/study-plan/generate", json={"student_id": id_b, "target_minutes": 60}, headers=headers_a)
    all_passed &= log_test("Reject Student A generating plan for Student B (403 Forbidden)", res_idor_gen_plan.status_code == 403, f"status={res_idor_gen_plan.status_code}")

    # Student A attempts to update Student B's profile
    res_idor_profile = requests.put(f"{BASE_URL}/students/{id_b}/profile", json={"course": "Hacked", "branch": "CS", "year": 4, "semester": 8, "subjects": ["Security"]}, headers=headers_a)
    all_passed &= log_test("Reject Student A modifying Student B profile (403 Forbidden)", res_idor_profile.status_code == 403, f"status={res_idor_profile.status_code}")

    # 5. Legitimate Access Tests (HTTP 200)
    res_legit_mistakes = requests.get(f"{BASE_URL}/mistakes?student_id={id_a}", headers=headers_a)
    all_passed &= log_test("Student A legitimate /mistakes access (200 OK)", res_legit_mistakes.status_code == 200, f"count={len(res_legit_mistakes.json().get('mistakes', []))}")

    res_legit_exams = requests.get(f"{BASE_URL}/exams?student_id={id_a}", headers=headers_a)
    all_passed &= log_test("Student A legitimate /exams access (200 OK)", res_legit_exams.status_code == 200, f"count={len(res_legit_exams.json().get('exams', []))}")

    # 6. Exam Creation, Update, and Isolation
    res_create_exam = requests.post(f"{BASE_URL}/exams", json={"student_id": id_a, "subject": "Distributed Systems", "exam_date": "2026-11-20"}, headers=headers_a)
    all_passed &= log_test("Student A create exam (200 OK)", res_create_exam.status_code == 200)
    exam_id = res_create_exam.json().get("exam", {}).get("id")

    # Student B tries to update Student A's exam
    res_b_update_a_exam = requests.put(f"{BASE_URL}/exams/{exam_id}", json={"student_id": id_b, "subject": "Hacked Subject", "exam_date": "2026-11-20"}, headers=headers_b)
    all_passed &= log_test("Reject Student B modifying Student A exam (403 Forbidden)", res_b_update_a_exam.status_code == 403)

    # Student B tries to delete Student A's exam
    res_b_delete_a_exam = requests.delete(f"{BASE_URL}/exams/{exam_id}?student_id={id_b}", headers=headers_b)
    all_passed &= log_test("Reject Student B deleting Student A exam (403 Forbidden)", res_b_delete_a_exam.status_code == 403)

    # Student A deletes their own exam
    res_a_delete_a_exam = requests.delete(f"{BASE_URL}/exams/{exam_id}?student_id={id_a}", headers=headers_a)
    all_passed &= log_test("Student A delete own exam (200 OK)", res_a_delete_a_exam.status_code == 200)

    # 7. Logout & Token Revocation
    res_logout = requests.post(f"{BASE_URL}/students/logout", headers=headers_a)
    all_passed &= log_test("Student A logout (200 OK)", res_logout.status_code == 200)

    # Request with revoked token should now return 401
    res_after_logout = requests.get(f"{BASE_URL}/mistakes?student_id={id_a}", headers=headers_a)
    all_passed &= log_test("Reject revoked token after logout (401 Unauthorized)", res_after_logout.status_code == 401, f"detail={res_after_logout.json().get('detail')}")

    # 8. Password Security Verification in DB
    from backend.models import StudentSession
    sessions = db.query(StudentSession).filter(StudentSession.student_id == id_a).all()
    plain_token_found = any(s.token_hash == token_a for s in sessions)
    all_passed &= log_test("Token stored ONLY as cryptographic hash (not plain text)", not plain_token_found, "Plain token not in DB")

    db.close()
    print("==================================================")
    if all_passed:
        print("ALL SECURITY & AUTHORIZATION TESTS PASSED SUCCESSFULLY!")
    else:
        print("SOME TESTS FAILED! Inspect the logs above.")
    print("==================================================")
    return all_passed

if __name__ == "__main__":
    success = run_tests()
    sys.exit(0 if success else 1)
