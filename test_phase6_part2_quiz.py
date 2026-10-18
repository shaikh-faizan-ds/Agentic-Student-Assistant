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

# Rich study material with enough depth (>1300 words) for 30 questions
RICH_STUDY_MATERIAL = """
Comprehensive Deep Learning and Neural Architectures Reference Manual:

Section 1: Foundations and Optimization Principles
Artificial neural networks consist of interconnected layers of artificial neurons inspired by biological networks. In feedforward networks, signals propagate unidirectionally from input to output. The loss function quantifies discrepancy between predictions and ground-truth labels. Common loss functions include Mean Squared Error for regression, Binary Cross-Entropy for binary classification, and Categorical Cross-Entropy for multi-class classification. Backpropagation computes partial derivatives of the loss with respect to all network weights using the calculus chain rule. Gradient descent iteratively updates weights in the negative gradient direction. Variations include Stochastic Gradient Descent (SGD) with mini-batches, Momentum to accelerate gradients past local valleys, Nesterov Accelerated Gradient, RMSprop to scale learning rates inversely by root mean square of recent gradients, and Adam (Adaptive Moment Estimation), which integrates momentum and root-mean-square scaling with bias-correction factors.

Section 2: Convolutional Neural Network Fundamentals
Convolutional Neural Networks (CNN) process structured grid data such as images, videos, and spectrograms. A 2D convolution applies learnable filter kernels across spatial dimensions of input feature maps. Hyperparameters include filter size (such as 3x3, 5x5, or 7x7), stride (step size across feature maps), and padding mode. 'Valid' padding computes convolutions without boundary zero-padding, causing spatial reduction according to the formula: Output = ((Input - Kernel + 2*Padding)/Stride) + 1. 'Same' padding adds sufficient zero-padding to keep spatial height and width identical when stride is 1. Dilation introduces spaces into kernels, expanding receptive field without increasing parameter count. 1x1 convolutions act as cross-channel parametric pooling, enabling dimensionality reduction across channel dimensions without altering spatial resolution.

Section 3: Activation Functions and Non-Linearities
Non-linear activation functions enable multi-layer networks to approximate arbitrary continuous functions. Without non-linearities, any deep stack of linear layers collapses into an equivalent single linear transformation. The Rectified Linear Unit (ReLU), f(x) = max(0, x), avoids vanishing gradients in the positive regime and offers computational efficiency. However, neurons with negative activations can suffer from the 'dying ReLU' phenomenon where gradients permanently vanish. Variants include Leaky ReLU, which allows a small positive slope alpha for negative values, Parametric ReLU (PReLU), which treats alpha as a learnable parameter, and Exponential Linear Units (ELU), which smoothly saturates towards negative alpha to produce zero-mean activations. Gaussian Error Linear Unit (GELU) weights inputs by their normal cumulative distribution and serves as the standard activation in transformer architectures.

Section 4: Spatial Pooling and Downsampling
Pooling downsamples intermediate representations to reduce parameter count, prevent overfitting, and confer spatial translation invariance. MaxPooling extracts the maximum activation in a local window, capturing salient dominant features. AveragePooling computes the arithmetic mean, preserving background context. Global Average Pooling replaces fully connected dense classification heads by averaging each entire feature map into a single scalar, drastically reducing parameter count and mitigating overfitting. Strided convolutions provide a learnable alternative to fixed pooling operations, allowing networks to learn optimal downsampling filters.

Section 5: Normalization Strategies
Deep networks experience internal covariate shift where distribution of layer inputs shifts during training. Batch Normalization standardizes activations across mini-batches to zero mean and unit variance, followed by learnable scale (gamma) and shift (beta) transformations. This stabilizes training, permits higher learning rates, and provides mild regularization. Layer Normalization calculates statistics across feature channels for each individual sample, making it independent of batch size and ideal for sequential models and transformers. Instance Normalization calculates statistics per channel and per sample, used extensively in style transfer. Group Normalization divides channels into groups, computing statistics within each group to operate effectively on micro-batches.

Section 6: Regularization and Overfitting Mitigation
Deep neural networks with millions of parameters risk memorizing training noise. Dropout randomly deactivates a fraction p of neurons during forward training passes, forcing remaining units to learn redundant, robust features without co-adaptation. At inference, dropout is disabled and weights are scaled by (1 - p). L2 regularization, also called weight decay, adds an objective penalty proportional to squared weight magnitudes, encouraging smaller, smoother weights. Data augmentation synthetically multiplies training datasets via spatial reflections, rotations, perspective transforms, color jittering, random erasing, and CutMix. Early stopping monitors validation loss and halts training when generalization error stops improving, preventing over-training.

Section 7: Benchmark CNN Architectures
LeNet-5 (1998) established foundational CNN design for digit recognition with alternating convolution and subsampling layers. AlexNet (2012) demonstrated deep learning breakthroughs on ImageNet by adopting ReLU, Dropout, and dual-GPU parallelization. VGGNet (2014) introduced uniform design principles using deep stacks of small 3x3 filters instead of large receptive fields. GoogLeNet/Inception (2014) introduced multi-scale parallel processing branches using 1x1, 3x3, and 5x5 convolutions alongside pooling. ResNet (2015) introduced identity skip connections (residual learning), formulating layer mapping as F(x) + x to resolve degradation and vanishing gradient obstacles in ultra-deep networks up to 152 layers. DenseNet (2017) connected each layer directly to all subsequent layers, maximizing feature reuse and gradient flow. MobileNet introduced depthwise separable convolutions to enable lightweight inference on edge devices.

Section 8: Transfer Learning and Fine-Tuning Paradigms
Training modern deep networks from scratch requires massive annotated datasets and heavy computation. Transfer learning reuses pre-trained models trained on large corpora like ImageNet. Feature extraction freezes all convolutional layers as fixed feature extractors and trains only a newly appended classification head. Fine-tuning unfreezes upper convolutional layers alongside the classifier, training with a reduced learning rate to adapt domain-specific representations while preventing catastrophic forgetting. Discriminative learning rates apply smaller rates to earlier layers and larger rates to task-specific layers.

Section 9: Advanced Computer Vision: Detection and Segmentation
Object detection localizes multiple instances within images and predicts class labels with bounding coordinates. Two-stage detectors like Faster R-CNN separate candidate localization from classification using Region Proposal Networks (RPN) and RoI Pooling. Single-stage detectors like YOLO (You Only Look Once) and SSD frame object detection as single unified regression problems directly from feature grids to bounding boxes, achieving real-time inference speeds. Semantic segmentation classifies every individual pixel into category labels without instance separation, utilizing Fully Convolutional Networks (FCN) and U-Net encoder-decoder architectures with lateral skip connections. Instance segmentation, exemplified by Mask R-CNN, combines bounding box localization with pixel-wise binary masking.

Section 10: Model Evaluation, Metrics, and Error Analysis
Classification performance is evaluated via confusion matrices detailing True Positives (TP), False Positives (FP), True Negatives (TN), and False Negatives (FN). Precision measures proportion of positive identifications that were correct: TP / (TP + FP). Recall measures proportion of actual positives correctly identified: TP / (TP + FN). The F1-Score represents the harmonic mean of precision and recall: 2 * (Precision * Recall) / (Precision + Recall). The Receiver Operating Characteristic (ROC) curve plots True Positive Rate against False Positive Rate across decision thresholds, with Area Under Curve (AUC) providing aggregate discriminative capability. Object detection precision is evaluated using Intersection over Union (IoU) and Mean Average Precision (mAP) computed across IoU thresholds.

Section 11: Generative Adversarial Networks and Latent Space
Generative Adversarial Networks (GAN) consist of two adversarial sub-networks: a Generator G that maps random latent vectors z to synthetic data, and a Discriminator D that functions as a binary classifier determining whether inputs originate from real datasets or generator outputs. The two models engage in a zero-sum minimax game. Objective optimization struggles with mode collapse, vanishing gradients when discriminator is optimal, and non-convergence. Deep Convolutional GANs (DCGAN) introduced batch normalization, strided convolutions, and leaky activations. Wasserstein GAN (WGAN) utilized Earth Mover's distance with gradient penalties to stabilize adversarial dynamics.

Section 12: Sequence Modeling and Transformer Self-Attention
Recurrent Neural Networks (RNN) and Long Short-Term Memory (LSTM) cells process sequential data via hidden state recurrence, using gating units (forget gate, input gate, output gate) to preserve long-range dependencies. Modern architectures adopt Transformers based entirely on self-attention mechanisms, computing attention weights as softmax(Q * K^T / sqrt(d_k)) * V. Multi-head attention allows joint modeling across distinct subspace representations. Positional encodings provide sequence order awareness. Vision Transformers (ViT) divide images into non-overlapping patches, projecting them into linear embeddings to process computer vision tasks as sequence modeling problems.
"""

def run_tests():
    print("\n==================================================")
    print("RUNNING PHASE 6 - PART 2: CONFIGURABLE QUIZ TESTS")
    print("==================================================")

    # ----------------------------------------------------
    # 1. TEST QUESTION COUNTS: 5, 10, 15, 20, 25, 30
    # ----------------------------------------------------
    print("\n--- 1. Question Counts (5, 10, 15, 20, 25, 30) ---")
    counts_to_test = [5, 10, 15, 20, 25, 30]
    for cnt in counts_to_test:
        quiz = generate_ai_mcqs(RICH_STUDY_MATERIAL, number_of_questions=cnt, difficulty="Mixed")
        log_test(f"1.{counts_to_test.index(cnt)+1} Question count request {cnt} returns {cnt} questions", len(quiz) == cnt, f"Returned: {len(quiz)}")
        # Verify no placeholder questions
        for q in quiz:
            q_text = q.get("question", "").lower()
            assert "placeholder" not in q_text and "lorem ipsum" not in q_text, f"Placeholder detected in: {q_text}"
            assert len(q.get("options", [])) == 4, f"Invalid options count: {q}"
            assert q.get("correct_answer") in q.get("options", []), f"Correct answer not in options: {q}"

    # Verify maximum bound capping at 30 questions
    quiz_over = generate_ai_mcqs(RICH_STUDY_MATERIAL, number_of_questions=50, difficulty="Mixed")
    log_test("1.7 Request exceeding 30 questions is capped at 30", len(quiz_over) <= 30, f"Returned: {len(quiz_over)}")

    # ----------------------------------------------------
    # 2. TEST DIFFICULTY LEVELS: Easy, Medium, Hard, Mixed
    # ----------------------------------------------------
    print("\n--- 2. Difficulty Levels (Easy, Medium, Hard, Mixed) ---")
    difficulties = ["Easy", "Medium", "Hard", "Mixed"]
    for diff in difficulties:
        quiz_diff = generate_ai_mcqs(RICH_STUDY_MATERIAL, number_of_questions=5, difficulty=diff)
        log_test(f"2.{difficulties.index(diff)+1} Difficulty option '{diff}' generates valid quiz", len(quiz_diff) == 5, f"Count: {len(quiz_diff)}")
        # Check difficulty metadata preserved
        diff_tags = [q.get("difficulty") for q in quiz_diff]
        log_test(f"2.{difficulties.index(diff)+1}b Difficulty tags present for '{diff}'", any(d in ["Easy", "Medium", "Hard", "Mixed"] for d in diff_tags), f"Tags: {diff_tags[:2]}")

    # ----------------------------------------------------
    # 3. TEST CAPACITY AWARENESS (Short Material)
    # ----------------------------------------------------
    print("\n--- 3. Short Material Capacity Awareness & Anti-Placeholder ---")
    short_text = "A perceptron computes a linear sum of inputs weighted by coefficients and applies a step function."
    quiz_short = generate_ai_mcqs(short_text, number_of_questions=25, difficulty="Medium")
    log_test("3.1 Short text generates fewer questions without fake placeholders", len(quiz_short) < 25, f"Questions generated: {len(quiz_short)}")
    log_test("3.2 Explanatory capacity note is provided", "capacity_note" in quiz_short[0], f"Note: {quiz_short[0].get('capacity_note')[:60]}...")

    # ----------------------------------------------------
    # 4. TEST QUIZ SUBMISSION, EVALUATION & MISTAKE TRACKING
    # ----------------------------------------------------
    print("\n--- 4. Quiz Evaluation, Scoring & Mistake Tracking ---")
    db = SessionLocal()
    stu = db.query(Student).filter(Student.email == "agent_student_a@example.com").first()
    if not stu:
        stu = db.query(Student).first()

    # Generate token using system session auth
    from backend.auth import create_student_session
    token = create_student_session(db, stu.id)
    headers = {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}

    # Submit a 10-question quiz result with difficulty="Hard"
    mock_results = [
        {"topic": "Deep Learning", "subject": "Deep Learning", "question": f"Question {i}", "selected_answer": "Option A" if i <= 7 else "Option B", "correct_answer": "Option A", "correct": i <= 7}
        for i in range(1, 11)
    ]

    res_eval = client.post(
        f"/analyze-performance?student_id={stu.id}&material=DL_Basics.pdf&difficulty=Hard",
        json=mock_results,
        headers=headers
    )
    log_test("4.1 /analyze-performance returns 200 OK", res_eval.status_code == 200)
    eval_data = res_eval.json()

    # Verify score calculation
    perf = eval_data.get("performance", {})
    log_test("4.2 Total questions evaluated correctly (10)", perf.get("total_questions") == 10, f"Total: {perf.get('total_questions')}")
    log_test("4.3 Correct answers recorded accurately (7)", perf.get("correct_answers") == 7, f"Correct: {perf.get('correct_answers')}")
    log_test("4.4 Incorrect answers recorded accurately (3)", perf.get("incorrect_answers") == 3, f"Incorrect: {perf.get('incorrect_answers')}")
    log_test("4.5 Score percentage computed accurately (70.0%)", perf.get("score_percentage") == 70.0, f"Score: {perf.get('score_percentage')}%")

    # Verify mistake responses tracked
    q_responses = eval_data.get("question_responses", [])
    log_test("4.6 Question responses recorded for each item (10)", len(q_responses) == 10)
    mistakes = [qr for qr in q_responses if not qr.get("is_correct")]
    log_test("4.7 Exactly 3 mistakes tracked", len(mistakes) == 3, f"Mistakes: {len(mistakes)}")

    # ----------------------------------------------------
    # 5. TEST PERFORMANCE HISTORY & DIFFICULTY PERSISTENCE
    # ----------------------------------------------------
    print("\n--- 5. Performance History & Difficulty Persistence ---")
    res_hist = client.get("/performance-history", headers=headers)
    log_test("5.1 GET /performance-history returns 200 OK", res_hist.status_code == 200)
    attempts = res_hist.json().get("attempts", [])
    log_test("5.2 History includes past attempts", len(attempts) > 0)
    last_attempt = attempts[0]
    log_test("5.3 Latest attempt preserves difficulty 'Hard'", last_attempt.get("difficulty") == "Hard", f"Difficulty: {last_attempt.get('difficulty')}")
    log_test("5.4 Latest attempt preserves total_questions = 10", last_attempt.get("total_questions") == 10, f"Total questions: {last_attempt.get('total_questions')}")

    # ----------------------------------------------------
    # 6. TEST BACKWARD COMPATIBILITY WITH REMEDIAL QUIZ
    # ----------------------------------------------------
    print("\n--- 6. Backward Compatibility: Remedial Quiz ---")
    weak_summary = [{"topic": "Deep Learning", "score_percentage": 50.0, "mistake_count": 3}]
    past_mistakes = [
        {"question_text": "Q1", "selected_answer": "Opt B", "correct_answer": "Opt A", "topic": "Deep Learning"}
    ]
    remedial_quiz = generate_remedial_mcqs(weak_summary, past_mistakes, number_of_questions=10, difficulty="Easy")
    log_test("6.1 Remedial quiz supports configurable question count (10)", len(remedial_quiz) == 10, f"Count: {len(remedial_quiz)}")
    log_test("6.2 Remedial quiz questions contain explanations", all(bool(q.get("explanation")) for q in remedial_quiz))

    # Clean up test attempt and question responses
    attempt_id = eval_data.get("attempt_id")
    if attempt_id:
        db.query(QuestionResponse).filter(QuestionResponse.quiz_attempt_id == attempt_id).delete()
        db.query(QuizAttempt).filter(QuizAttempt.id == attempt_id).delete()
        db.commit()

    db.close()

    print("\n==================================================")
    print("ALL PHASE 6 - PART 2 CONFIGURABLE QUIZ TESTS PASSED! [OK]")
    print("==================================================\n")

if __name__ == "__main__":
    run_tests()
