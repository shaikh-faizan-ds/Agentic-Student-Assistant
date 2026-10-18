import os
import sys
import json
from unittest.mock import patch, MagicMock
from fastapi.testclient import TestClient

from backend.main import app
from backend.database import SessionLocal
from backend.models import Student, StudyMaterial, QuizAttempt, QuestionResponse
from rag.ai_quiz_generator import generate_ai_mcqs, generate_remedial_mcqs

client = TestClient(app)

def log_test(title, passed, extra=""):
    tag = "[PASS]" if passed else "[FAIL]"
    print(f"{tag} {title} - {extra}")
    if not passed:
        raise AssertionError(f"Test failed: {title} - {extra}")
    return passed

def run_tests():
    print("\n==================================================")
    print("RUNNING PHASE 6 - PART 2: FAST COMPREHENSIVE TESTS")
    print("==================================================")

    # 1. TEST CONFIGURABLE COUNTS & BOUNDS (Mock LLM response for speed & reliability)
    print("\n--- 1. Question Counts (5, 10, 15, 20, 25, 30) & Max Bound ---")
    
    counts_to_test = [5, 10, 15, 20, 25, 30]
    # Create source text with > 1500 words to test question counts up to 30 with sufficient material depth
    sample_text = (
        "Deep learning is a subset of machine learning based on artificial neural networks with representation learning. "
        "Convolutional neural networks (CNNs) specialize in grid-structured inputs such as images. "
        "The convolutional layer applies kernel filters across spatial dimensions to compute feature maps. "
        "Activation functions such as ReLU, LeakyReLU, and GELU introduce non-linearity, enabling deep representation. "
        "Pooling layers, including max pooling and average pooling, perform spatial downsampling to achieve translation invariance. "
        "Batch normalization normalizes intermediate mini-batch activations to stabilize and accelerate training convergence. "
        "Dropout randomly deactivates neural connections during forward propagation to prevent overfitting and encourage redundant feature representations. "
        "Residual networks introduce skip connections to combat vanishing gradients in deep architectures. "
        "Recurrent neural networks and LSTM networks maintain internal cell states to process sequential text data. "
        "Attention mechanisms compute query, key, and value matrices to assign dynamic weights to tokens across contexts. "
        "Transformer encoders utilize multi-head self-attention and position-wise feed-forward networks for parallel sequence representation. "
        "Optimization algorithms including Adam, AdamW, and RMSProp utilize adaptive moment estimation of first and second gradients. "
        "Loss functions such as categorical cross-entropy and focal loss guide parameter updates via backpropagation. "
    ) * 15

    for count in counts_to_test:
        # Mock Gemini response returning requested count
        mock_qs = [
            {
                "question_number": i,
                "question": f"What is the operational function of layer {i} in deep architecture?",
                "options": [f"Function {i}", f"Alternative A{i}", f"Alternative B{i}", f"Alternative C{i}"],
                "correct_answer": f"Function {i}",
                "explanation": f"Layer {i} performs specific feature transformation.",
                "question_type": "Working-principle",
                "difficulty": "Medium"
            }
            for i in range(1, count + 1)
        ]
        with patch("rag.ai_quiz_generator.client.models.generate_content") as mock_gemini:
            mock_resp = MagicMock()
            mock_resp.text = json.dumps(mock_qs)
            mock_gemini.return_value = mock_resp

            quiz = generate_ai_mcqs(sample_text, number_of_questions=count, difficulty="Medium")
            log_test(f"1.{counts_to_test.index(count)+1} Count {count} returns {count} questions", len(quiz) == count, f"Count: {len(quiz)}")
            assert all("placeholder" not in q["question"].lower() for q in quiz)
            assert all(len(q["options"]) == 4 for q in quiz)
            assert all(q["correct_answer"] in q["options"] for q in quiz)

    # Test capping at 30 when user requests > 30
    mock_35 = [
        {
            "question_number": i,
            "question": f"Question {i} about neural architectures?",
            "options": ["A", "B", "C", "D"],
            "correct_answer": "A",
            "explanation": "Valid explanation.",
            "question_type": "Conceptual",
            "difficulty": "Hard"
        }
        for i in range(1, 36)
    ]
    with patch("rag.ai_quiz_generator.client.models.generate_content") as mock_gemini:
        mock_resp = MagicMock()
        mock_resp.text = json.dumps(mock_35)
        mock_gemini.return_value = mock_resp

        quiz_capped = generate_ai_mcqs(sample_text, number_of_questions=50, difficulty="Hard")
        log_test("1.7 Request for 50 questions is capped at max 30", len(quiz_capped) <= 30, f"Count: {len(quiz_capped)}")

    # 2. TEST DIFFICULTY OPTIONS (Easy, Medium, Hard, Mixed)
    print("\n--- 2. Difficulty Options (Easy, Medium, Hard, Mixed) ---")
    difficulties = ["Easy", "Medium", "Hard", "Mixed"]
    for diff in difficulties:
        mock_diff_qs = [
            {
                "question_number": i,
                "question": f"Concept question {i} targeting {diff} difficulty level?",
                "options": ["Opt 1", "Opt 2", "Opt 3", "Opt 4"],
                "correct_answer": "Opt 1",
                "explanation": f"Explanation for {diff} level.",
                "question_type": "Conceptual",
                "difficulty": diff
            }
            for i in range(1, 6)
        ]
        with patch("rag.ai_quiz_generator.client.models.generate_content") as mock_gemini:
            mock_resp = MagicMock()
            mock_resp.text = json.dumps(mock_diff_qs)
            mock_gemini.return_value = mock_resp

            q_res = generate_ai_mcqs(sample_text, number_of_questions=5, difficulty=diff)
            log_test(f"2.{difficulties.index(diff)+1} Difficulty '{diff}' generated successfully", len(q_res) == 5 and q_res[0]["difficulty"] == diff, f"Difficulty: {q_res[0].get('difficulty')}")

    # 3. TEST SHORT MATERIAL CAPACITY EXPLANATION
    print("\n--- 3. Short Material Capacity Explanation & Anti-Placeholder ---")
    short_text = "Perceptrons calculate weighted sums and apply activation functions."
    # With 8 words, total_words < 1200, so max_sensible_questions = max(3, 8//40) = 3
    short_quiz = generate_ai_mcqs(short_text, number_of_questions=20, difficulty="Easy")
    log_test("3.1 Short material generates fewer questions without fake filler", len(short_quiz) < 20, f"Generated: {len(short_quiz)}")
    log_test("3.2 Explanatory capacity note explains why to student", "capacity_note" in short_quiz[0], f"Note preview: {short_quiz[0].get('capacity_note')[:65]}...")

    # 4. TEST QUIZ SUBMISSION, EVALUATION, SCORING & MISTAKE TRACKING
    print("\n--- 4. Quiz Submission, Scoring & Mistake Tracking ---")
    db = SessionLocal()
    stu = db.query(Student).filter(Student.email == "agent_student_a@example.com").first()
    if not stu:
        stu = db.query(Student).first()

    from backend.auth import create_student_session
    token = create_student_session(db, stu.id)
    headers = {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}

    # Simulate submission of 10-question quiz (7 correct, 3 wrong) with difficulty "Hard"
    submitted_results = [
        {
            "topic": "Machine Learning",
            "subject": "Machine Learning",
            "question": f"Question {i}",
            "selected_answer": "Option A" if i <= 7 else "Option B",
            "correct_answer": "Option A",
            "correct": i <= 7
        }
        for i in range(1, 11)
    ]

    res = client.post(
        f"/analyze-performance?student_id={stu.id}&material=ML_Notes.pdf&difficulty=Hard",
        json=submitted_results,
        headers=headers
    )
    log_test("4.1 /analyze-performance returns 200 OK", res.status_code == 200)
    data = res.json()

    perf = data.get("performance", {})
    log_test("4.2 Total questions evaluated (10)", perf.get("total_questions") == 10, f"Total: {perf.get('total_questions')}")
    log_test("4.3 Correct answers recorded (7)", perf.get("correct_answers") == 7, f"Correct: {perf.get('correct_answers')}")
    log_test("4.4 Incorrect answers recorded (3)", perf.get("incorrect_answers") == 3, f"Incorrect: {perf.get('incorrect_answers')}")
    log_test("4.5 Score percentage computed accurately (70.0%)", perf.get("score_percentage") == 70.0, f"Score: {perf.get('score_percentage')}%")

    q_responses = data.get("question_responses", [])
    log_test("4.6 Question-level responses stored for review (10 items)", len(q_responses) == 10)
    mistakes = [qr for qr in q_responses if not qr.get("is_correct")]
    log_test("4.7 Exactly 3 mistakes tracked with question details", len(mistakes) == 3, f"Mistakes: {len(mistakes)}")

    # 5. TEST PERFORMANCE HISTORY & DIFFICULTY BADGE PERSISTENCE
    print("\n--- 5. Performance History & Difficulty Persistence ---")
    hist_res = client.get(f"/performance-history?student_id={stu.id}", headers=headers)
    log_test("5.1 GET /performance-history returns 200 OK", hist_res.status_code == 200)
    attempts = hist_res.json().get("attempts", [])
    log_test("5.2 History includes attempts list", len(attempts) > 0)
    latest_attempt = attempts[0]
    log_test("5.3 Latest attempt preserves difficulty 'Hard'", latest_attempt.get("difficulty") == "Hard", f"Difficulty: {latest_attempt.get('difficulty')}")
    log_test("5.4 Latest attempt preserves total_questions = 10", latest_attempt.get("total_questions") == 10, f"Total questions: {latest_attempt.get('total_questions')}")

    # 6. TEST REMEDIAL QUIZ WITH CONFIGURABLE PARAMETERS
    print("\n--- 6. Remedial Quiz Configurable Parameters ---")
    weak_summary = [{"topic": "Machine Learning", "score_percentage": 50.0, "mistake_count": 3}]
    past_mistakes = [
        {"question_text": "Q1", "selected_answer": "Opt B", "correct_answer": "Opt A", "topic": "Machine Learning"}
    ]
    remedial_quiz = generate_remedial_mcqs(weak_summary, past_mistakes, number_of_questions=10, difficulty="Easy")
    log_test("6.1 Remedial quiz supports configurable question count (10)", len(remedial_quiz) == 10, f"Count: {len(remedial_quiz)}")
    log_test("6.2 Remedial quiz questions all contain educational explanations", all(bool(q.get("explanation")) for q in remedial_quiz))

    # Clean up test attempt
    attempt_id = data.get("attempt_id")
    if attempt_id:
        db.query(QuestionResponse).filter(QuestionResponse.quiz_attempt_id == attempt_id).delete()
        db.query(QuizAttempt).filter(QuizAttempt.id == attempt_id).delete()
        db.commit()

    db.close()

    print("\n==================================================")
    print("ALL PHASE 6 - PART 2 TESTS PASSED SUCCESSFULLY! [OK]")
    print("==================================================\n")

if __name__ == "__main__":
    run_tests()
