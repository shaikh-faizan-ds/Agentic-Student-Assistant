import os
import sys
import json
from unittest.mock import patch, MagicMock
from fastapi.testclient import TestClient

from backend.main import app
from backend.database import SessionLocal
from backend.models import Student, StudyMaterial, QuizAttempt, QuestionResponse, Exam, StudyPlan
from rag.llm import classify_question_format, generate_answer
from rag.ai_quiz_generator import generate_ai_mcqs, generate_remedial_mcqs
from backend.agent_orchestrator import (
    classify_intent_heuristics,
    select_tools_with_llm,
    coordinate_and_execute_tools,
    process_agent_request,
    TOOL_STUDY_MATERIAL,
    TOOL_PERFORMANCE,
    TOOL_WEAK_TOPIC,
    TOOL_REMEDIAL_QUIZ,
    TOOL_RECOMMENDATIONS,
    TOOL_STUDY_PLANNER,
    TOOL_EXAM_TIMETABLE
)

client = TestClient(app)

def log_test(title, passed, extra=""):
    tag = "[PASS]" if passed else "[FAIL]"
    print(f"{tag} {title} - {extra}")
    if not passed:
        raise AssertionError(f"Test failed: {title} - {extra}")
    return passed

def run_tests():
    print("\n==================================================")
    print("RUNNING PHASE 6: AI QUALITY ENHANCEMENT TEST SUITE")
    print("==================================================")

    # ----------------------------------------------------
    # SECTION 1: QUESTION CLASSIFICATION & ADAPTIVE INTENT
    # ----------------------------------------------------
    print("\n--- 1. Adaptive Answer Structure & Length Classification ---")
    
    fmt_def = classify_question_format("Define Convolutional Neural Network")
    log_test("1.1 'Define CNN' maps to definition format", fmt_def["style"] == "definition", f"Style: {fmt_def['style']}")

    fmt_what = classify_question_format("What is Cloud Computing?")
    log_test("1.2 'What is' maps to normal explanation format", fmt_what["style"] == "normal", f"Style: {fmt_what['style']}")

    fmt_explain = classify_question_format("Explain Convolutional Neural Networks")
    log_test("1.3 'Explain CNN' maps to detailed explanation format", fmt_explain["style"] == "detailed", f"Style: {fmt_explain['style']}")

    fmt_detail = classify_question_format("Explain GAN in detail")
    log_test("1.4 'Explain in detail' maps to comprehensive format", fmt_detail["style"] == "comprehensive", f"Style: {fmt_detail['style']}")

    fmt_marks = classify_question_format("Explain Backpropagation algorithm for 7 marks")
    log_test("1.5 'for 7 marks' maps to exam_marks format with marks=7", fmt_marks["style"] == "exam_marks" and fmt_marks["marks"] == 7, f"Style: {fmt_marks['style']}, marks={fmt_marks.get('marks')}")

    fmt_step = classify_question_format("Explain gradient descent step by step")
    log_test("1.6 'step by step' maps to step_by_step format", fmt_step["style"] == "step_by_step", f"Style: {fmt_step['style']}")

    fmt_pros = classify_question_format("Give advantages and disadvantages of microservices")
    log_test("1.7 'advantages and disadvantages' maps to advantages_disadvantages format", fmt_pros["style"] == "advantages_disadvantages", f"Style: {fmt_pros['style']}")

    # ----------------------------------------------------
    # SECTION 2: ADAPTIVE ANSWER GENERATION WITH DISCLAIMERS
    # ----------------------------------------------------
    print("\n--- 2. Grounded Answer Generation & Disclaimers ---")

    # When context is present
    ctx = [
        "Convolutional Neural Networks (CNN) consist of convolutional layers, pooling layers, and fully connected layers.",
        "They are primarily used for image recognition and feature extraction."
    ]
    ans_grounded = generate_answer("Explain CNN in detail", ctx)
    log_test("2.1 Answer generated from context is comprehensive and non-empty", len(ans_grounded) > 150, f"Length: {len(ans_grounded)} chars")

    # When context is empty -> general knowledge with clear disclaimer
    ans_gk = generate_answer("Explain Quantum Computing in detail", [])
    has_disclaimer = any(phrase in ans_gk.lower() for phrase in ["general academic knowledge", "general knowledge", "study material", "not cover this topic"])
    log_test("2.2 Empty context generates answer with explicit General Knowledge disclaimer", has_disclaimer, f"Disclaimer check: {has_disclaimer}")

    # ----------------------------------------------------
    # SECTION 3: CONFIGURABLE QUIZ GENERATOR (COUNT & DIFFICULTY)
    # ----------------------------------------------------
    print("\n--- 3. Advanced Quiz Generator: Count & Difficulty ---")

    # Comprehensive study text with ample depth for 10 questions
    comprehensive_text = """
    Convolutional Neural Networks (CNN) are specialized deep feed-forward neural networks tailored for grid-structured topological data such as images and video streams.
    The primary architectural components include convolutional layers, non-linear activation layers, pooling layers, and fully connected dense layers.
    1. Convolutional Layer: Applies discrete convolution operations using learnable kernels or filters across input feature maps. The receptive field defines the spatial extent of input connectivity. Key hyperparameters are kernel size, stride, and padding. Valid padding performs convolution without boundary padding, reducing spatial dimensions, while same padding pads zeros to preserve spatial dimensions.
    2. Activation Functions: Rectified Linear Unit (ReLU) introduces non-linearity, computing f(x) = max(0, x), resolving vanishing gradient issues common in sigmoid and tanh. Variants include Leaky ReLU and Parametric ReLU.
    3. Pooling Layers: Downsample feature representations to reduce parameter count and computational complexity while conferring spatial translation invariance. Common forms are MaxPooling, which selects the maximum activation within a pooling window, and AveragePooling, which computes the arithmetic mean.
    4. Normalization: Batch Normalization standardizes intermediate activations across mini-batches, accelerating convergence and smoothing optimization landscapes. Layer normalization normalizes across features instead of batch dimensions.
    5. Regularization Techniques: Dropout randomly zeroes a subset of neuron activations during forward passes with probability p, preventing co-adaptation of features. Weight decay (L2 regularization) penalizes large weight magnitudes. Data augmentation artificially expands training sets via random crops, rotations, horizontal flips, and photometric distortions.
    6. Optimization and Loss Functions: Categorical cross-entropy loss quantifies classification divergence. Gradient optimization utilizes stochastic gradient descent with momentum, RMSprop, or Adam (Adaptive Moment Estimation), which computes individual adaptive learning rates using first and second moment estimations.
    7. Notable Architectures: LeNet-5 established modern digit recognition. AlexNet introduced ReLU and GPU parallelization. VGGNet emphasized deep stacks of 3x3 convolutions. GoogLeNet introduced Inception modules for multiscale processing. ResNet introduced residual skip connections solving degradation in ultra-deep networks up to 152 layers.
    8. Transfer Learning and Fine-Tuning: Utilizing pre-trained backbones on ImageNet to extract visual representations for downstream niche domains, freezing initial feature layers and training task-specific classification heads.
    """
    
    quiz_10 = generate_ai_mcqs(comprehensive_text, number_of_questions=10, difficulty="Hard")
    log_test("3.1 Configurable question count returns requested 10 questions", len(quiz_10) == 10, f"Returned: {len(quiz_10)} questions")

    # Verify each question has all required fields including explanation
    valid_keys = all(
        all(k in q for k in ["question", "options", "correct_answer", "explanation", "difficulty"])
        for q in quiz_10
    )
    log_test("3.2 Every question contains question, options, correct_answer, explanation, and difficulty", valid_keys)

    # Verify 4 options per question and correct answer is among options
    valid_options = all(len(q["options"]) == 4 and q["correct_answer"] in q["options"] for q in quiz_10)
    log_test("3.3 Every question has 4 unique options with correct_answer contained within", valid_options)

    # Verify difficulty tagging
    diff_tags = set(q.get("difficulty") for q in quiz_10)
    log_test("3.4 Difficulty level tag matches or is preserved", "Hard" in diff_tags or "Mixed" in diff_tags, f"Tags: {diff_tags}")

    # Verify stem deduplication
    stems = [q["question"].strip().lower() for q in quiz_10]
    log_test("3.5 No duplicate question stems in generated quiz", len(stems) == len(set(stems)), f"Unique: {len(set(stems))}/{len(stems)}")

    # Test count boundary: 5, 20, 30
    quiz_5 = generate_ai_mcqs(comprehensive_text, number_of_questions=5, difficulty="Easy")
    log_test("3.6 Default/lower bound 5 questions generates correctly", len(quiz_5) == 5, f"Count: {len(quiz_5)}")

    quiz_cap = generate_ai_mcqs(comprehensive_text, number_of_questions=50, difficulty="Medium")
    log_test("3.7 Upper bound enforcement caps questions at max 30", len(quiz_cap) <= 30, f"Capped at: {len(quiz_cap)}")

    # Verify short text capacity estimation (Requirement 2.6: avoid fake filler)
    short_text = "A simple perceptron computes a weighted sum and applies an activation threshold."
    quiz_short = generate_ai_mcqs(short_text, number_of_questions=15, difficulty="Medium")
    log_test("3.8 Short text generates supported questions with capacity note without fake filler", len(quiz_short) < 15 and "capacity_note" in quiz_short[0], f"Questions: {len(quiz_short)}, Note: {quiz_short[0].get('capacity_note')[:40]}...")

    # ----------------------------------------------------
    # SECTION 4: REMEDIAL QUIZ WITH CONFIGURABLE PARAMETERS
    # ----------------------------------------------------
    print("\n--- 4. Remedial Quiz Generator Enhancement ---")

    weak_summary = [{"topic": "CNN", "score_percentage": 40, "mistake_count": 2}]
    past_mistakes = [
        {"question_text": "What is the function of MaxPooling in CNN?", "selected_answer": "Increases image resolution", "correct_answer": "Reduces spatial dimensions", "topic": "CNN"},
        {"question_text": "What does a stride of 2 do?", "selected_answer": "Doubles the output size", "correct_answer": "Halves the output spatial dimensions", "topic": "CNN"}
    ]
    remedial_quiz = generate_remedial_mcqs(weak_summary, past_mistakes, number_of_questions=8, difficulty="Medium")
    log_test("4.1 Remedial quiz supports configurable question count (8 requested)", len(remedial_quiz) == 8, f"Count: {len(remedial_quiz)}")
    log_test("4.2 Remedial quiz questions all contain explanations", all(bool(q.get("explanation")) for q in remedial_quiz))

    # ----------------------------------------------------
    # SECTION 5: DATABASE MIGRATION & ENDPOINTS VERIFICATION
    # ----------------------------------------------------
    print("\n--- 5. Database Schema & API Endpoints Verification ---")

    db = SessionLocal()
    # Check QuizAttempt model has difficulty column
    stu = db.query(Student).filter(Student.email == "agent_student_a@example.com").first()
    if not stu:
        stu = db.query(Student).first()
    
    # Save a quiz attempt with difficulty
    attempt = QuizAttempt(
        student_id=stu.id,
        subject="Machine Learning",
        topic="CNN",
        score=8,
        total_questions=10,
        percentage=80.0,
        difficulty="Hard"
    )
    db.add(attempt)
    db.commit()
    db.refresh(attempt)

    log_test("5.1 QuizAttempt records difficulty in database", attempt.difficulty == "Hard", f"Stored difficulty: {attempt.difficulty}")

    # Create session token to call endpoints
    from backend.auth import create_access_token
    token = create_access_token({"sub": str(stu.id), "email": stu.email})
    headers = {"Authorization": f"Bearer {token}"}

    # Verify /performance-history returns difficulty field
    res_perf = client.get("/performance-history", headers=headers)
    log_test("5.2 GET /performance-history returns 200 OK", res_perf.status_code == 200)
    perf_data = res_perf.json()
    last_item = next((item for item in perf_data if item.get("id") == attempt.id), None)
    log_test("5.3 GET /performance-history includes 'difficulty' key", last_item is not None and "difficulty" in last_item, f"Returned item difficulty: {last_item.get('difficulty') if last_item else 'None'}")

    # ----------------------------------------------------
    # SECTION 6: CITATION INTEGRITY & NO [object Object]
    # ----------------------------------------------------
    print("\n--- 6. Citation Formatting & Source Integrity ---")

    from rag.rag_pipeline import generate_response_with_rag
    # Calling rag with subject and query
    rag_res = generate_response_with_rag(
        query="Explain CNN pooling",
        student_id=stu.id,
        subject="Machine Learning",
        active_subject="Machine Learning",
        requested_doc="test.pdf"
    )
    log_test("6.1 RAG response includes 'source_citations' list", "source_citations" in rag_res)
    log_test("6.2 Source citations are cleanly formatted strings", all(isinstance(s, str) and "[object" not in s for s in rag_res.get("source_citations", [])))

    # ----------------------------------------------------
    # SECTION 7: DAILY STUDY RECOMMENDATION LOGIC
    # ----------------------------------------------------
    print("\n--- 7. Enhanced Daily Study Recommendation Logic ---")

    # Ask the daily study guidance query
    query = "What should I study today based on my performance?"
    tools_selected = select_tools_with_llm(query, "Machine Learning", stu.id)
    
    # Must select performance, recommendations, planner, or weak topics
    log_test("7.1 Daily study query selects planner / recommendation tools", any(t in tools_selected for t in [TOOL_RECOMMENDATIONS, TOOL_STUDY_PLANNER, TOOL_PERFORMANCE, TOOL_WEAK_TOPIC]), f"Selected: {tools_selected}")
    
    # Must NOT select remedial quiz unless student asks for quiz
    log_test("7.2 Daily study guidance does NOT inject unwanted quiz tool", TOOL_REMEDIAL_QUIZ not in tools_selected, f"Tools: {tools_selected}")

    # Clean up test attempt
    db.delete(attempt)
    db.commit()
    db.close()

    print("\n==================================================")
    print("ALL PHASE 6 AI QUALITY ENHANCEMENT TESTS PASSED! [OK]")
    print("==================================================\n")

if __name__ == "__main__":
    run_tests()
