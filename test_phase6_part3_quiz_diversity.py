import os
import sys
import json
from unittest.mock import patch, MagicMock

from rag.ai_quiz_generator import (
    QUESTION_TYPES,
    extract_topics_and_subtopics,
    normalize_stem,
    is_near_duplicate,
    generate_ai_mcqs,
    generate_remedial_mcqs
)

def log_test(title, passed, extra=""):
    tag = "[PASS]" if passed else "[FAIL]"
    print(f"{tag} {title} - {extra}")
    if not passed:
        raise AssertionError(f"Test failed: {title} - {extra}")
    return passed

def run_tests():
    print("\n==================================================")
    print("RUNNING PHASE 6 - PART 3: QUIZ QUALITY & DIVERSITY")
    print("==================================================")

    rich_study_text = """
    Unit 2: Convolutional Neural Networks (CNNs)
    
    1. Introduction to CNN Architecture
    Convolutional Neural Networks are deep neural network architectures specifically designed to process structured grid data such as images.
    Unlike traditional multi-layer perceptrons, CNNs exploit spatial locality through local receptive fields and parameter sharing.
    
    2. Convolutional Layer and Kernel Operations
    The primary operation in a convolutional layer involves sliding a learnable kernel (filter) across an input feature map.
    At each spatial location, an element-wise dot product is computed between the kernel weights and the input slice.
    Hyperparameters of this layer include the kernel size (e.g., 3x3 or 5x5), stride, and zero-padding.
    
    3. Activation Functions: ReLU and Variants
    Non-linearity is introduced immediately following convolution. The Rectified Linear Unit (ReLU) computes f(x) = max(0, x).
    Variants such as Leaky ReLU and Parametric ReLU address the dying ReLU phenomenon by maintaining a non-zero gradient for negative inputs.
    
    4. Pooling Layers and Spatial Downsampling
    Pooling layers reduce the spatial resolution of intermediate feature maps, lowering computational cost and achieving translation invariance.
    Max pooling extracts the maximum value within a pooling window, while Average pooling calculates the arithmetic mean.
    Global Average Pooling flattens each entire feature map into a single scalar value.
    
    5. Normalization and Regularization
    Batch Normalization normalizes activations across mini-batches, accelerating training and smoothing the loss landscape.
    Dropout randomly deactivates a fraction of neurons during forward propagation to prevent co-adaptation and overfitting.
    
    6. Modern Deep Architectures: LeNet, AlexNet, and ResNet
    LeNet-5 pioneered digit recognition with convolutional and sub-sampling layers.
    AlexNet introduced GPUs, ReLU activations, and Dropout to win the 2012 ImageNet challenge.
    Residual Networks (ResNet) introduced identity skip connections to solve the vanishing gradient problem in networks with over 100 layers.
    """ * 8

    # ----------------------------------------------------
    # 1. TOPIC & SUBTOPIC EXTRACTION
    # ----------------------------------------------------
    print("\n--- 1. Topic & Subtopic Extraction ---")
    topics = extract_topics_and_subtopics(rich_study_text, max_topics=8)
    log_test("1.1 Extracted at least 4 distinct topics from material", len(topics) >= 4, f"Topics found: {len(topics)}")
    log_test("1.2 Extracted topics are meaningful technical headers", any("convolution" in t.lower() for t in topics), f"Sample: {topics[:3]}")
    log_test("1.3 Subtopics cover distinct architecture layers", any("pooling" in t.lower() or "activation" in t.lower() for t in topics), f"Found: {topics}")

    # ----------------------------------------------------
    # 2. DUPLICATE & NEAR-DUPLICATE PREVENTION
    # ----------------------------------------------------
    print("\n--- 2. Duplicate & Near-Duplicate Detection ---")
    q_base = "What is the primary operational role of the convolutional layer in CNNs?"
    ans_base = "Extract local spatial feature maps"

    # Exact duplicate
    log_test("2.1 Exact duplicate question detected", is_near_duplicate(q_base, ans_base, [{"question": q_base, "correct_answer": ans_base}]))

    # Near-duplicate phrasing variation
    q_near = "What is the primary role of a convolutional layer in a CNN architecture?"
    log_test("2.2 Phrased near-duplicate question detected", is_near_duplicate(q_near, ans_base, [{"question": q_base, "correct_answer": ans_base}]))

    # Near-duplicate with normalized tokens
    q_stride1 = "Define stride in convolutional neural networks."
    ans_stride1 = "Filter step size"
    q_stride2 = "What is stride in CNN?"
    ans_stride2 = "Filter step size"
    log_test("2.3 Same-concept different question format detected", is_near_duplicate(q_stride2, ans_stride2, [{"question": q_stride1, "correct_answer": ans_stride1}]))

    # Completely different question should NOT be flagged as duplicate
    q_diff = "How does dropout regularization prevent overfitting during neural network training?"
    ans_diff = "Random neuron deactivation"
    log_test("2.4 Distinct question correctly identified as non-duplicate", not is_near_duplicate(q_diff, ans_diff, [{"question": q_base, "correct_answer": ans_base}]))

    # Past quiz history duplicate prevention
    past_history = [
        "What is the mathematical formulation of the ReLU activation function?",
        "How does max pooling differ from average pooling?"
    ]
    log_test("2.5 Near-duplicate of student's past quiz question detected", is_near_duplicate("What is the formula for the ReLU activation function?", "max(0, x)", past_history))

    # ----------------------------------------------------
    # 3. QUESTION VARIETY & 8 TAXONOMY TYPES
    # ----------------------------------------------------
    print("\n--- 3. Question Variety Across 8 Taxonomy Types ---")
    expected_8_types = [
        "Conceptual",
        "Definition-based",
        "Application-based",
        "Scenario-based",
        "Comparison-based",
        "Working-principle",
        "Problem-solving",
        "Analytical"
    ]
    log_test("3.1 All 8 question types present in taxonomy", all(t in QUESTION_TYPES for t in expected_8_types))

    # Test quiz generation with simulated Gemini response containing diverse question types & topics
    mock_diverse_questions = [
        {
            "question_number": 1,
            "question": "What is the foundational theoretical concept behind parameter sharing in convolutional layers?",
            "options": ["Spatial invariance across locations", "Infinite depth capacity", "Linear activation mapping", "Full cross-layer connectivity"],
            "correct_answer": "Spatial invariance across locations",
            "explanation": "Parameter sharing forces the same kernel weights to be applied across the spatial grid.",
            "question_type": "Conceptual",
            "topic": "Convolutional Layer and Kernel Operations",
            "difficulty": "Medium"
        },
        {
            "question_number": 2,
            "question": "Define the mathematical definition of Stride in convolutional operations.",
            "options": ["The pixel step distance the kernel shifts", "The zero-padding margin around borders", "The number of color channels", "The depth of fully connected nodes"],
            "correct_answer": "The pixel step distance the kernel shifts",
            "explanation": "Stride is formally defined as the number of pixels by which the kernel moves over the input matrix.",
            "question_type": "Definition-based",
            "topic": "Convolutional Layer and Kernel Operations",
            "difficulty": "Easy"
        },
        {
            "question_number": 3,
            "question": "Which real-world engineering application benefits most from convolutional feature extraction?",
            "options": ["Autonomous vehicle obstacle detection", "Unsorted database querying", "Linear regression forecasting", "Single-variable calculus solvers"],
            "correct_answer": "Autonomous vehicle obstacle detection",
            "explanation": "Obstacle detection in vehicles requires spatial feature maps extracted from real-time camera imagery.",
            "question_type": "Application-based",
            "topic": "Modern Deep Architectures",
            "difficulty": "Medium"
        },
        {
            "question_number": 4,
            "question": "Scenario: An input image of size 32x32 is processed by a 5x5 kernel with stride 1 and valid padding (P=0). What is the output spatial resolution?",
            "options": ["28x28", "32x32", "27x27", "30x30"],
            "correct_answer": "28x28",
            "explanation": "Output dimension = (32 - 5 + 2*0)/1 + 1 = 28.",
            "question_type": "Scenario-based",
            "topic": "Convolutional Layer and Kernel Operations",
            "difficulty": "Hard"
        },
        {
            "question_number": 5,
            "question": "Compare Max Pooling and Average Pooling: What is the primary difference in how features are summarized?",
            "options": ["Max pooling selects the strongest activation while Average pooling retains background context", "Max pooling doubles parameters while Average pooling eliminates parameters", "Average pooling can only be used on 1D vectors", "Max pooling introduces non-linear weights"],
            "correct_answer": "Max pooling selects the strongest activation while Average pooling retains background context",
            "explanation": "Max pooling retains dominant features (edges), whereas average pooling computes an aggregate average.",
            "question_type": "Comparison-based",
            "topic": "Pooling Layers and Spatial Downsampling",
            "difficulty": "Medium"
        },
        {
            "question_number": 6,
            "question": "Explain the working principle of Batch Normalization during the forward pass.",
            "options": ["Subtracts mini-batch mean and divides by standard deviation with learnable scale and shift", "Randomly drops 50 percent of forward connections", "Sets all negative activation values to zero", "Performs spatial max-pooling across channels"],
            "correct_answer": "Subtracts mini-batch mean and divides by standard deviation with learnable scale and shift",
            "explanation": "Batch Norm computes mini-batch statistics to normalize layer inputs and scales with gamma and beta.",
            "question_type": "Working-principle",
            "topic": "Normalization and Regularization",
            "difficulty": "Hard"
        },
        {
            "question_number": 7,
            "question": "Problem Solving: A deep neural network experiences vanishing gradients at layer 15. Which architectural modification directly resolves this?",
            "options": ["Introduce residual skip connections", "Increase kernel spatial width to 11x11", "Remove all pooling layers", "Switch from ReLU to Sigmoid activation"],
            "correct_answer": "Introduce residual skip connections",
            "explanation": "Skip connections allow gradients to flow directly through identity shortcuts without attenuation.",
            "question_type": "Problem-solving",
            "topic": "Modern Deep Architectures",
            "difficulty": "Hard"
        },
        {
            "question_number": 8,
            "question": "Analytically evaluate the trade-off of applying large padding (P >= 3) in deep convolutional networks.",
            "options": ["Preserves border spatial dimensions at the cost of increased computation and edge noise", "Guarantees zero memory consumption", "Eliminates all needs for activation functions", "Prevents multi-channel feature aggregation"],
            "correct_answer": "Preserves border spatial dimensions at the cost of increased computation and edge noise",
            "explanation": "Padding preserves border pixels across layers but adds extra zero operations and memory overhead.",
            "question_type": "Analytical",
            "topic": "Convolutional Layer and Kernel Operations",
            "difficulty": "Hard"
        }
    ]

    with patch("rag.ai_quiz_generator.client.models.generate_content") as mock_gemini:
        mock_resp = MagicMock()
        mock_resp.text = json.dumps(mock_diverse_questions)
        mock_gemini.return_value = mock_resp

        quiz_8 = generate_ai_mcqs(rich_study_text, number_of_questions=8, difficulty="Mixed")
        log_test("3.2 Generated quiz contains exactly 8 questions", len(quiz_8) == 8, f"Count: {len(quiz_8)}")

        types_found = {q["question_type"] for q in quiz_8}
        log_test("3.3 Question types diverse across taxonomy (>= 6 types found)", len(types_found) >= 6, f"Types: {types_found}")

        # ----------------------------------------------------
        # 4. TOPIC COVERAGE & DISTRIBUTION
        # ----------------------------------------------------
        print("\n--- 4. Topic Coverage & Distribution ---")
        topics_in_quiz = [q["topic"] for q in quiz_8]
        unique_topics_in_quiz = set(topics_in_quiz)
        log_test("4.1 Questions span multiple topics (not concentrated on 1 topic)", len(unique_topics_in_quiz) >= 3, f"Topics: {unique_topics_in_quiz}")
        # Ensure no single topic has more than 60% of questions
        max_topic_share = max(topics_in_quiz.count(t) for t in unique_topics_in_quiz) / len(quiz_8)
        log_test("4.2 No single topic dominates quiz (< 65% share)", max_topic_share < 0.65, f"Max share: {max_topic_share * 100:.1f}%")

        # ----------------------------------------------------
        # 5. QUESTION VALIDATION & INTEGRITY
        # ----------------------------------------------------
        print("\n--- 5. Question Validation & Integrity ---")
        for q in quiz_8:
            assert len(q["options"]) == 4, "Must have exactly 4 options"
            assert len(set(q["options"])) == 4, "All 4 options must be distinct"
            assert q["correct_answer"] in q["options"], "Correct answer must be in options"
            assert bool(q["explanation"]) and len(q["explanation"]) > 15, "Must have educational explanation"
            assert bool(q["topic"]), "Must have a topic assigned"
            assert q["difficulty"] in ["Easy", "Medium", "Hard", "Mixed"], "Appropriate difficulty"
            assert "placeholder" not in q["question"].lower(), "No placeholder text"
            assert "option a" not in [o.lower() for o in q["options"]], "No lazy option placeholders"
        log_test("5.1 All 8 questions strictly pass 4-option validation, correctness & explanations", True)

    # ----------------------------------------------------
    # 6. IN-QUIZ & PAST-ATTEMPT DEDUPLICATION ENFORCEMENT
    # ----------------------------------------------------
    print("\n--- 6. In-Quiz Duplicate Pruning Live Verification ---")
    # Feed duplicated questions into generator to verify post-filtering rejects duplicates
    duplicated_mock = [
        mock_diverse_questions[0],
        mock_diverse_questions[0],  # Exact duplicate
        {
            "question_number": 3,
            "question": "What is the theoretical concept behind parameter sharing in convolutional layers?",  # Phrased duplicate
            "options": mock_diverse_questions[0]["options"],
            "correct_answer": mock_diverse_questions[0]["correct_answer"],
            "explanation": "Rephrased duplicate explanation",
            "question_type": "Conceptual",
            "topic": "Convolutional Layer and Kernel Operations",
            "difficulty": "Medium"
        },
        mock_diverse_questions[1],
        mock_diverse_questions[2],
        mock_diverse_questions[3],
        mock_diverse_questions[4]
    ]

    with patch("rag.ai_quiz_generator.client.models.generate_content") as mock_gemini:
        mock_resp = MagicMock()
        mock_resp.text = json.dumps(duplicated_mock)
        mock_gemini.return_value = mock_resp

        filtered_quiz = generate_ai_mcqs(rich_study_text, number_of_questions=5, difficulty="Medium")
        log_test("6.1 Successfully prunes in-quiz duplicates and satisfies target count (5)", len(filtered_quiz) == 5, f"Count: {len(filtered_quiz)}")
        # Check no duplicate questions exist in output
        stems = [normalize_stem(q["question"]) for q in filtered_quiz]
        log_test("6.2 Output quiz contains zero duplicate question stems", len(stems) == len(set(stems)))

    # ----------------------------------------------------
    # 7. REMEDIAL QUIZ VARIETY & ZERO REPETITION
    # ----------------------------------------------------
    print("\n--- 7. Remedial Quiz Variety & Preservation ---")
    weak_summary = [
        {"topic": "Convolutional Layer", "score_percentage": 40.0, "mistake_count": 4},
        {"topic": "Pooling Layer", "score_percentage": 50.0, "mistake_count": 2}
    ]
    past_mistakes = [
        {"question_text": "What does pooling do?", "selected_answer": "Increases size", "correct_answer": "Downsamples features", "topic": "Pooling Layer"}
    ]

    remedial_qs = generate_remedial_mcqs(weak_summary, past_mistakes, number_of_questions=5, difficulty="Easy")
    log_test("7.1 Remedial quiz generated with requested 5 questions", len(remedial_qs) == 5, f"Count: {len(remedial_qs)}")
    log_test("7.2 Remedial questions include question_type", all(bool(q.get("question_type")) for q in remedial_qs))
    log_test("7.3 Remedial questions include educational explanations", all(bool(q.get("explanation")) for q in remedial_qs))
    log_test("7.4 Remedial questions span weak topics", any(q.get("topic") in ["Convolutional Layer", "Pooling Layer", "Foundational Concept"] for q in remedial_qs))

    print("\n==================================================")
    print("ALL PHASE 6 - PART 3 TESTS PASSED SUCCESSFULLY! [OK]")
    print("==================================================")

if __name__ == "__main__":
    run_tests()
