import requests
import json
import sys
from unittest.mock import MagicMock, patch
from datetime import date, timedelta

BASE_URL = "http://127.0.0.1:8000"

def log_test(name, passed, detail=""):
    status = "PASS" if passed else "FAIL"
    print(f"[{status}] {name} - {detail}")
    return passed

def run_tests():
    all_passed = True
    print("==================================================")
    print("RUNNING FEATURE 2: AI-POWERED RECOMMENDATIONS TESTS")
    print("==================================================")

    # 1. Login or register student
    student_email = "feature2_student@example.com"
    pwd = "password123"
    res = requests.post(f"{BASE_URL}/students", json={"name": "Feature2 Student", "email": student_email, "password": pwd})
    if res.status_code == 400:
        res = requests.post(f"{BASE_URL}/students/login", json={"email": student_email, "password": pwd})
    data = res.json()
    token = data.get("token")
    student_id = data.get("student", {}).get("id")
    headers = {"Authorization": f"Bearer {token}"}

    # Register student B for isolation tests
    student_b_email = "feature2_student_b@example.com"
    res_b = requests.post(f"{BASE_URL}/students", json={"name": "Feature2 Student B", "email": student_b_email, "password": pwd})
    if res_b.status_code == 400:
        res_b = requests.post(f"{BASE_URL}/students/login", json={"email": student_b_email, "password": pwd})
    token_b = res_b.json().get("token")
    student_b_id = res_b.json().get("student", {}).get("id")
    headers_b = {"Authorization": f"Bearer {token_b}"}

    # TEST 1: Authenticated student can retrieve recommendations
    res_rec = requests.get(f"{BASE_URL}/recommendations?student_id={student_id}", headers=headers)
    all_passed &= log_test("1. Authenticated student can retrieve recommendations", res_rec.status_code == 200, f"status={res_rec.status_code}")

    # TEST 2: Unauthenticated request returns 401
    res_unauth = requests.get(f"{BASE_URL}/recommendations?student_id={student_id}")
    all_passed &= log_test("2. Unauthenticated request returns 401", res_unauth.status_code == 401, f"status={res_unauth.status_code}")

    # TEST 3: Cross-student data cannot be accessed (IDOR prevention)
    res_cross = requests.get(f"{BASE_URL}/recommendations?student_id={student_b_id}", headers=headers)
    all_passed &= log_test("3. Cross-student data cannot be accessed (403)", res_cross.status_code == 403, f"status={res_cross.status_code}")

    # Seed academic context for Student A:
    # Upcoming exam in 3 days for "Deep Learning"
    exam_date = (date.today() + timedelta(days=3)).isoformat()
    requests.post(f"{BASE_URL}/exams", headers=headers, json={
        "student_id": student_id,
        "subject": "Deep Learning",
        "exam_date": exam_date,
        "start_time": "10:00",
        "end_time": "12:00",
        "venue": "Hall A"
    })

    # Quiz submission: Low score in "Convolutional Neural Networks" (33%), high score in "Data Structures" (100%)
    quiz_data = [
        {
            "topic": "Convolutional Neural Networks",
            "subject": "Deep Learning",
            "question": "What is the primary role of a pooling layer in CNNs?",
            "selected_answer": "Increase image spatial resolution",
            "correct_answer": "Downsample feature maps and reduce spatial dimensions",
            "correct": False
        },
        {
            "topic": "Convolutional Neural Networks",
            "subject": "Deep Learning",
            "question": "Which layer applies convolution kernels?",
            "selected_answer": "Pooling layer",
            "correct_answer": "Convolutional layer",
            "correct": False
        },
        {
            "topic": "Convolutional Neural Networks",
            "subject": "Deep Learning",
            "question": "What activation function is common in modern CNNs?",
            "selected_answer": "ReLU",
            "correct_answer": "ReLU",
            "correct": True
        },
        {
            "topic": "Data Structures",
            "subject": "Computer Science",
            "question": "What is the average time complexity of hash table lookup?",
            "selected_answer": "O(1)",
            "correct_answer": "O(1)",
            "correct": True
        }
    ]

    res_analyze = requests.post(
        f"{BASE_URL}/analyze-performance?student_id={student_id}&material=DL_Chapter3.pdf",
        headers=headers,
        json=quiz_data
    )
    all_passed &= log_test("Seed student quiz performance", res_analyze.status_code == 200)

    # Fetch updated recommendations
    res_rec_updated = requests.get(f"{BASE_URL}/recommendations?student_id={student_id}", headers=headers)
    all_passed &= log_test("Fetch updated recommendations after quiz submission", res_rec_updated.status_code == 200)
    recs_data = res_rec_updated.json()
    recs = recs_data.get("recommendations", [])

    # TEST 4 & 5: Low-performing topic receives suitable priority & High-performing topic not flagged
    cnn_rec = next((r for r in recs if "Convolutional Neural Networks" in r.get("topic", "") or "Deep Learning" in r.get("subject", "") or "CNN" in r.get("title", "")), None)
    ds_rec = next((r for r in recs if "Data Structures" in r.get("topic", "") and r.get("priority") == "High"), None)

    all_passed &= log_test("4. Low-performing topic receives High or Medium priority", cnn_rec is not None and cnn_rec.get("priority") in ["High", "Medium"], f"cnn_rec={cnn_rec.get('title') if cnn_rec else None}")
    all_passed &= log_test("5. High-performing topic (100%) is not incorrectly flagged as High priority", ds_rec is None)

    # TEST 6: Repeated mistakes influence recommendations
    mistake_mentioned = any("mistake" in (r.get("reason", "") + r.get("explanation", "")).lower() or r.get("action_type") in ["remedial_quiz", "practice_quiz"] for r in recs)
    all_passed &= log_test("6. Repeated mistakes influence recommendations / trigger remedial action", mistake_mentioned)

    # TEST 7: Upcoming examination influences recommendations
    exam_influenced = any("exam" in (r.get("reason", "") + r.get("explanation", "") + r.get("title", "")).lower() or r.get("priority") == "High" for r in recs)
    all_passed &= log_test("7. Upcoming examination influences recommendations", exam_influenced)

    # TEST 8: Recommendations use actual student context
    ctx = recs_data.get("context_summary", {})
    all_passed &= log_test("8. Recommendations use actual student context", ctx.get("total_quizzes", 0) > 0 and ctx.get("upcoming_exams", 0) > 0)

    # TEST 9: Student with no quiz history is handled cleanly
    # Create empty student C
    res_c = requests.post(f"{BASE_URL}/students", json={"name": "Fresh Student C", "email": "fresh_c@example.com", "password": pwd})
    if res_c.status_code == 400:
        res_c = requests.post(f"{BASE_URL}/students/login", json={"email": "fresh_c@example.com", "password": pwd})
    token_c = res_c.json().get("token")
    id_c = res_c.json().get("student", {}).get("id")
    res_c_rec = requests.get(f"{BASE_URL}/recommendations?student_id={id_c}", headers={"Authorization": f"Bearer {token_c}"})
    all_passed &= log_test("9. Student with no quiz history handled cleanly", res_c_rec.status_code == 200 and isinstance(res_c_rec.json().get("recommendations"), list))

    # TEST 10: Student with no study materials handled cleanly
    all_passed &= log_test("10. Student with no study materials handled cleanly", res_c_rec.json().get("context_summary", {}).get("study_materials") == 0)

    # TEST 11: Missing PYQ data handled cleanly
    all_passed &= log_test("11. Missing PYQ data handled without failure", res_rec_updated.status_code == 200)

    # Unit Tests for Gemini parsing, fallback, and schema validation
    from backend.recommendation import generate_recommendations, generate_deterministic_fallback

    # TEST 12: Gemini valid response parsed correctly
    fake_gemini_json = json.dumps([
        {
            "title": "Master CNN Backpropagation",
            "explanation": "Review convolutional layers and weight updates.",
            "subject": "Deep Learning",
            "topic": "Convolutional Neural Networks",
            "score_percentage": 33.3,
            "priority": "High",
            "suggested_action": "Practice Remedial Quiz",
            "action_type": "remedial_quiz",
            "action_label": "Practice Remedial Quiz",
            "estimated_study_time": "45 mins",
            "reason": "Recent quiz score was 33.3% and exam approaches in 3 days."
        }
    ])
    mock_resp = MagicMock()
    mock_resp.text = f"```json\n{fake_gemini_json}\n```"
    mock_client = MagicMock()
    mock_client.models.generate_content.return_value = mock_resp

    with patch("backend.recommendation.get_genai_client", return_value=mock_client):
        parsed = generate_recommendations([{"topic": "CNN", "score_percentage": 33.3}])
        all_passed &= log_test("12. Gemini valid response parsed correctly", len(parsed) == 1 and parsed[0]["source"] == "gemini")

    # TEST 13: Gemini malformed response is handled via fallback
    mock_bad_resp = MagicMock()
    mock_bad_resp.text = "This is not valid JSON string at all."
    mock_bad_client = MagicMock()
    mock_bad_client.models.generate_content.return_value = mock_bad_resp

    with patch("backend.recommendation.get_genai_client", return_value=mock_bad_client):
        fb_parsed = generate_recommendations([{"topic": "CNN", "score_percentage": 33.3}])
        all_passed &= log_test("13. Gemini malformed response triggers fallback", len(fb_parsed) > 0 and fb_parsed[0]["source"] == "deterministic_fallback")

    # TEST 14: Gemini API failure / Exception triggers fallback
    with patch("backend.recommendation.get_genai_client", side_effect=Exception("API Connection timeout")):
        fb_err = generate_recommendations([{"topic": "CNN", "score_percentage": 33.3}])
        all_passed &= log_test("14. Gemini API failure triggers fallback", len(fb_err) > 0 and fb_err[0]["source"] == "deterministic_fallback")

    # TEST 15: Recommendation response contains all required fields
    req_fields = ["title", "explanation", "subject", "topic", "priority", "suggested_action", "estimated_study_time", "reason"]
    test_rec = fb_err[0]
    has_all_fields = all(field in test_rec for field in req_fields)
    all_passed &= log_test("15. Recommendation response contains all required fields", has_all_fields, f"missing={[f for f in req_fields if f not in test_rec]}")

    # TEST 16: Existing remedial quiz functionality still works
    res_remedial = requests.post(f"{BASE_URL}/generate-remedial-quiz?student_id={student_id}&subject=Deep Learning", headers=headers)
    all_passed &= log_test("16. Existing remedial quiz functionality still works", res_remedial.status_code == 200 and res_remedial.json().get("status") == "success")

    print("\n==================================================")
    print(f"FEATURE 2 TESTS: {'ALL 16 PASSED' if all_passed else 'SOME FAILED'}")
    print("==================================================")
    return all_passed

if __name__ == "__main__":
    success = run_tests()
    sys.exit(0 if success else 1)
