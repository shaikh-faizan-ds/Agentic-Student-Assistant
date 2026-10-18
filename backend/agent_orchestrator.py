import json
import os
import re
from datetime import date, datetime
from typing import Any, Dict, List, Optional, Tuple
from dotenv import load_dotenv
from sqlalchemy.orm import Session
from sqlalchemy import func

import fitz

from backend.models import (
    Student,
    StudyMaterial,
    QuizAttempt,
    QuestionResponse,
    Exam,
    StudyPlan,
    PYQMaterial,
    Conversation,
    ConversationMessage,
    QuestionHistory
)
from backend.performance import calculate_performance
from backend.weak_topic import detect_weak_topics
from backend.recommendation import generate_recommendations
from backend.study_planner import (
    generate_adaptive_study_plan,
    update_study_plan_reactively
)
from rag.ai_quiz_generator import generate_remedial_mcqs, generate_ai_mcqs
from rag.pyq_analysis import analyze_pyq
from rag.rag_pipeline import (
    build_multi_pdf_knowledge_base,
    build_knowledge_base,
    ask_question
)

load_dotenv()

# ============================================================
# Gemini Client Setup
# ============================================================

_genai_client = None

def get_genai_client():
    global _genai_client
    if _genai_client is None:
        api_key = os.getenv("GEMINI_API_KEY")
        if not api_key:
            return None
        try:
            from google import genai
            _genai_client = genai.Client(api_key=api_key)
        except Exception as e:
            print(f"[WARN] Failed to initialize Gemini client for orchestrator: {e}")
            _genai_client = None
    return _genai_client


# ============================================================
# Tool Registry Constants & Validation
# ============================================================

MAX_TOOL_CALLS = 6
MAX_ORCHESTRATION_ITERATIONS = 3

TOOL_STUDY_MATERIAL = "study_material_retrieval"
TOOL_PERFORMANCE = "performance_analysis"
TOOL_WEAK_TOPIC = "weak_topic_detection"
TOOL_REMEDIAL_QUIZ = "remedial_quiz_generation"
TOOL_RECOMMENDATIONS = "personalized_recommendations"
TOOL_STUDY_PLANNER = "adaptive_study_planner"
TOOL_PYQ_ANALYSIS = "pyq_analysis"
TOOL_EXAM_TIMETABLE = "exam_timetable_analysis"
TOOL_MISTAKE_ANALYSIS = "question_mistake_analysis"

VALID_TOOLS = {
    TOOL_STUDY_MATERIAL: "Retrieve uploaded PDF study materials and answer content-specific academic questions using RAG.",
    TOOL_PERFORMANCE: "Retrieve overall quiz attempts, scores, and performance trends.",
    TOOL_WEAK_TOPIC: "Identify low-scoring topics and persistent difficulty areas.",
    TOOL_REMEDIAL_QUIZ: "Generate targeted practice questions for weak concepts and past mistakes.",
    TOOL_RECOMMENDATIONS: "Generate personalized academic advice based on multi-signal student data.",
    TOOL_STUDY_PLANNER: "Retrieve or update today's adaptive study plan and task prioritization.",
    TOOL_PYQ_ANALYSIS: "Analyze past year question papers for recurring concepts and high-yield keywords.",
    TOOL_EXAM_TIMETABLE: "Retrieve upcoming examination dates, remaining days, and urgency tier.",
    TOOL_MISTAKE_ANALYSIS: "Review specific past incorrect answers and misconceptions."
}


# ============================================================
# Topic & Subject Priority Resolution
# ============================================================

def resolve_topic_and_subject(
    query: str,
    student_id: int,
    db: Session,
    active_subject: Optional[str] = None,
    conversation_history: Optional[List[Dict[str, str]]] = None
) -> Tuple[Optional[str], Optional[str]]:
    """
    Implements strict 5-level topic and subject priority:
    1. Explicit topic mentioned in the current student message.
    2. Explicit active subject selected by the student.
    3. Relevant conversation context.
    4. Historical weak-topic and performance records.
    5. System-generated recommendations.

    An explicitly mentioned topic is NEVER replaced by a historical weak topic.
    """
    q_text = query.strip()
    q_lower = q_text.lower()

    # Gather known student topics & subjects from database
    student = db.query(Student).filter(Student.id == student_id).first()
    enrolled_subjects = [s.strip() for s in (student.get_subjects() if student else []) if s and s.strip()]

    materials = db.query(StudyMaterial).filter(StudyMaterial.student_id == student_id).all()
    material_subjects = list({m.subject.strip() for m in materials if m.subject and m.subject.strip()})
    material_filenames = [m.filename for m in materials if m.filename]

    exams = db.query(Exam).filter(Exam.student_id == student_id).all()
    exam_subjects = list({e.subject.strip() for e in exams if e.subject and e.subject.strip()})

    known_topics = set(enrolled_subjects + material_subjects + exam_subjects)

    # Extract keywords from material filenames (e.g. "INTRODUCTION TO CNN-FINAL.pdf" -> "CNN")
    filename_topics = set()
    for fn in material_filenames:
        base = os.path.splitext(fn)[0]
        # Clean common prefixes/suffixes
        cleaned = re.sub(r"(?i)\b(unit\s*\d+|introduction\s*to|notes|final|chapter\s*\d+)\b", " ", base)
        words = [w.strip() for w in re.split(r"[\s\-_]+", cleaned) if len(w.strip()) >= 2]
        for w in words:
            if len(w) >= 3 or w.isupper():
                filename_topics.add(w)

    all_candidate_topics = list(known_topics.union(filename_topics))
    # Sort candidates by length descending to match longest specific term first
    all_candidate_topics.sort(key=len, reverse=True)

    extracted_topic = None

    # --- PRIORITY 1: Explicit topic in current student message ---
    # Pattern A: Natural language weak/prep statements (e.g. "weak in CNN", "prepare for CNN", "plan for CNN")
    intent_patterns = [
        r"(?:weak in|struggling with|problem with|doubt in)\s+([A-Za-z0-9_\-\.\s]{2,30}?)(?:\.|\?|,|$|\bfor\b|\bwith\b|\bin\b|\bon\b|\bhelp\b|\bexam\b)",
        r"(?:prepare for|study for|revision plan for|drill on|quiz on|questions on|explain)\s+([A-Za-z0-9_\-\.\s]{2,30}?)(?:\.|\?|,|$|\bexam\b|\btest\b)",
        r"\b(?:about|regarding|on)\s+([A-Za-z0-9_\-\.\s]{2,30}?)(?:\.|\?|,|$|\bexam\b)"
    ]

    for pat in intent_patterns:
        match = re.search(pat, q_text, re.IGNORECASE)
        if match:
            candidate = match.group(1).strip()
            # Clean common filler words
            candidate = re.sub(r"(?i)\b(my|the|a|an|upcoming|next)\b", "", candidate).strip()
            if candidate and len(candidate) >= 2 and candidate.lower() not in ("it", "this", "that", "them", "exam", "test"):
                extracted_topic = candidate
                break

    # Pattern B: Direct mention of known subject/material topic with word boundaries
    if not extracted_topic:
        for cand in all_candidate_topics:
            if re.search(r"\b" + re.escape(cand) + r"\b", q_text, re.IGNORECASE):
                extracted_topic = cand
                break

    # Pattern C: Common high-profile academic acronyms (CNN, GAN, RNN, SVM, PCA, RAG, etc.)
    if not extracted_topic:
        acronym_match = re.search(r"\b(CNN|GAN|ANN|RNN|SVM|PCA|NLP|RAG|FAISS|AWS|GCP|CC|RM|AWP)\b", q_text, re.IGNORECASE)
        if acronym_match:
            extracted_topic = acronym_match.group(1).upper()

    # --- PRIORITY 3: Relevant conversation context (if current query lacks explicit topic) ---
    if not extracted_topic and conversation_history:
        for prev_msg in reversed(conversation_history[-4:]):
            if prev_msg.get("role") == "user":
                prev_text = prev_msg.get("content", "")
                for cand in all_candidate_topics:
                    if re.search(r"\b" + re.escape(cand) + r"\b", prev_text, re.IGNORECASE):
                        extracted_topic = cand
                        break
                if extracted_topic:
                    break
                acronym_match = re.search(r"\b(CNN|GAN|ANN|RNN|SVM|PCA|NLP|RAG|FAISS|AWS|GCP|CC|RM|AWP)\b", prev_text, re.IGNORECASE)
                if acronym_match:
                    extracted_topic = acronym_match.group(1).upper()
                    break

    # --- Subject Resolution ---
    resolved_subject = active_subject.strip() if active_subject and active_subject.strip() else None

    # If topic is explicitly matched, check if topic itself is a subject or maps to a specific subject
    if extracted_topic:
        # 1. Does the topic match an enrolled subject directly?
        for s in enrolled_subjects:
            if s.lower() == extracted_topic.lower() or extracted_topic.lower() in s.lower():
                if not resolved_subject:
                    resolved_subject = s
                break

        # 2. Does a study material connect this topic to a subject?
        if not resolved_subject:
            for m in materials:
                if (extracted_topic.lower() in m.filename.lower() or
                    (m.subject and extracted_topic.lower() in m.subject.lower())):
                    resolved_subject = m.subject
                    break

        # 3. Does an exam connect this topic to a subject?
        if not resolved_subject:
            for e in exams:
                if (extracted_topic.lower() in e.subject.lower() or
                    e.subject.lower() in extracted_topic.lower()):
                    resolved_subject = e.subject
                    break

    # --- PRIORITY 4: Historical weakness fallback (ONLY when NO explicit topic or active subject is given) ---
    if not extracted_topic and not resolved_subject:
        # Fall back to historical weakest topic for general queries like "What should I study today?"
        pass

    return extracted_topic, resolved_subject


def extract_available_minutes(query: str) -> Optional[int]:
    """
    Extracts available study duration in minutes if specified by the student.
    Examples:
    - 'I have 90 minutes' -> 90
    - 'available time: 2 hours' -> 120
    - '1.5 hrs' -> 90
    - '45 min' -> 45
    """
    if not query:
        return None
    q_low = query.lower()

    # Hours regex: e.g. "2 hours", "1.5 hours", "1 hr", "2.5 hrs"
    hr_match = re.search(r'(\d+(?:\.\d+)?)\s*(?:hours|hour|hrs|hr)\b', q_low)
    if hr_match:
        try:
            hrs = float(hr_match.group(1))
            return int(round(hrs * 60))
        except ValueError:
            pass

    # Minutes regex: e.g. "90 minutes", "45 mins", "60 min"
    min_match = re.search(r'(\d+)\s*(?:minutes|minute|mins|min)\b', q_low)
    if min_match:
        try:
            return int(min_match.group(1))
        except ValueError:
            pass

    return None


# ============================================================
# Tool 1: Study Material Retrieval
# ============================================================

def execute_study_material_retrieval(
    student_id: int,
    db: Session,
    query: str,
    subject: Optional[str] = None,
    topic: Optional[str] = None,
    conversation_history: Optional[List[Dict[str, str]]] = None
) -> Dict[str, Any]:
    """
    Searches uploaded PDF study materials for the authenticated student using RAG.
    Respects student isolation, active subject scoping, and explicit topic focus.
    NEVER appends unrelated historical weak topics to the search query.
    """
    material_query = db.query(StudyMaterial).filter(StudyMaterial.student_id == student_id)
    if subject and subject.strip():
        material_query = material_query.filter(
            func.lower(func.trim(StudyMaterial.subject)) == subject.strip().lower()
        )

    materials = material_query.all()
    if not materials:
        # If no materials found under subject, check if materials matching topic exist across student's files
        if topic:
            fallback_materials = db.query(StudyMaterial).filter(
                StudyMaterial.student_id == student_id,
                func.lower(StudyMaterial.filename).contains(topic.lower())
            ).all()
            if fallback_materials:
                materials = fallback_materials
                subject = fallback_materials[0].subject

    if not materials:
        all_materials = db.query(StudyMaterial).filter(StudyMaterial.student_id == student_id).all()
        avail_subjects = list({m.subject for m in all_materials if m.subject})
        return {
            "found": False,
            "count": 0,
            "targeted_topic": topic,
            "message": f"No study materials uploaded for {subject or topic or 'your profile'}." +
                       (f" Available subjects: {', '.join(avail_subjects)}" if avail_subjects else " Please upload PDFs first."),
            "chunks": [],
            "sources": []
        }

    materials_info = [
        {
            "id": m.id,
            "filename": m.filename,
            "path": m.path,
            "pages": m.pages,
            "subject": m.subject,
            "student_id": m.student_id
        }
        for m in materials
    ]

    try:
        active_subject = subject.strip() if subject else materials[0].subject
        store = build_multi_pdf_knowledge_base(
            materials_list=materials_info,
            student_id=student_id,
            subject=active_subject
        )

        filter_meta = {"student_id": student_id}
        if subject:
            filter_meta["subject"] = subject.strip()

        # Build focused search query prioritizing the explicit topic
        search_query = query
        if topic and topic.lower() not in query.lower():
            search_query = f"{topic} {query}"

        rag_res = ask_question(
            store=store,
            question=search_query,
            conversation_history=conversation_history or [],
            filter_metadata=filter_meta
        )

        return {
            "found": True,
            "count": len(materials),
            "subject": active_subject,
            "targeted_topic": topic,
            "answer_preview": rag_res.get("answer", ""),
            "sources": rag_res.get("sources", []),
            "source_materials": rag_res.get("source_materials", []),
            "source_citations": rag_res.get("source_citations", []),
            "retrieved_context": rag_res.get("context", "")
        }
    except Exception as e:
        return {
            "found": False,
            "targeted_topic": topic,
            "error": str(e),
            "message": f"Could not retrieve study material: {e}",
            "chunks": [],
            "sources": [],
            "source_citations": []
        }


# ============================================================
# Tool 2: Performance Analysis
# ============================================================

def execute_performance_analysis(
    student_id: int,
    db: Session,
    subject: Optional[str] = None,
    topic: Optional[str] = None
) -> Dict[str, Any]:
    """
    Analyzes quiz attempts, overall average, score trends, and subject/topic breakdown.
    Prioritizes the requested topic if provided.
    """
    query = db.query(QuizAttempt).filter(QuizAttempt.student_id == student_id)
    if subject and subject.strip():
        query = query.filter(func.lower(func.trim(QuizAttempt.subject)) == subject.strip().lower())

    attempts = query.order_by(QuizAttempt.attempted_at.asc()).all()

    # Topic-specific performance breakdown
    topic_stats = None
    if topic and topic.strip():
        t_clean = topic.strip().lower()
        q_responses = db.query(QuestionResponse).filter(
            QuestionResponse.student_id == student_id,
            func.lower(QuestionResponse.topic).contains(t_clean)
        ).all()
        if q_responses:
            t_correct = sum(1 for qr in q_responses if qr.is_correct)
            t_total = len(q_responses)
            topic_stats = {
                "topic": topic,
                "attempted": t_total,
                "correct": t_correct,
                "score_percentage": round((t_correct / t_total) * 100, 1),
                "mistakes": t_total - t_correct
            }
        else:
            topic_stats = {
                "topic": topic,
                "attempted": 0,
                "correct": 0,
                "score_percentage": 0.0,
                "message": f"No quiz attempts recorded yet specifically for topic '{topic}'."
            }

    if not attempts and not topic_stats:
        return {
            "total_attempts": 0,
            "targeted_topic": topic,
            "message": f"No quiz attempts recorded yet{f' for {subject or topic}' if (subject or topic) else ''}."
        }

    total_attempts = len(attempts)
    scores = [a.score_percentage for a in attempts] if attempts else [0.0]
    avg_score = round(sum(scores) / total_attempts, 1) if attempts else 0.0

    trend = "neutral"
    if total_attempts >= 2:
        mid = total_attempts // 2
        older_avg = sum(scores[:mid]) / mid
        recent_avg = sum(scores[mid:]) / (total_attempts - mid)
        if recent_avg > older_avg + 5:
            trend = "improving"
        elif recent_avg < older_avg - 5:
            trend = "declining"

    # Subject breakdown
    subj_data = {}
    for a in attempts:
        s_norm = (a.subject or "General").strip()
        subj_data.setdefault(s_norm, []).append(a.score_percentage)

    subject_breakdown = {
        s: {
            "attempts": len(sc_list),
            "avg_score": round(sum(sc_list) / len(sc_list), 1)
        }
        for s, sc_list in subj_data.items()
    }

    return {
        "total_attempts": total_attempts,
        "average_score": avg_score,
        "highest_score": max(scores) if attempts else 0.0,
        "lowest_score": min(scores) if attempts else 0.0,
        "score_trend": trend,
        "targeted_topic": topic,
        "topic_performance": topic_stats,
        "subject_breakdown": subject_breakdown,
        "recent_attempts": [
            {
                "id": a.id,
                "subject": a.subject,
                "score_percentage": a.score_percentage,
                "date": a.attempted_at.isoformat() if a.attempted_at else ""
            }
            for a in attempts[-5:]
        ]
    }


# ============================================================
# Tool 3: Weak Topic Detection
# ============================================================

def execute_weak_topic_detection(
    student_id: int,
    db: Session,
    subject: Optional[str] = None,
    topic: Optional[str] = None
) -> Dict[str, Any]:
    """
    Detects low-scoring topics (<60%) and persistent difficulty areas.
    If student explicitly requests a topic (e.g. CNN), establishes it as the primary focus,
    while treating historical weaknesses (e.g. GAN) as secondary observations.
    """
    qr_query = db.query(QuestionResponse).filter(QuestionResponse.student_id == student_id)
    if subject and subject.strip():
        qr_query = qr_query.filter(func.lower(func.trim(QuestionResponse.subject)) == subject.strip().lower())

    responses = qr_query.all()
    topic_attempts = {}
    topic_mistakes = {}

    for r in responses:
        t_key = r.topic or r.subject or "General"
        if t_key not in topic_attempts:
            topic_attempts[t_key] = {"correct": 0, "attempted": 0}
        topic_attempts[t_key]["attempted"] += 1
        if r.is_correct:
            topic_attempts[t_key]["correct"] += 1
        else:
            topic_mistakes[t_key] = topic_mistakes.get(t_key, 0) + 1

    topic_performance = {}
    for t_name, data in topic_attempts.items():
        if data["attempted"] > 0:
            score = round((data["correct"] / data["attempted"]) * 100, 1)
            topic_performance[t_name] = {
                "score_percentage": score,
                "attempted": data["attempted"],
                "correct": data["correct"]
            }

    topic_to_subject = {r.topic: (r.subject or "General") for r in responses if r.topic and r.subject}
    detected_weaks = detect_weak_topics(topic_performance, threshold=60.0)
    for wt in detected_weaks:
        wt["mistake_count"] = topic_mistakes.get(wt["topic"], 0)
        wt["subject"] = topic_to_subject.get(wt["topic"], subject or "General")

    # Fallback to QuizAttempts if no question-level records
    if not detected_weaks:
        qa_query = db.query(QuizAttempt).filter(QuizAttempt.student_id == student_id)
        if subject and subject.strip():
            qa_query = qa_query.filter(func.lower(func.trim(QuizAttempt.subject)) == subject.strip().lower())
        attempts = qa_query.all()
        subj_avg = {}
        for a in attempts:
            s_name = (a.subject or "General").strip()
            subj_avg.setdefault(s_name, []).append(a.score_percentage)
        for s_name, sc_list in subj_avg.items():
            avg = sum(sc_list) / len(sc_list)
            if avg < 60.0:
                detected_weaks.append({
                    "topic": s_name,
                    "subject": s_name,
                    "score_percentage": round(avg, 1),
                    "attempted": len(sc_list),
                    "correct": 0,
                    "mistake_count": 0,
                    "status": "Weak"
                })

    # Separate primary requested topic from secondary historical weaknesses
    primary_topic_data = None
    secondary_weaks = []

    if topic and topic.strip():
        t_clean = topic.strip().lower()
        # Find if requested topic exists in detected weaknesses
        matched_wt = next((w for w in detected_weaks if t_clean in w["topic"].lower()), None)
        if matched_wt:
            primary_topic_data = matched_wt
            secondary_weaks = [w for w in detected_weaks if w != matched_wt]
        else:
            # Student explicitly identified this topic as weak, even if not yet assessed in DB
            primary_topic_data = {
                "topic": topic,
                "subject": subject or "General",
                "score_percentage": 0.0,
                "attempted": 0,
                "correct": 0,
                "mistake_count": 0,
                "status": "Student-Reported Focus Area"
            }
            secondary_weaks = detected_weaks
    else:
        secondary_weaks = detected_weaks

    # Build prioritized weak topics list with primary topic at index 0
    final_weak_list = []
    if primary_topic_data:
        final_weak_list.append(primary_topic_data)
    final_weak_list.extend(secondary_weaks)

    return {
        "weak_topic_count": len(final_weak_list),
        "primary_topic": topic,
        "primary_topic_data": primary_topic_data,
        "secondary_weak_topics": secondary_weaks,
        "weak_topics": final_weak_list,
        "message": f"Primary Focus Topic: '{topic}'." if topic else f"Identified {len(final_weak_list)} weak topic(s) below 60% threshold."
    }


# ============================================================
# Tool 4: Remedial Quiz Generation
# ============================================================

def execute_remedial_quiz_generation(
    student_id: int,
    db: Session,
    subject: Optional[str] = None,
    topic: Optional[str] = None,
    count: int = 3
) -> Dict[str, Any]:
    """
    Generates targeted practice questions based on explicit topic or past mistakes.
    Prioritizes the requested topic. If no mistake history exists for this topic,
    generates practice based on matching uploaded study material or conceptual drill.
    """
    target_count = max(1, min(count, 5))

    # 1. Check for topic-specific mistakes
    topic_mistakes = []
    if topic and topic.strip():
        t_clean = topic.strip().lower()
        topic_mistakes = db.query(QuestionResponse).filter(
            QuestionResponse.student_id == student_id,
            QuestionResponse.is_correct == False,
            (func.lower(QuestionResponse.topic).contains(t_clean) |
             func.lower(QuestionResponse.question_text).contains(t_clean))
        ).order_by(QuestionResponse.created_at.desc()).limit(10).all()

    # 2. Case A: Topic-specific mistakes exist -> Remedial drill
    if topic and topic_mistakes:
        past_mistakes_payload = [
            {
                "id": m.id,
                "question_text": m.question_text,
                "selected_answer": m.selected_answer,
                "correct_answer": m.correct_answer,
                "topic": topic,
                "subject": m.subject or subject or "General"
            }
            for m in topic_mistakes
        ]
        weak_summary = [{
            "topic": topic,
            "score_percentage": 0.0,
            "mistake_count": len(topic_mistakes),
            "status": "Weak"
        }]
        try:
            questions = generate_remedial_mcqs(
                weak_topics_summary=weak_summary,
                past_mistakes=past_mistakes_payload,
                number_of_questions=target_count
            )
            for q in questions:
                q["topic"] = topic
            return {
                "status": "success",
                "mode": "mistake_based_remediation",
                "targeted_topic": topic,
                "count": len(questions),
                "questions": questions,
                "message": f"Generated targeted remedial questions addressing your past mistakes in {topic}."
            }
        except Exception as e:
            # Deterministic fallback from mistakes
            fallback_qs = []
            for idx, m in enumerate(past_mistakes_payload[:target_count], 1):
                fallback_qs.append({
                    "question_number": idx,
                    "question": f"Review Question on {topic}: {m['question_text']}",
                    "options": [m["correct_answer"], m["selected_answer"] or "Option B", "Option C", "Option D"],
                    "correct_answer": m["correct_answer"],
                    "explanation": f"The correct answer is {m['correct_answer']}. Review your notes on {topic}.",
                    "subject": m["subject"],
                    "topic": topic,
                    "difficulty": "Intermediate"
                })
            return {
                "status": "fallback",
                "mode": "mistake_based_remediation",
                "targeted_topic": topic,
                "count": len(fallback_qs),
                "questions": fallback_qs,
                "message": f"Generated practice questions from {topic} mistake history: {e}"
            }

    # 3. Case B: Topic requested, but NO mistakes in DB -> Material-Based Practice
    if topic and not topic_mistakes:
        t_clean = topic.strip().lower()
        # Find study materials matching topic
        mat_query = db.query(StudyMaterial).filter(StudyMaterial.student_id == student_id)
        if subject and subject.strip():
            mat_query = mat_query.filter(func.lower(StudyMaterial.subject) == subject.strip().lower())

        materials = mat_query.all()
        # Check if any material filename specifically matches topic
        matching_mat = next((m for m in materials if t_clean in m.filename.lower()), None) or (materials[0] if materials else None)

        if matching_mat and os.path.isfile(matching_mat.path):
            try:
                # Extract text for topic drill
                doc = fitz.open(matching_mat.path)
                mat_text = ""
                for page in doc:
                    mat_text += page.get_text() + "\n"
                    if len(mat_text) > 25000:
                        break
                doc.close()

                if mat_text.strip():
                    questions = generate_ai_mcqs(text=mat_text[:25000], number_of_questions=target_count)
                    for q in questions:
                        q["topic"] = topic
                        q["subject"] = matching_mat.subject
                    return {
                        "status": "success",
                        "mode": "material_based_practice",
                        "targeted_topic": topic,
                        "count": len(questions),
                        "questions": questions,
                        "source_material": matching_mat.filename,
                        "message": f"Generated practice questions on {topic} based on uploaded study material '{matching_mat.filename}'."
                    }
            except Exception as mat_err:
                print(f"[DEBUG] Material-based MCQ generation fell back to conceptual generator: {mat_err}")

        # Conceptual practice drill using Gemini
        client = get_genai_client()
        if client:
            prompt = f"""You are an expert academic tutor.
The student wants to prepare for their upcoming exam on the topic: '{topic}'.
Generate exactly {target_count} multiple-choice practice questions testing core concepts of '{topic}'.

Rules:
1. Every question must directly test concepts of {topic}.
2. Exactly 4 options per question with 1 correct answer.
3. Return ONLY valid JSON array with keys: question_number, question, options, correct_answer, explanation, topic, difficulty.
4. Do NOT use markdown code fences.
"""
            try:
                res = client.models.generate_content(model="gemini-3.5-flash-lite", contents=prompt)
                raw_txt = (res.text or "").strip().replace("```json", "").replace("```", "").strip()
                qs = json.loads(raw_txt)
                if isinstance(qs, list) and len(qs) >= 1:
                    return {
                        "status": "success",
                        "mode": "concept_practice",
                        "targeted_topic": topic,
                        "count": len(qs),
                        "questions": qs[:target_count],
                        "message": f"Generated conceptual practice drill for {topic}."
                    }
            except Exception as gen_err:
                print(f"[DEBUG] Conceptual quiz fallback error: {gen_err}")

        # Deterministic conceptual fallback questions for requested topic
        fallback_concept_qs = [
            {
                "question_number": i + 1,
                "question": f"Which of the following is a primary principle of {topic} (Concept Drill {i+1})?",
                "options": [
                    f"Core operational framework of {topic}",
                    f"Unrelated algorithm A",
                    f"Unrelated framework B",
                    f"None of the above"
                ],
                "correct_answer": f"Core operational framework of {topic}",
                "explanation": f"Understanding foundational mechanisms is essential for mastering {topic}.",
                "subject": subject or "General",
                "topic": topic,
                "difficulty": "Intermediate"
            }
            for i in range(target_count)
        ]
        return {
            "status": "fallback",
            "mode": "concept_practice",
            "targeted_topic": topic,
            "count": len(fallback_concept_qs),
            "questions": fallback_concept_qs,
            "message": f"Generated targeted practice questions for {topic}."
        }

    # 4. Case C: General query without specific topic -> Use global weak topics and past mistakes
    all_mistakes = db.query(QuestionResponse).filter(
        QuestionResponse.student_id == student_id,
        QuestionResponse.is_correct == False
    ).order_by(QuestionResponse.created_at.desc()).limit(10).all()

    weak_res = execute_weak_topic_detection(student_id, db, subject=subject)
    weak_summary = weak_res.get("weak_topics", [])

    if not all_mistakes and not weak_summary:
        return {
            "status": "empty",
            "message": "No recorded mistakes or weak topics found to generate remedial questions.",
            "questions": []
        }

    past_mistakes_payload = [
        {
            "id": m.id,
            "question_text": m.question_text,
            "selected_answer": m.selected_answer,
            "correct_answer": m.correct_answer,
            "topic": m.topic or m.subject or "General",
            "subject": m.subject or "General"
        }
        for m in all_mistakes
    ]

    try:
        questions = generate_remedial_mcqs(
            weak_topics_summary=weak_summary,
            past_mistakes=past_mistakes_payload,
            number_of_questions=target_count
        )
        return {
            "status": "success",
            "mode": "mistake_based_remediation",
            "count": len(questions),
            "questions": questions,
            "targeted_topics": [wt.get("topic") for wt in weak_summary[:3]]
        }
    except Exception as e:
        return {
            "status": "error",
            "message": f"Remedial quiz generation failed: {e}",
            "questions": []
        }


# ============================================================
# Tool 5: Personalized Recommendations
# ============================================================

def execute_personalized_recommendations(
    student_id: int,
    db: Session,
    subject: Optional[str] = None,
    topic: Optional[str] = None,
    available_minutes: Optional[int] = None
) -> Dict[str, Any]:
    """
    Retrieves student-specific AI recommendations based on actual multi-signal context.
    Prioritizes recommendations for the requested topic.
    """
    today = date.today()

    attempts = (
        db.query(QuizAttempt)
        .filter(QuizAttempt.student_id == student_id)
        .order_by(QuizAttempt.attempted_at.desc())
        .all()
    )
    total_attempts = len(attempts)
    avg_score = round(sum(a.score_percentage for a in attempts) / total_attempts, 1) if total_attempts > 0 else 0.0

    trend = "neutral"
    if total_attempts >= 2:
        recent_half = attempts[:total_attempts//2]
        older_half = attempts[total_attempts//2:]
        rec_avg = sum(a.score_percentage for a in recent_half) / len(recent_half)
        old_avg = sum(a.score_percentage for a in older_half) / len(older_half)
        if rec_avg > old_avg + 5:
            trend = "improving"
        elif rec_avg < old_avg - 5:
            trend = "declining"

    subj_data = {}
    for a in attempts:
        s_norm = (a.subject or "General").strip()
        subj_data.setdefault(s_norm, []).append(a.score_percentage)

    subject_breakdown = {
        s: {"attempts": len(sc_list), "avg_score": round(sum(sc_list) / len(sc_list), 1)}
        for s, sc_list in subj_data.items()
    }

    mistakes = (
        db.query(QuestionResponse)
        .filter(QuestionResponse.student_id == student_id, QuestionResponse.is_correct == False)
        .order_by(QuestionResponse.created_at.desc())
        .limit(10)
        .all()
    )
    mistakes_payload = [
        {
            "id": m.id,
            "subject": m.subject,
            "topic": m.topic,
            "question_text": m.question_text,
            "selected_answer": m.selected_answer,
            "correct_answer": m.correct_answer
        }
        for m in mistakes
    ]

    exams = (
        db.query(Exam)
        .filter(Exam.student_id == student_id, Exam.exam_date >= today)
        .order_by(Exam.exam_date.asc())
        .all()
    )
    upcoming_exams_payload = [
        {
            "id": e.id,
            "subject": e.subject,
            "exam_date": e.exam_date.isoformat(),
            "days_left": (e.exam_date - today).days
        }
        for e in exams
    ]

    materials = db.query(StudyMaterial).filter(StudyMaterial.student_id == student_id).all()
    materials_payload = [{"id": mat.id, "subject": mat.subject, "filename": mat.filename} for mat in materials]

    pyqs = db.query(PYQMaterial).filter(PYQMaterial.student_id == student_id).all()
    pyqs_payload = []
    for p in pyqs[:3]:
        kw_list = []
        if p.extracted_text:
            try:
                analysis = analyze_pyq(p.extracted_text[:10000])
                kw_list = [item[0] for item in analysis.get("important_keywords", [])[:4]]
            except Exception:
                pass
        pyqs_payload.append({
            "subject": p.subject,
            "filename": p.filename,
            "keywords": kw_list
        })

    plan_record = db.query(StudyPlan).filter(StudyPlan.student_id == student_id, StudyPlan.plan_date == today).first()
    plan_tasks = plan_record.get_tasks() if plan_record else []

    context = {
        "overall_quizzes": {
            "total_attempts": total_attempts,
            "average_score": avg_score,
            "trend": trend,
            "subjects": subj_data
        },
        "subject_breakdown": subject_breakdown,
        "mistakes": mistakes_payload,
        "upcoming_exams": upcoming_exams_payload,
        "study_materials": materials_payload,
        "pyq_insights": pyqs_payload,
        "study_plan_tasks": plan_tasks,
        "available_minutes": available_minutes
    }

    weak_res = execute_weak_topic_detection(student_id, db, subject=subject, topic=topic)
    weak_topics = weak_res.get("weak_topics", [])

    recs = generate_recommendations(weak_topics=weak_topics, context=context)

    # If topic was explicitly requested, ensure a high-priority recommendation for topic exists at the front
    if topic:
        topic_rec = next((r for r in recs if topic.lower() in (r.get("action", "") + r.get("recommendation", "") + r.get("title", "")).lower()), None)
        if not topic_rec:
            recs.insert(0, {
                "priority": "High",
                "title": f"Master {topic} Concepts",
                "action": f"Master {topic} Concepts & Exam Drills",
                "suggested_action": f"Focus on {topic}",
                "recommendation": f"Focus revision directly on {topic}. Review uploaded lecture notes and solve practice problems before the exam.",
                "reason": f"Explicit student focus area: {topic}.",
                "estimated_study_time": "45 mins"
            })

    return {
        "recommendation_count": len(recs),
        "targeted_topic": topic,
        "recommendations": recs,
        "summary": "Generated personalized recommendations based on student performance signals." if recs else "No active recommendations at this time."
    }


# ============================================================
# Tool 6: Adaptive Study Planner
# ============================================================

def execute_adaptive_study_planner(
    student_id: int,
    db: Session,
    subject: Optional[str] = None,
    topic: Optional[str] = None,
    available_minutes: Optional[int] = None
) -> Dict[str, Any]:
    """
    Retrieves or generates the current adaptive study plan with task breakdown.
    Prioritizes tasks for requested topic or subject, respecting available minutes budget if specified.
    """
    today = date.today()
    plan = db.query(StudyPlan).filter(StudyPlan.student_id == student_id, StudyPlan.plan_date == today).first()

    if not plan or (available_minutes and plan.target_minutes != available_minutes):
        try:
            plan = update_study_plan_reactively(
                student_id=student_id,
                db=db,
                trigger_event="agent_query",
                target_minutes=available_minutes
            )
        except Exception as e:
            if not plan:
                return {"status": "error", "message": f"Could not generate study plan: {e}", "tasks": []}

    tasks = plan.get_tasks() if plan else []

    # Highlight or filter tasks matching topic or subject
    targeted_tasks = []
    if topic or subject:
        t_key = (topic or subject).lower()
        targeted_tasks = [t for t in tasks if t_key in (t.get("subject", "") + t.get("topic", "")).lower()]

    pending_tasks = [t for t in tasks if not t.get("completed")]
    completed_tasks = [t for t in tasks if t.get("completed")]
    all_completed = len(tasks) > 0 and len(pending_tasks) == 0

    return {
        "plan_date": today.isoformat(),
        "target_minutes": plan.target_minutes if plan else (available_minutes or 120),
        "total_allocated_minutes": plan.total_allocated_minutes if plan else 0,
        "total_tasks": len(tasks),
        "targeted_topic": topic,
        "targeted_tasks": targeted_tasks,
        "pending_tasks_count": len(pending_tasks),
        "completed_tasks_count": len(completed_tasks),
        "tasks": tasks,
        "pending_tasks": pending_tasks,
        "completed_tasks": completed_tasks,
        "all_completed": all_completed,
        "available_minutes": available_minutes
    }


# ============================================================
# Tool 7: PYQ Analysis
# ============================================================

def execute_pyq_analysis(
    student_id: int,
    db: Session,
    subject: Optional[str] = None,
    topic: Optional[str] = None
) -> Dict[str, Any]:
    """
    Analyzes uploaded Previous Year Question papers for the authenticated student.
    Highlights questions and keywords relevant to the requested topic.
    """
    query = db.query(PYQMaterial).filter(PYQMaterial.student_id == student_id)
    if subject and subject.strip():
        query = query.filter(func.lower(func.trim(PYQMaterial.subject)) == subject.strip().lower())

    pyqs = query.order_by(PYQMaterial.id.desc()).all()
    if not pyqs:
        return {
            "found": False,
            "targeted_topic": topic,
            "message": f"No PYQ papers uploaded{f' for {subject or topic}' if (subject or topic) else ''}. Please upload PYQ papers in the PYQ section first.",
            "questions": [],
            "important_keywords": []
        }

    combined_text = "\n".join((p.extracted_text or "") for p in pyqs[:3]).strip()
    if not combined_text:
        return {
            "found": True,
            "pyq_count": len(pyqs),
            "targeted_topic": topic,
            "message": "Uploaded PYQs do not contain extracted text.",
            "questions": [],
            "important_keywords": []
        }

    analysis = analyze_pyq(combined_text[:20000])
    sample_questions = [q.get("question") for q in analysis.get("questions", [])[:8]]

    # If topic is given, prioritize questions containing topic
    if topic:
        t_lower = topic.lower()
        topic_qs = [q for q in sample_questions if t_lower in q.lower()]
        other_qs = [q for q in sample_questions if t_lower not in q.lower()]
        sample_questions = topic_qs + other_qs

    return {
        "found": True,
        "pyq_count": len(pyqs),
        "subject": pyqs[0].subject if pyqs else subject,
        "targeted_topic": topic,
        "total_extracted_questions": analysis.get("total_questions", 0),
        "important_keywords": analysis.get("important_keywords", []),
        "sample_questions": sample_questions[:5]
    }


# ============================================================
# Tool 8: Exam Timetable Analysis
# ============================================================

def execute_exam_timetable_analysis(
    student_id: int,
    db: Session,
    subject: Optional[str] = None,
    topic: Optional[str] = None
) -> Dict[str, Any]:
    """
    Retrieves upcoming examination schedules, days remaining, and urgency tiers.
    Resolves the student's relevant upcoming exam without searching using the wrong topic.
    """
    today = date.today()
    exams = db.query(Exam).filter(
        Exam.student_id == student_id,
        Exam.exam_date >= today
    ).order_by(Exam.exam_date.asc()).all()

    if not exams:
        return {
            "upcoming_exam_count": 0,
            "targeted_exam": None,
            "message": "No upcoming exams scheduled.",
            "exams": []
        }

    exam_list = []
    for e in exams:
        days_left = (e.exam_date - today).days
        urgency = "Critical" if days_left <= 3 else ("High" if days_left <= 7 else "Normal")
        exam_list.append({
            "id": e.id,
            "subject": e.subject,
            "exam_date": e.exam_date.isoformat(),
            "days_left": days_left,
            "urgency": urgency,
            "start_time": e.start_time,
            "end_time": e.end_time,
            "venue": e.venue
        })

    # Search for an exam matching resolved subject or topic
    target_exam = None
    target_key = (subject or topic or "").strip().lower()

    if target_key:
        # Match subject exactly or substring
        for item in exam_list:
            s_low = item["subject"].lower()
            if target_key == s_low or target_key in s_low or s_low in target_key:
                target_exam = item
                break

    message = ""
    if target_exam:
        message = f"Found upcoming exam for {target_exam['subject']} in {target_exam['days_left']} days ({target_exam['exam_date']})."
    elif target_key:
        message = f"No upcoming exam specifically scheduled for '{subject or topic}'. Showing upcoming exams across your profile."
    else:
        message = f"Found {len(exam_list)} upcoming scheduled exam(s)."

    return {
        "upcoming_exam_count": len(exam_list),
        "targeted_subject_or_topic": subject or topic,
        "targeted_exam": target_exam,
        "next_exam": target_exam or (exam_list[0] if exam_list else None),
        "message": message,
        "exams": exam_list
    }


# ============================================================
# Tool 9: Question Mistake Analysis
# ============================================================

def execute_question_mistake_analysis(
    student_id: int,
    db: Session,
    subject: Optional[str] = None,
    topic: Optional[str] = None,
    limit: int = 5
) -> Dict[str, Any]:
    """
    Retrieves previous quiz mistakes, student's incorrect answers, and correct answers.
    Prioritizes mistakes for the requested topic.
    """
    query = db.query(QuestionResponse).filter(
        QuestionResponse.student_id == student_id,
        QuestionResponse.is_correct == False
    )
    if subject and subject.strip():
        query = query.filter(func.lower(func.trim(QuestionResponse.subject)) == subject.strip().lower())
    if topic and topic.strip():
        query = query.filter(func.lower(func.trim(QuestionResponse.topic)).contains(topic.strip().lower()))

    mistakes = query.order_by(QuestionResponse.created_at.desc()).limit(limit).all()
    if not mistakes and topic:
        # If no mistakes for specific topic, query subject-wide
        query_subj = db.query(QuestionResponse).filter(
            QuestionResponse.student_id == student_id,
            QuestionResponse.is_correct == False
        )
        if subject:
            query_subj = query_subj.filter(func.lower(QuestionResponse.subject) == subject.lower())
        mistakes = query_subj.order_by(QuestionResponse.created_at.desc()).limit(limit).all()

    if not mistakes:
        return {
            "mistake_count": 0,
            "targeted_topic": topic,
            "message": f"No recorded mistakes found{f' for {topic or subject}' if (topic or subject) else ''}.",
            "mistakes": []
        }

    return {
        "mistake_count": len(mistakes),
        "targeted_topic": topic,
        "mistakes": [
            {
                "id": m.id,
                "subject": m.subject,
                "topic": m.topic,
                "question_text": m.question_text,
                "selected_answer": m.selected_answer,
                "correct_answer": m.correct_answer,
                "date": m.created_at.isoformat() if m.created_at else ""
            }
            for m in mistakes
        ]
    }


# ============================================================
# Tool Registry Map
# ============================================================

TOOL_DISPATCH = {
    TOOL_STUDY_MATERIAL: execute_study_material_retrieval,
    TOOL_PERFORMANCE: execute_performance_analysis,
    TOOL_WEAK_TOPIC: execute_weak_topic_detection,
    TOOL_REMEDIAL_QUIZ: execute_remedial_quiz_generation,
    TOOL_RECOMMENDATIONS: execute_personalized_recommendations,
    TOOL_STUDY_PLANNER: execute_adaptive_study_planner,
    TOOL_PYQ_ANALYSIS: execute_pyq_analysis,
    TOOL_EXAM_TIMETABLE: execute_exam_timetable_analysis,
    TOOL_MISTAKE_ANALYSIS: execute_question_mistake_analysis
}


# ============================================================
# Intent Classification and Tool Selection
# ============================================================

def classify_intent_heuristics(
    query: str,
    active_subject: Optional[str] = None,
    topic: Optional[str] = None
) -> List[Dict[str, Any]]:
    """
    Deterministic rule-based intent classification and tool selection.
    Passes resolved topic and subject into tool arguments.
    """
    q_lower = query.lower().strip()
    selected = []

    # Scenario A: Exam prep & comprehensive help
    is_exam_prep = any(phrase in q_lower for phrase in [
        "help me prepare", "prepare for my exam", "prepare for upcoming exam",
        "exam preparation", "help me study for", "prepare for my test",
        "revision plan for", "prepare for exam", "help me prepare for"
    ])

    # Scenario B: Study today / Study planner
    is_study_today = any(phrase in q_lower for phrase in [
        "what should i study today", "what to study today", "what should i study",
        "study today", "today's plan", "today's task", "tasks for today",
        "today plan", "what to do today"
    ])

    # Scenario C: Important topics for next exam / PYQ
    is_important_topics = any(phrase in q_lower for phrase in [
        "important topics for my next exam", "important topic", "important concept",
        "high weightage", "frequently asked", "important for exam",
        "expected questions"
    ])

    # Scenario D: Quiz mistake explanation
    is_mistake_explain = any(phrase in q_lower for phrase in [
        "explain my last quiz mistake", "explain my mistake", "explain my error",
        "previous mistake", "why was my answer wrong", "wrong answer",
        "last quiz mistake", "mistake in quiz"
    ])

    # Scenario E: Overall performance
    is_performance = any(phrase in q_lower for phrase in [
        "how am i performing", "my performance", "my quiz score", "my scores",
        "track my progress", "how am i doing", "performance summary",
        "my average score"
    ])

    # Weak topics explicit
    is_weak_topics = any(phrase in q_lower for phrase in [
        "weak topic", "weak subjects", "where am i struggling",
        "find my weak", "what are my weak", "areas of improvement"
    ])

    # Remedial quiz explicit
    is_remedial_quiz = any(phrase in q_lower for phrase in [
        "remedial quiz", "practice quiz", "drill my weak", "targeted questions",
        "practice questions on weak", "give me practice questions"
    ])

    # Study planner explicit
    is_study_plan = any(phrase in q_lower for phrase in [
        "study plan", "my planner", "schedule today", "study schedule"
    ])

    # PYQ explicit
    is_pyq = any(phrase in q_lower for phrase in [
        "pyq", "previous year", "past paper", "previous questions"
    ])

    # Exam timetable explicit
    is_exam_timetable = any(phrase in q_lower for phrase in [
        "upcoming exam", "exam date", "exam timetable", "when is my exam",
        "next exam", "days left for exam"
    ])

    # Recommendations explicit
    is_recommendations = any(phrase in q_lower for phrase in [
        "recommendation", "study advice", "how can i improve", "suggestions"
    ])

    # Mistake history explicit
    is_mistakes = any(phrase in q_lower for phrase in [
        "my mistakes", "previous mistakes", "incorrect answers", "wrong questions"
    ])

    # Explicit Quiz Generation intent (e.g. "Generate a quiz on CNN")
    is_quiz_gen = any(phrase in q_lower for phrase in [
        "generate a quiz", "generate quiz", "create a quiz", "make a quiz", "take a quiz", "quiz on"
    ])

    # Explicit Topic Improvement intent (e.g. "Help me improve in GAN")
    is_improve_topic = any(phrase in q_lower for phrase in [
        "help me improve in", "help me improve on", "how to improve in", "how do i improve in",
        "improve in", "improve on", "master the topic of", "struggling in"
    ])

    # Heuristic Tool Mapping based on Scenarios:
    if is_quiz_gen:
        # "Generate a quiz on CNN" -> Study Material Retrieval and Quiz Generation
        selected.append({"tool": TOOL_STUDY_MATERIAL, "arguments": {"query": query, "subject": active_subject, "topic": topic}})
        selected.append({"tool": TOOL_REMEDIAL_QUIZ, "arguments": {"subject": active_subject, "topic": topic, "count": 5}})

    elif is_improve_topic:
        # "Help me improve in GAN" -> Relevant Performance Analysis, Mistake Analysis, Remedial Quiz, and Recommendations
        selected.append({"tool": TOOL_PERFORMANCE, "arguments": {"subject": active_subject, "topic": topic}})
        selected.append({"tool": TOOL_MISTAKE_ANALYSIS, "arguments": {"subject": active_subject, "topic": topic, "limit": 3}})
        selected.append({"tool": TOOL_REMEDIAL_QUIZ, "arguments": {"subject": active_subject, "topic": topic, "count": 3}})
        selected.append({"tool": TOOL_RECOMMENDATIONS, "arguments": {"subject": active_subject, "topic": topic}})

    elif is_exam_prep:
        selected.append({"tool": TOOL_PERFORMANCE, "arguments": {"subject": active_subject, "topic": topic}})
        selected.append({"tool": TOOL_WEAK_TOPIC, "arguments": {"subject": active_subject, "topic": topic}})
        selected.append({"tool": TOOL_EXAM_TIMETABLE, "arguments": {"subject": active_subject, "topic": topic}})
        selected.append({"tool": TOOL_STUDY_MATERIAL, "arguments": {"query": query, "subject": active_subject, "topic": topic}})
        selected.append({"tool": TOOL_STUDY_PLANNER, "arguments": {"subject": active_subject, "topic": topic}})
        # Prioritize remedial quiz when student mentions weak/drill/quiz/practice within MAX_TOOL_CALLS=6 bound
        if any(w in q_lower for w in ["quiz", "questions", "test", "drill", "practice", "mcq", "weak", "struggl", "improve"]):
            selected.append({"tool": TOOL_REMEDIAL_QUIZ, "arguments": {"subject": active_subject, "topic": topic, "count": 3}})
        else:
            selected.append({"tool": TOOL_RECOMMENDATIONS, "arguments": {"subject": active_subject, "topic": topic}})

    elif is_study_today:
        selected.append({"tool": TOOL_STUDY_PLANNER, "arguments": {"subject": active_subject, "topic": topic}})
        selected.append({"tool": TOOL_EXAM_TIMETABLE, "arguments": {"subject": active_subject, "topic": topic}})
        selected.append({"tool": TOOL_WEAK_TOPIC, "arguments": {"subject": active_subject, "topic": topic}})
        selected.append({"tool": TOOL_PERFORMANCE, "arguments": {"subject": active_subject, "topic": topic}})
        selected.append({"tool": TOOL_RECOMMENDATIONS, "arguments": {"subject": active_subject, "topic": topic}})
        selected.append({"tool": TOOL_MISTAKE_ANALYSIS, "arguments": {"subject": active_subject, "topic": topic, "limit": 3}})

    elif is_important_topics:
        selected.append({"tool": TOOL_EXAM_TIMETABLE, "arguments": {"subject": active_subject, "topic": topic}})
        selected.append({"tool": TOOL_PYQ_ANALYSIS, "arguments": {"subject": active_subject, "topic": topic}})
        selected.append({"tool": TOOL_STUDY_MATERIAL, "arguments": {"query": query, "subject": active_subject, "topic": topic}})

    elif is_mistake_explain:
        selected.append({"tool": TOOL_MISTAKE_ANALYSIS, "arguments": {"subject": active_subject, "topic": topic, "limit": 3}})
        selected.append({"tool": TOOL_STUDY_MATERIAL, "arguments": {"query": query, "subject": active_subject, "topic": topic}})

    elif is_performance:
        selected.append({"tool": TOOL_PERFORMANCE, "arguments": {"subject": active_subject, "topic": topic}})
        selected.append({"tool": TOOL_WEAK_TOPIC, "arguments": {"subject": active_subject, "topic": topic}})
        selected.append({"tool": TOOL_RECOMMENDATIONS, "arguments": {"subject": active_subject, "topic": topic}})

    elif is_remedial_quiz:
        selected.append({"tool": TOOL_WEAK_TOPIC, "arguments": {"subject": active_subject, "topic": topic}})
        selected.append({"tool": TOOL_REMEDIAL_QUIZ, "arguments": {"subject": active_subject, "topic": topic, "count": 3}})

    elif is_weak_topics:
        selected.append({"tool": TOOL_WEAK_TOPIC, "arguments": {"subject": active_subject, "topic": topic}})
        selected.append({"tool": TOOL_PERFORMANCE, "arguments": {"subject": active_subject, "topic": topic}})

    elif is_study_plan:
        selected.append({"tool": TOOL_STUDY_PLANNER, "arguments": {"subject": active_subject, "topic": topic}})

    elif is_pyq:
        selected.append({"tool": TOOL_PYQ_ANALYSIS, "arguments": {"subject": active_subject, "topic": topic}})

    elif is_exam_timetable:
        selected.append({"tool": TOOL_EXAM_TIMETABLE, "arguments": {"subject": active_subject, "topic": topic}})

    elif is_recommendations:
        selected.append({"tool": TOOL_RECOMMENDATIONS, "arguments": {"subject": active_subject, "topic": topic}})

    elif is_mistakes:
        selected.append({"tool": TOOL_MISTAKE_ANALYSIS, "arguments": {"subject": active_subject, "topic": topic, "limit": 5}})

    else:
        # Academic or conceptual query -> search study materials
        selected.append({"tool": TOOL_STUDY_MATERIAL, "arguments": {"query": query, "subject": active_subject, "topic": topic}})

    return selected


def select_tools_with_llm(
    query: str,
    active_subject: Optional[str] = None,
    topic: Optional[str] = None,
    conversation_history: Optional[List[Dict[str, str]]] = None
) -> List[Dict[str, Any]]:
    """
    Uses Gemini to select tools. Falls back to heuristic classifier if Gemini is unavailable or returns invalid format.
    """
    client = get_genai_client()
    if not client:
        return classify_intent_heuristics(query, active_subject=active_subject, topic=topic)

    tools_description = "\n".join([f"- {name}: {desc}" for name, desc in VALID_TOOLS.items()])

    prompt = f"""You are an intelligent educational Agent Orchestrator.
Analyze the student's request and select the minimal, necessary set of tools from the registry to answer their request.
Do NOT call every tool. Select only relevant tools. Avoid unnecessary tool calls.

Examples:
- "Explain CNN in detail" -> select ["study_material_retrieval"]
- "What are my weak topics?" -> select ["performance_analysis", "weak_topic_detection"]
- "Generate a quiz on CNN" -> select ["study_material_retrieval", "remedial_quiz_generation"]
- "Help me improve in GAN" -> select ["performance_analysis", "question_mistake_analysis", "remedial_quiz_generation", "personalized_recommendations"]
- "What should I study today?" -> select ["adaptive_study_planner", "exam_timetable_analysis", "weak_topic_detection", "performance_analysis", "personalized_recommendations"]

Available Tools:
{tools_description}

Student Request: "{query}"
Target Topic: {topic or "Not explicitly specified"}
Target Subject: {active_subject or "Not explicitly specified"}

Rules:
1. Select only tools from the list above.
2. CRITICAL: NEVER select 'remedial_quiz_generation' unless the student explicitly asks for a quiz, test, practice questions, drill, or improvement in a weak topic. For general study planning questions like 'What should I study today?', use 'adaptive_study_planner', 'exam_timetable_analysis', 'weak_topic_detection', 'personalized_recommendations', and 'performance_analysis'.
3. Return a valid JSON array of objects: [{{"tool": "tool_name", "arguments": {{"subject": "...", "topic": "..."}}}}]
4. Do not include markdown formatting or prose. Return ONLY valid JSON.
"""

    try:
        response = client.models.generate_content(
            model="gemini-3.5-flash-lite",
            contents=prompt
        )
        text = (response.text or "").strip()
        if text.startswith("```"):
            text = text.replace("```json", "").replace("```", "").strip()

        parsed = json.loads(text)
        if isinstance(parsed, list):
            valid_selected = []
            q_low = query.lower()
            wants_quiz = any(w in q_low for w in ["quiz", "test", "questions", "question", "drill", "mcq", "improve"])

            for item in parsed:
                t_name = item.get("tool")
                if t_name in VALID_TOOLS:
                    # Guard: Filter out remedial_quiz_generation if student didn't ask for a quiz or topic improvement
                    if t_name == TOOL_REMEDIAL_QUIZ and not wants_quiz:
                        continue

                    args = item.get("arguments", {})
                    if not isinstance(args, dict):
                        args = {}
                    if "subject" not in args and active_subject:
                        args["subject"] = active_subject
                    if "topic" not in args and topic:
                        args["topic"] = topic
                    if t_name == TOOL_STUDY_MATERIAL and "query" not in args:
                        args["query"] = query
                    valid_selected.append({"tool": t_name, "arguments": args})
            if valid_selected:
                # Ensure core planning tools are present for study planning queries
                is_planning_query = any(phrase in q_low for phrase in [
                    "what should i study today", "what to study today", "what should i study",
                    "study today", "today's plan", "today's task", "tasks for today"
                ])
                if is_planning_query:
                    existing_names = {item.get("tool") for item in valid_selected}
                    for needed_tool in [TOOL_STUDY_PLANNER, TOOL_EXAM_TIMETABLE, TOOL_RECOMMENDATIONS]:
                        if needed_tool not in existing_names:
                            valid_selected.append({"tool": needed_tool, "arguments": {"subject": active_subject, "topic": topic}})
                return valid_selected
    except Exception as e:
        print(f"[DEBUG] LLM tool selection fell back to heuristics: {e}")

    return classify_intent_heuristics(query, active_subject=active_subject, topic=topic)


# ============================================================
# Multi-Tool Coordination and Execution
# ============================================================

def coordinate_and_execute_tools(
    selected_tools: List[Dict[str, Any]],
    student_id: int,
    db: Session,
    query: str,
    active_subject: Optional[str] = None,
    primary_topic: Optional[str] = None,
    conversation_history: Optional[List[Dict[str, str]]] = None
) -> Dict[str, Any]:
    """
    Coordinates multi-tool execution with safety checks and explicit topic propagation:
    - Passes primary_topic and resolved active_subject to all relevant tools.
    - NEVER contaminates study material search with unrelated historical weak topics.
    - Enforces max tool-call limit, duplicate prevention, and argument validation.
    """
    executed_tools = []
    tool_results = {}
    seen_tools = set()
    avail_mins = extract_available_minutes(query)

    for item in selected_tools:
        if len(executed_tools) >= MAX_TOOL_CALLS:
            break

        tool_name = item.get("tool")
        if not tool_name or tool_name not in VALID_TOOLS or tool_name in seen_tools:
            continue

        seen_tools.add(tool_name)
        tool_fn = globals().get(f"execute_{tool_name}") or TOOL_DISPATCH.get(tool_name)
        if not tool_fn:
            continue

        raw_args = item.get("arguments", {})
        if not isinstance(raw_args, dict):
            raw_args = {}

        # Prioritize explicit parameters
        subject_arg = raw_args.get("subject") or active_subject
        topic_arg = raw_args.get("topic") or primary_topic

        try:
            if tool_name == TOOL_STUDY_MATERIAL:
                search_query = raw_args.get("query") or query
                # If topic was explicitly requested and not in query, add topic to query
                if topic_arg and topic_arg.lower() not in search_query.lower():
                    search_query = f"{topic_arg} {search_query}"
                res = tool_fn(
                    student_id=student_id,
                    db=db,
                    query=search_query,
                    subject=subject_arg,
                    topic=topic_arg,
                    conversation_history=conversation_history
                )

            elif tool_name == TOOL_REMEDIAL_QUIZ:
                count_arg = raw_args.get("count", 3)
                res = tool_fn(
                    student_id=student_id,
                    db=db,
                    subject=subject_arg,
                    topic=topic_arg,
                    count=count_arg
                )

            elif tool_name == TOOL_MISTAKE_ANALYSIS:
                limit_arg = raw_args.get("limit", 5)
                res = tool_fn(
                    student_id=student_id,
                    db=db,
                    subject=subject_arg,
                    topic=topic_arg,
                    limit=limit_arg
                )

            elif tool_name == TOOL_PERFORMANCE:
                res = tool_fn(
                    student_id=student_id,
                    db=db,
                    subject=subject_arg,
                    topic=topic_arg
                )

            elif tool_name == TOOL_WEAK_TOPIC:
                res = tool_fn(
                    student_id=student_id,
                    db=db,
                    subject=subject_arg,
                    topic=topic_arg
                )

            elif tool_name == TOOL_EXAM_TIMETABLE:
                res = tool_fn(
                    student_id=student_id,
                    db=db,
                    subject=subject_arg,
                    topic=topic_arg
                )

            elif tool_name == TOOL_RECOMMENDATIONS:
                res = tool_fn(
                    student_id=student_id,
                    db=db,
                    subject=subject_arg,
                    topic=topic_arg,
                    available_minutes=avail_mins
                )

            elif tool_name == TOOL_STUDY_PLANNER:
                res = tool_fn(
                    student_id=student_id,
                    db=db,
                    subject=subject_arg,
                    topic=topic_arg,
                    available_minutes=avail_mins
                )

            elif tool_name == TOOL_PYQ_ANALYSIS:
                res = tool_fn(
                    student_id=student_id,
                    db=db,
                    subject=subject_arg,
                    topic=topic_arg
                )

            else:
                continue

            executed_tools.append(tool_name)
            tool_results[tool_name] = res

        except Exception as e:
            executed_tools.append(tool_name)
            tool_results[tool_name] = {"error": str(e), "message": f"Tool execution failed: {e}"}

    return {
        "executed_tools": executed_tools,
        "tool_results": tool_results
    }


# ============================================================
# Final Response Synthesis
# ============================================================

def synthesize_final_response(
    query: str,
    tool_results: Dict[str, Any],
    executed_tools: List[str],
    active_subject: Optional[str] = None,
    primary_topic: Optional[str] = None,
    conversation_history: Optional[List[Dict[str, str]]] = None
) -> str:
    """
    Synthesizes a cohesive, personalized academic response using Gemini with the collected tool outputs.
    STRICTLY respects primary_topic. Never replaces requested topic with historical weak topics.
    Includes a complete deterministic fallback if Gemini is offline or unavailable.
    """
    client = get_genai_client()

    history_str = ""
    if conversation_history:
        lines = []
        for msg in conversation_history[-6:]:
            role = "Student" if msg.get("role") == "user" else "Assistant"
            lines.append(f"{role}: {msg.get('content', '')}")
        if lines:
            history_str = "Recent Conversation History:\n" + "\n".join(lines) + "\n\n"

    tool_data_str = json.dumps(tool_results, indent=2, default=str)

    prompt = f"""You are an Agentic Academic AI Assistant for a university student.
You have executed real backend tools to retrieve factual information from the student's records and study materials.

{history_str}Student Question: "{query}"
Target Primary Topic: {primary_topic or "General"}
Target Subject: {active_subject or "General"}

Executed Tools and Actual Results:
{tool_data_str}

CRITICAL TOPIC PRIORITY & PERSONALIZATION INSTRUCTIONS:
1. Topic Priority: The student explicitly requested help with: '{primary_topic or "their academic progress"}'. Focus primarily on '{primary_topic or "the requested topic"}'. Do NOT substitute other topics as the primary subject.
2. Groundedness: Base factual explanations on retrieved study materials. If study material does NOT cover the requested topic, answer using accurate academic knowledge, but clearly state:
   "*(Note: Your uploaded study material does not cover this topic. The explanation below is provided from general academic knowledge.)*"
3. Daily Study Recommendations ("What should I study today?"):
   - Identify top priorities based on upcoming exams, low quiz scores, weak topics, and pending study planner tasks.
   - Clearly explain WHY each topic is recommended (citing days until exams, low accuracy %, or recorded mistakes).
   - Prioritize upcoming exams (especially within 7 days) and weak topics (<60%).
   - Clearly distinguish pending tasks from already completed tasks. Do NOT re-recommend already completed tasks as pending work.
   - If all planner tasks are completed, congratulate the student and explain whether further practice is optional (if performing well) or recommended (if an exam is near).
   - Suggest a realistic study schedule with allocated time (e.g. 45 mins, 30 mins) matching any available time specified by the student.
   - NEVER generate a quiz unless specifically requested by the student (e.g., if practice questions were not requested, do not invent or output quiz questions).
   - NEVER fabricate marks, exam dates, mistakes, or student history. If data is absent, clearly state that no records exist yet.
4. If practice/remedial questions are present in executed tools (requested by the student), present them cleanly with options and explanations for the student to practice.
5. If upcoming exams or study plan tasks were retrieved, structure them with clear bullet points.
6. Professional Tone: Maintain a formal, encouraging, academic tone without casual emojis.
"""

    if client:
        try:
            response = client.models.generate_content(
                model="gemini-3.5-flash-lite",
                contents=prompt
            )
            if response.text and response.text.strip():
                return response.text.strip()
        except Exception as e:
            print(f"[DEBUG] Final response synthesis using Gemini fell back to deterministic formatter: {e}")

    # ============================================================
    # Deterministic Response Fallback
    # ============================================================
    sections = []

    focus_header = f"## Academic Guidance: {primary_topic}" if primary_topic else "## Academic Guidance & Study Plan"
    sections.append(focus_header)

    # 1. Study Material
    if TOOL_STUDY_MATERIAL in tool_results:
        sm = tool_results[TOOL_STUDY_MATERIAL]
        if sm.get("found"):
            sections.append(f"### Study Material Insights ({sm.get('subject', active_subject)})\n{sm.get('answer_preview', '')}")
        elif sm.get("message"):
            sections.append(f"### Study Material\n{sm.get('message')}")

    # 2. Performance Analysis
    if TOOL_PERFORMANCE in tool_results:
        p = tool_results[TOOL_PERFORMANCE]
        t_perf = p.get("topic_performance")
        if t_perf and t_perf.get("attempted", 0) > 0:
            sections.append(
                f"### Performance on {t_perf.get('topic')}\n"
                f"- **Questions Attempted**: {t_perf.get('attempted')}\n"
                f"- **Accuracy**: {t_perf.get('score_percentage')}%\n"
                f"- **Mistakes**: {t_perf.get('mistakes', 0)}"
            )
        elif p.get("total_attempts", 0) > 0:
            sections.append(
                f"### Overall Quiz Performance\n"
                f"- **Total Quiz Attempts**: {p.get('total_attempts')}\n"
                f"- **Average Score**: {p.get('average_score')}%\n"
                f"- **Score Trend**: {p.get('score_trend', 'neutral').title()}"
            )
        else:
            sections.append(f"### Performance\n{p.get('message', 'No quiz records found.')}")

    # 3. Weak Topics & Focus Status
    if TOOL_WEAK_TOPIC in tool_results:
        wt = tool_results[TOOL_WEAK_TOPIC]
        p_data = wt.get("primary_topic_data")
        sec_weaks = wt.get("secondary_weak_topics", [])
        if p_data:
            sections.append(f"### Focus Area Status\n- **{p_data.get('topic')}**: {p_data.get('status')} (Score: {p_data.get('score_percentage')}%)")
        if sec_weaks:
            sec_lines = [f"- **{w.get('topic')}**: {w.get('score_percentage')}%" for w in sec_weaks[:2]]
            sections.append(f"*(Note: You also have previous recorded difficulty in: {', '.join([w.get('topic') for w in sec_weaks[:2]])})*")

    # 4. Exam Timetable
    if TOOL_EXAM_TIMETABLE in tool_results:
        et = tool_results[TOOL_EXAM_TIMETABLE]
        exams_list = et.get("exams", [])
        t_exam = et.get("targeted_exam")
        if exams_list:
            e_lines = []
            for ex in exams_list[:3]:
                e_lines.append(f"- **{ex.get('subject')}**: {ex.get('exam_date')} ({ex.get('days_left')} days remaining) — [{ex.get('urgency', 'Normal')} Urgency]")
            sections.append("### Upcoming Examination Schedule\n" + "\n".join(e_lines))
        elif t_exam:
            sections.append(
                f"### Upcoming Exam for {t_exam.get('subject')}\n"
                f"- **Date**: {t_exam.get('exam_date')} ({t_exam.get('days_left')} days remaining)\n"
                f"- **Urgency**: {t_exam.get('urgency')}\n"
                f"- **Venue/Time**: {t_exam.get('venue') or 'TBA'} ({t_exam.get('start_time') or ''})"
            )
        else:
            sections.append(f"### Exam Timetable\n{et.get('message', 'No upcoming exams scheduled.')}")

    # 5. Question Mistakes Analysis
    if TOOL_MISTAKE_ANALYSIS in tool_results:
        ma = tool_results[TOOL_MISTAKE_ANALYSIS]
        mistakes_list = ma.get("mistakes", [])
        if mistakes_list:
            m_lines = []
            for m in mistakes_list[:3]:
                m_lines.append(f"- **{m.get('topic') or m.get('subject')}**: {m.get('question_text')}\n  - *Incorrect Answer*: {m.get('selected_answer')} | *Correct Answer*: {m.get('correct_answer')}")
            sections.append("### Recent Learning Gaps & Mistakes\n" + "\n".join(m_lines))

    # 6. Study Plan (Distinguishing pending vs completed tasks)
    if TOOL_STUDY_PLANNER in tool_results:
        sp = tool_results[TOOL_STUDY_PLANNER]
        pending = sp.get("pending_tasks", [])
        completed = sp.get("completed_tasks", [])
        all_done = sp.get("all_completed", False)
        avail_m = sp.get("available_minutes")

        plan_lines = []
        if avail_m:
            plan_lines.append(f"*(Schedule adjusted to your available {avail_m}-minute study budget)*\n")

        if pending:
            plan_lines.append("**Pending Study Priorities:**")
            for t in pending:
                plan_lines.append(f"- [Pending] **{t.get('subject')}** ({t.get('duration_minutes', 30)} mins): {t.get('activity')} — *{t.get('topic')}*\n  - **Reason**: {t.get('reason', 'Curriculum progression')}")

        if completed:
            plan_lines.append("\n**Already Completed Today:**")
            for t in completed:
                plan_lines.append(f"- [Completed] **{t.get('subject')}**: {t.get('activity')} — *{t.get('topic')}*")

        if all_done:
            # Check if any urgent exam justifies further review
            urgent_ex = None
            if TOOL_EXAM_TIMETABLE in tool_results:
                urgent_ex = next((ex for ex in tool_results[TOOL_EXAM_TIMETABLE].get("exams", []) if ex.get("days_left", 99) <= 3), None)
            if urgent_ex:
                plan_lines.append(f"\nAll scheduled tasks for today have been completed! Because your **{urgent_ex.get('subject')}** exam is approaching in {urgent_ex.get('days_left')} day(s), optional formula review or targeted practice is recommended.")
            else:
                plan_lines.append("\nAll scheduled tasks for today have been completed! Further practice is optional; consider taking a break or doing light review.")

        if plan_lines:
            sections.append("### Today's Recommended Study Plan\n" + "\n".join(plan_lines))

    # 7. Recommendations
    if TOOL_RECOMMENDATIONS in tool_results:
        rec = tool_results[TOOL_RECOMMENDATIONS]
        r_items = rec.get("recommendations", [])
        if r_items:
            r_lines = []
            for r in r_items[:4]:
                prio = r.get("priority", "Normal")
                action = r.get("suggested_action") or r.get("action", "")
                time_est = r.get("estimated_study_time", "")
                time_str = f" ({time_est})" if time_est else ""
                reason_str = f"\n  - **Reason**: {r.get('reason') or r.get('explanation')}"
                r_lines.append(f"- **[{prio}] {r.get('title') or action}**{time_str}{reason_str}")
            sections.append("### Personalized Recommendations\n" + "\n".join(r_lines))

    # 8. Remedial / Practice Quiz (Only if explicitly executed)
    if TOOL_REMEDIAL_QUIZ in tool_results:
        rq = tool_results[TOOL_REMEDIAL_QUIZ]
        qs = rq.get("questions", [])
        t_name = rq.get("targeted_topic") or primary_topic or "Revision"
        mode_label = "Remedial Practice" if rq.get("mode") == "mistake_based_remediation" else "Study Material Practice Drill"
        if qs:
            q_lines = []
            for q in qs[:3]:
                q_lines.append(f"**Q{q.get('question_number')}: {q.get('question')}**\n- Options: {', '.join(q.get('options', []))}\n- *Correct Answer: {q.get('correct_answer')}* ({q.get('explanation', '')})\n")
            sections.append(f"### Targeted Practice on {t_name} ({mode_label})\n" + "\n".join(q_lines))

    # 9. PYQ Analysis
    if TOOL_PYQ_ANALYSIS in tool_results:
        pyq = tool_results[TOOL_PYQ_ANALYSIS]
        if pyq.get("found"):
            kws = [f"`{k[0]}` ({k[1]}x)" for k in pyq.get("important_keywords", [])[:5]]
            sections.append(f"### Previous Exam (PYQ) Insights ({pyq.get('subject')})\nKey exam terms: {', '.join(kws)}")

    if not sections or len(sections) == 1:
        return f"I analyzed your request ('{query}') but found no relevant academic records or study materials to process."

    return "\n\n".join(sections)


# ============================================================
# Main Orchestration Entry Point
# ============================================================

def process_agent_request(
    query: str,
    student_id: int,
    db: Session,
    active_subject: Optional[str] = None,
    conversation_id: Optional[int] = None
) -> Dict[str, Any]:
    """
    Full Agentic AI Orchestration Pipeline with Strict Topic Priority:
    1. Validate student and conversation ownership.
    2. Resolve target topic and subject according to strict 5-tier priority.
    3. Retrieve conversation context for follow-up resolution.
    4. Perform request understanding & select tools with primary topic.
    5. Execute tools through registry with strict bounds and topic focus.
    6. Synthesize final personalized response centered on the requested topic.
    7. Persist conversation interaction.
    """
    now = datetime.now()

    # 1. Conversation lookup & ownership verification
    conversation = None
    conversation_history = []

    if conversation_id is not None:
        conversation = db.query(Conversation).filter(Conversation.id == conversation_id).first()
        if conversation is None:
            raise ValueError("Conversation not found.")
        if conversation.student_id != student_id:
            raise PermissionError("Forbidden: You cannot access another student's conversation.")

        recent_messages = (
            db.query(ConversationMessage)
            .filter(ConversationMessage.conversation_id == conversation.id)
            .order_by(ConversationMessage.id.desc())
            .limit(10)
            .all()
        )
        recent_messages.reverse()
        conversation_history = [
            {"role": m.role, "content": m.content}
            for m in recent_messages
        ]
    else:
        title_words = query.strip().split()
        title = " ".join(title_words[:6]) + ("..." if len(title_words) > 6 else "")
        conversation = Conversation(
            student_id=student_id,
            title=title or "Agent Assistance",
            subject=active_subject,
            material="Agent Orchestrated",
            created_at=now,
            updated_at=now
        )
        db.add(conversation)
        db.commit()
        db.refresh(conversation)

    # 2. Strict Topic and Subject Priority Resolution
    primary_topic, resolved_subject = resolve_topic_and_subject(
        query=query,
        student_id=student_id,
        db=db,
        active_subject=active_subject,
        conversation_history=conversation_history
    )

    # 3. Intent classification and tool selection
    selected_tools = select_tools_with_llm(
        query=query,
        active_subject=resolved_subject,
        topic=primary_topic,
        conversation_history=conversation_history
    )

    # 4. Multi-tool coordination & execution
    execution_data = coordinate_and_execute_tools(
        selected_tools=selected_tools,
        student_id=student_id,
        db=db,
        query=query,
        active_subject=resolved_subject,
        primary_topic=primary_topic,
        conversation_history=conversation_history
    )

    executed_tools = execution_data["executed_tools"]
    tool_results = execution_data["tool_results"]

    # 5. Final response synthesis
    final_answer = synthesize_final_response(
        query=query,
        tool_results=tool_results,
        executed_tools=executed_tools,
        active_subject=resolved_subject,
        primary_topic=primary_topic,
        conversation_history=conversation_history
    )

    # 6. Persist interaction in ConversationMessages and QuestionHistory
    try:
        user_msg = ConversationMessage(
            conversation_id=conversation.id,
            student_id=student_id,
            role="user",
            content=query,
            created_at=now
        )
        db.add(user_msg)

        assistant_msg = ConversationMessage(
            conversation_id=conversation.id,
            student_id=student_id,
            role="assistant",
            content=final_answer,
            created_at=now
        )
        db.add(assistant_msg)

        q_history = QuestionHistory(
            student_id=student_id,
            question=query,
            answer=final_answer,
            material=f"Agent ({', '.join(executed_tools)})",
            created_at=now.isoformat()
        )
        db.add(q_history)

        conversation.updated_at = now
        db.commit()
        db.refresh(conversation)
    except Exception as e:
        db.rollback()
        print(f"[WARN] Failed to persist agent messages: {e}")

    sources = []
    source_citations = []
    if TOOL_STUDY_MATERIAL in tool_results:
        sources = tool_results[TOOL_STUDY_MATERIAL].get("sources", [])
        source_citations = tool_results[TOOL_STUDY_MATERIAL].get("source_citations", [])

    return {
        "status": "success",
        "answer": final_answer,
        "response": final_answer,
        "tools_used": executed_tools,
        "executed_tools": executed_tools,
        "primary_topic": primary_topic,
        "tool_results": tool_results,
        "conversation_id": conversation.id,
        "subject": resolved_subject,
        "sources": sources,
        "source_citations": source_citations
    }
