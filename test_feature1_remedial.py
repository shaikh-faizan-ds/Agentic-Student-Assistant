import requests
import json
import sys

BASE_URL = "http://127.0.0.1:8000"

def log_test(name, passed, detail=""):
    status = "PASS" if passed else "FAIL"
    print(f"[{status}] {name} - {detail}")
    return passed

def run_feature1_tests():
    all_passed = True
    print("==================================================")
    print("RUNNING FEATURE 1: REMEDIAL QUIZ GENERATOR TESTS")
    print("==================================================")

    # 1. Login or create student
    student_email = "remedial_test_student@example.com"
    pwd = "password123"
    res = requests.post(f"{BASE_URL}/students", json={"name": "Remedial Student", "email": student_email, "password": pwd})
    if res.status_code == 400:
        res = requests.post(f"{BASE_URL}/students/login", json={"email": student_email, "password": pwd})
    data = res.json()
    token = data.get("token")
    student_id = data.get("student", {}).get("id")
    headers = {"Authorization": f"Bearer {token}"}

    all_passed &= log_test("Student Auth (Token issued)", token is not None and res.status_code == 200, f"student_id={student_id}")

    # 2. Test empty mistakes response
    # For a fresh student or after clearing mistakes, it should return status: 'empty'
    # First test unauthenticated rejection
    res_unauth = requests.post(f"{BASE_URL}/generate-remedial-quiz?student_id={student_id}")
    all_passed &= log_test("Reject unauthenticated remedial quiz call (401)", res_unauth.status_code == 401, f"status={res_unauth.status_code}")

    # IDOR check: Student cannot generate remedial quiz for another student id
    other_id = student_id + 999
    res_idor = requests.post(f"{BASE_URL}/generate-remedial-quiz?student_id={other_id}", headers=headers)
    all_passed &= log_test("Prevent IDOR on /generate-remedial-quiz (403)", res_idor.status_code == 403, f"status={res_idor.status_code}")

    # Seed some mistakes by submitting a quiz with incorrect answers
    quiz_submission = [
        {
            "topic": "Machine Learning",
            "subject": "AI",
            "question": "What is the primary objective of Gradient Descent?",
            "selected_answer": "Maximize loss function",
            "correct_answer": "Minimize loss function",
            "correct": False
        },
        {
            "topic": "Machine Learning",
            "subject": "AI",
            "question": "Which algorithm is non-parametric?",
            "selected_answer": "Linear Regression",
            "correct_answer": "k-Nearest Neighbors",
            "correct": False
        },
        {
            "topic": "Neural Networks",
            "subject": "AI",
            "question": "What does backpropagation calculate?",
            "selected_answer": "Forward outputs only",
            "correct_answer": "Gradients of the loss function with respect to weights",
            "correct": False
        }
    ]

    res_sub = requests.post(
        f"{BASE_URL}/analyze-performance?student_id={student_id}&material=AI_Notes.pdf",
        headers=headers,
        json=quiz_submission
    )
    all_passed &= log_test("Seed quiz with mistakes", res_sub.status_code == 200, f"status={res_sub.status_code}")

    # 3. Call POST /generate-remedial-quiz
    res_remedial = requests.post(
        f"{BASE_URL}/generate-remedial-quiz?student_id={student_id}&subject=AI",
        headers=headers
    )
    all_passed &= log_test("Generate Remedial Quiz (200 OK)", res_remedial.status_code == 200, f"status={res_remedial.status_code}")
    
    if res_remedial.status_code == 200:
        rem_data = res_remedial.json()
        questions = rem_data.get("questions", [])
        all_passed &= log_test("Returns exactly 5 remedial questions", len(questions) == 5, f"count={len(questions)}")
        
        # Verify structure of each question
        structure_valid = True
        for q in questions:
            if not (q.get("question") and len(q.get("options", [])) == 4 and q.get("correct_answer") and q.get("explanation")):
                structure_valid = False
                break
        all_passed &= log_test("Each remedial question has question, 4 options, correct_answer & explanation", structure_valid)
        all_passed &= log_test("Response marked as is_remedial=True", rem_data.get("is_remedial") is True)
        all_passed &= log_test("Identifies weak topics correctly", len(rem_data.get("weak_topics", [])) > 0)

    print("\n==================================================")
    print(f"FEATURE 1 TESTS: {'ALL PASSED' if all_passed else 'SOME FAILED'}")
    print("==================================================")
    return all_passed

if __name__ == "__main__":
    success = run_feature1_tests()
    sys.exit(0 if success else 1)
