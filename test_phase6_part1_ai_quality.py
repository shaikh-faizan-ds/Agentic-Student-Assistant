import os
import sys
import re
from unittest.mock import patch, MagicMock
from fastapi.testclient import TestClient

from backend.main import app
from backend.database import SessionLocal
from backend.models import Student, StudyMaterial, Conversation, ConversationMessage
from rag.llm import classify_question_format, generate_answer

client = TestClient(app)

def log_test(title, passed, extra=""):
    tag = "[PASS]" if passed else "[FAIL]"
    print(f"{tag} {title} - {extra}")
    if not passed:
        raise AssertionError(f"Test failed: {title} - {extra}")
    return passed

def run_tests():
    print("\n==================================================")
    print("RUNNING PHASE 6 - PART 1: AI QUALITY TESTS")
    print("==================================================")

    # 1. Test Question Style & Adaptive Length Classification
    print("\n--- 1. Question Style & Adaptive Length Classification ---")
    
    # 1.1 "Define CNN" -> Short definition
    f_def = classify_question_format("Define CNN")
    log_test("1.1 'Define CNN' maps to definition style", f_def["style"] == "definition", f"Style: {f_def['style']}")

    # 1.2 "What is CNN?" -> Normal explanation
    f_norm = classify_question_format("What is CNN?")
    log_test("1.2 'What is CNN?' maps to normal explanation style", f_norm["style"] == "normal", f"Style: {f_norm['style']}")

    # 1.3 "Explain CNN" -> Detailed explanation
    f_det = classify_question_format("Explain CNN")
    log_test("1.3 'Explain CNN' maps to detailed explanation style", f_det["style"] == "detailed", f"Style: {f_det['style']}")

    # 1.4 "Explain CNN in detail" -> Comprehensive explanation
    f_comp = classify_question_format("Explain CNN in detail")
    log_test("1.4 'Explain CNN in detail' maps to comprehensive style", f_comp["style"] == "comprehensive", f"Style: {f_comp['style']}")

    # 1.5 "Explain CNN for 7 marks" -> Exam-oriented answer
    f_marks = classify_question_format("Explain CNN for 7 marks")
    log_test("1.5 'Explain CNN for 7 marks' maps to exam_marks style with marks=7", f_marks["style"] == "exam_marks" and f_marks["marks"] == 7, f"Style: {f_marks['style']}, marks={f_marks.get('marks')}")

    # 1.6 "Explain CNN step by step" -> Sequential explanation
    f_step = classify_question_format("Explain CNN step by step")
    log_test("1.6 'Explain CNN step by step' maps to step_by_step style", f_step["style"] == "step_by_step", f"Style: {f_step['style']}")

    # 2. Test Grounding, Detailed Sections & Disclaimers
    print("\n--- 2. Grounding, Detailed Sections & Disclaimers ---")

    study_context = [
        "Convolutional Neural Networks (CNN) are specialized neural network architectures designed for processing grid data like images.",
        "A CNN consists of convolutional layers that apply filters to extract local features, ReLU activation functions to add non-linearity, pooling layers (MaxPooling) to downsample feature maps and reduce parameters, and fully connected dense layers to perform classification."
    ]

    # Short definition generation
    ans_def = generate_answer("Define CNN", study_context)
    log_test("2.1 'Define CNN' generates concise answer", len(ans_def.split()) < 220, f"Words: {len(ans_def.split())}")

    # Detailed explanation generation
    ans_detail = generate_answer("Explain CNN in detail", study_context)
    has_sections = any(h in ans_detail for h in ["###", "##", "**"])
    log_test("2.2 'Explain CNN in detail' produces structured sectioned answer", has_sections and len(ans_detail.split()) > 100, f"Words: {len(ans_detail.split())}")

    # 7-mark exam answer generation
    ans_marks = generate_answer("Explain CNN for 7 marks", study_context)
    log_test("2.3 'Explain CNN for 7 marks' produces exam-oriented answer", len(ans_marks.split()) > 100, f"Words: {len(ans_marks.split())}")

    # Step-by-step generation
    ans_step = generate_answer("Explain CNN step by step", study_context)
    has_steps = any(kw in ans_step.lower() for kw in ["step 1", "step 2", "step", "1.", "first", "next"])
    log_test("2.4 'Explain CNN step by step' produces sequential breakdown", has_steps, "Sequential steps present")

    # General knowledge disclaimer when topic is absent from study materials
    ans_gk = generate_answer("Explain Quantum Key Distribution in detail", [])
    has_disclaimer = any(phrase in ans_gk.lower() for phrase in ["general academic knowledge", "general knowledge", "study material", "not cover this topic"])
    log_test("2.5 Empty context generates explicit General Knowledge disclaimer", has_disclaimer, f"Disclaimer check: {has_disclaimer}")

    # 3. Conversational Memory in Ask AI
    print("\n--- 3. Conversational Memory & Follow-up Understanding ---")
    conv_hist = [
        {"role": "user", "content": "What is a Convolutional Layer?"},
        {"role": "assistant", "content": "A Convolutional layer extracts spatial feature maps using learnable kernels."}
    ]
    ans_followup = generate_answer("What activation function is typically applied immediately after it?", study_context, conversation_history=conv_hist)
    log_test("3.1 Follow-up question references previous context and provides answer", len(ans_followup) > 30 and ("relu" in ans_followup.lower() or "activation" in ans_followup.lower()), f"Response preview: {ans_followup[:100]}...")

    # 4. Adaptive Retrieval Depth in RAG Pipeline
    print("\n--- 4. Adaptive Retrieval Depth in RAG Pipeline ---")
    from backend.agent_orchestrator import execute_study_material_retrieval

    db = SessionLocal()
    stu = db.query(Student).first()
    if stu:
        # Check retrieval function accepts active parameters and produces clean citations
        rag_out = execute_study_material_retrieval(
            student_id=stu.id,
            db=db,
            query="Explain CNN architecture in detail",
            subject=stu.get_subjects()[0] if stu.get_subjects() else None
        )
        log_test("4.1 Study material retrieval returns valid dictionary", isinstance(rag_out, dict))
        if rag_out.get("found"):
            log_test("4.2 Source citations contain NO [object Object] anomalies", all(isinstance(c, str) and "[object" not in c for c in rag_out.get("source_citations", [])))
            log_test("4.3 Sources contain detailed chunks", len(rag_out.get("sources", [])) > 0)
        else:
            log_test("4.2 Clean fallback message when student has no uploaded materials", "message" in rag_out)
    db.close()

    print("\n==================================================")
    print("ALL PHASE 6 - PART 1 AI QUALITY TESTS PASSED! [OK]")
    print("==================================================\n")

if __name__ == "__main__":
    run_tests()
