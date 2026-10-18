import json
import os
from dotenv import load_dotenv
from google import genai

load_dotenv()

_client = None

def get_genai_client():
    global _client
    if _client is None:
        api_key = os.getenv("GEMINI_API_KEY")
        if not api_key:
            raise ValueError("GEMINI_API_KEY was not found in environment")
        _client = genai.Client(api_key=api_key)
    return _client


def generate_recommendations(weak_topics, context=None):
    """
    Generate intelligent, multi-signal personalized study recommendations.
    Signals synthesized from actual student records:
    1. Overall quiz performance, subject-wise, topic-wise, and weak topics
    2. Repeated incorrect answers / misconceptions (from QuestionResponse)
    3. Score trends across recent quiz attempts (from QuizAttempt)
    4. Upcoming examinations (from Exam Timetable)
    5. Available study materials (from StudyMaterial)
    6. PYQ analysis insights (from PYQMaterial)
    7. Current study plan tasks & pending work (from StudyPlan)
    """
    # If no weak topics and no context activity at all, return empty
    has_activity = bool(
        weak_topics or
        (context and (
            context.get("overall_quizzes") or
            context.get("mistakes") or
            context.get("upcoming_exams") or
            context.get("study_materials") or
            context.get("study_plan_tasks")
        ))
    )

    if not has_activity:
        return []

    # 1. Format Weak Topics & Scores
    weak_str_lines = []
    for wt in (weak_topics or []):
        topic_name = wt.get("topic", "General")
        score = wt.get("score_percentage", 0)
        status = wt.get("status", "Weak")
        weak_str_lines.append(f"- Topic: {topic_name} | Score: {score}% | Status: {status}")
    weak_str = "\n".join(weak_str_lines) if weak_str_lines else "None specifically below threshold."

    # 2. Format Multi-Signal Context Lines
    context_lines = []
    if context:
        if context.get("overall_quizzes"):
            oq = context["overall_quizzes"]
            context_lines.append(
                f"Overall Quiz Performance: {oq.get('total_attempts', 0)} attempts across {len(oq.get('subjects', {}))} subjects. "
                f"Average Score: {oq.get('average_score', 0)}%. Recent Trend: {oq.get('trend', 'neutral')}."
            )

        if context.get("subject_breakdown"):
            sb_items = [f"{s}: {data.get('avg_score', 0)}% ({data.get('attempts', 0)} attempts)" for s, data in context["subject_breakdown"].items()]
            context_lines.append(f"Subject Performance: {'; '.join(sb_items)}")

        if context.get("mistakes"):
            m_items = []
            for m in context["mistakes"][:6]:
                top = m.get("topic") or m.get("subject") or "General"
                q_text = (m.get("question_text") or "")[:70]
                m_items.append(f"[{top}] '{q_text}...' (Missed: {m.get('selected_answer', '')} | Correct: {m.get('correct_answer', '')})")
            context_lines.append(f"Recent Quiz Mistakes:\n  * " + "\n  * ".join(m_items))

        if context.get("upcoming_exams"):
            e_items = []
            for e in context["upcoming_exams"][:4]:
                days = e.get("days_left", "?")
                e_items.append(f"{e.get('subject')} Exam on {e.get('exam_date')} ({days} days remaining)")
            context_lines.append(f"Upcoming Exams: {'; '.join(e_items)}")

        if context.get("study_materials"):
            sm_items = [f"{m.get('subject')}: '{m.get('filename')}'" for m in context["study_materials"][:5]]
            context_lines.append(f"Available Uploaded Materials: {'; '.join(sm_items)}")

        if context.get("pyq_insights"):
            pyq_items = [f"{p.get('subject')}: Keywords [{', '.join(p.get('keywords', [])[:3])}]" for p in context["pyq_insights"][:3]]
            context_lines.append(f"PYQ Trends: {'; '.join(pyq_items)}")

        if context.get("study_plan_tasks"):
            sp_tasks = context["study_plan_tasks"]
            completed = [t for t in sp_tasks if t.get("completed")]
            pending = [t for t in sp_tasks if not t.get("completed")]
            context_lines.append(f"Study Plan Tasks Today: {len(completed)} Completed, {len(pending)} Pending.")
            if completed:
                c_str = "; ".join([f"{t.get('subject')}: {t.get('activity')} ({t.get('topic')})" for t in completed[:3]])
                context_lines.append(f"  * Completed Tasks: {c_str}")
            if pending:
                p_str = "; ".join([f"{t.get('subject')} ({t.get('duration_minutes', 30)}m): {t.get('activity')} ({t.get('topic')})" for t in pending[:3]])
                context_lines.append(f"  * Pending Tasks: {p_str}")

        if context.get("available_minutes"):
            context_lines.append(f"Student Available Study Time Today: {context['available_minutes']} minutes.")

    signals_str = "\n".join(context_lines) if context_lines else "Standard Quiz Performance Signals."

    prompt = f"""
You are an expert AI Academic Advisor for an engineering college student.
Analyze the student's actual performance signals, upcoming examinations, learning mistakes, and available materials to generate hyper-personalized study recommendations.

STUDENT'S PERFORMANCE & WEAK TOPICS:
{weak_str}

MULTI-SIGNAL ACADEMIC CONTEXT:
{signals_str}

CRITICAL RULES:
1. Base every recommendation STRICTLY on the provided data. NEVER fabricate subjects, scores, mistakes, or fake exam dates.
2. Prioritize upcoming examinations: If an exam is approaching soon (<= 7 days), prioritize it and explicitly state the days remaining and exact exam date.
3. Prioritize weak topics (<60%) and repeated mistakes: Explain WHY each topic is recommended (e.g., 'Scored 42% in recent quiz with 2 repeated mistakes').
4. Consider completed tasks: Clearly distinguish completed tasks from pending tasks. Do NOT re-recommend already completed planner tasks as pending work unless an imminent exam (<= 2 days) justifies further revision.
5. If all planner tasks are completed, congratulate the student and explain whether further practice is optional (if student is on track) or important (if an exam is near).
6. Provide actionable recommendations with realistic estimated study times (e.g. '30 mins', '45 mins', '60 mins') aligned with any available study time provided.
7. Return ONLY valid JSON as a list of recommendation objects matching the exact schema below. Do not include markdown code fences or conversational text.

REQUIRED JSON SCHEMA:
[
  {{
    "title": "Concise headline e.g. 'Urgent Exam Prep: Deep Learning CNNs'",
    "explanation": "Clear explanation linking their scores, mistakes, or upcoming exams to this need.",
    "subject": "Exact Subject Name from data",
    "topic": "Specific Topic Name",
    "score_percentage": 42.5,
    "priority": "High",
    "suggested_action": "Targeted next step e.g. 'Practice Remedial Quiz' or 'Revise Chapter 3 PDF'",
    "action_type": "practice_quiz" | "read_material" | "exam_prep" | "remedial_quiz" | "concept_review",
    "action_label": "Button label e.g. 'Practice Remedial Quiz'",
    "estimated_study_time": "45 mins",
    "reason": "Based on 42.5% score in recent AI quiz and approaching exam in 4 days."
  }}
]
"""

    try:
        genai_client = get_genai_client()
        response = genai_client.models.generate_content(
            model="gemini-3.5-flash-lite",
            contents=prompt
        )

        response_text = response.text.strip() if response and response.text else ""
        if response_text.startswith("```"):
            response_text = (
                response_text
                .replace("```json", "")
                .replace("```", "")
                .strip()
            )

        ai_recs = json.loads(response_text)
        if isinstance(ai_recs, list) and len(ai_recs) > 0:
            validated = []
            for item in ai_recs:
                if not isinstance(item, dict):
                    continue
                # Validate required fields
                title = item.get("title") or f"Revise {item.get('topic') or item.get('subject') or 'Key Concepts'}"
                subject = item.get("subject") or "General"
                topic = item.get("topic") or subject
                explanation = item.get("explanation") or item.get("recommendation") or f"Focus on {topic} to improve mastery."
                priority = item.get("priority") if item.get("priority") in ["High", "Medium", "Low"] else "Medium"
                action = item.get("suggested_action") or item.get("action_label") or "Review Material"
                time_est = item.get("estimated_study_time") or "45 mins"
                reason = item.get("reason") or f"Based on student performance in {subject}."
                score_pct = float(item.get("score_percentage", 50.0))

                validated.append({
                    "title": title,
                    "explanation": explanation,
                    "subject": subject,
                    "topic": topic,
                    "score_percentage": score_pct,
                    "priority": priority,
                    "suggested_action": action,
                    "action_type": item.get("action_type", "concept_review"),
                    "action_label": item.get("action_label", action),
                    "estimated_study_time": time_est,
                    "reason": reason,
                    "recommendation": explanation,  # Backward compatibility
                    "source": "gemini"
                })

            if validated:
                return validated

    except Exception as e:
        print(f"[WARN] Gemini AI recommendation generation fallback: {e}")

    # Deterministic rule-based fallback if Gemini is unreachable or returns malformed response
    return generate_deterministic_fallback(weak_topics, context)


def generate_deterministic_fallback(weak_topics, context=None):
    """
    Deterministic rule-based fallback that analyzes actual student data
    when the Gemini API is unreachable or returns invalid output.
    """
    fallback_recommendations = []

    # Check if there are upcoming exams to inject into priority
    exam_by_subj = {}
    if context and context.get("upcoming_exams"):
        for ex in context["upcoming_exams"]:
            s_norm = (ex.get("subject") or "").strip().lower()
            exam_by_subj[s_norm] = ex

    # Check study planner tasks: completed vs pending
    completed_topics = set()
    pending_tasks = []
    has_plan = bool(context and context.get("study_plan_tasks"))
    if has_plan:
        for pt in context["study_plan_tasks"]:
            t_norm = (pt.get("topic") or pt.get("subject") or "").strip().lower()
            s_norm = (pt.get("subject") or "").strip().lower()
            if pt.get("completed"):
                completed_topics.add(t_norm)
                completed_topics.add(s_norm)
            else:
                pending_tasks.append(pt)

    all_tasks_completed = has_plan and len(pending_tasks) == 0

    # If all planner tasks are completed, provide clear completion feedback and explain if extra practice is needed
    if all_tasks_completed:
        urgent_exam = next((ex for ex in (context.get("upcoming_exams") or []) if isinstance(ex.get("days_left"), int) and ex.get("days_left") <= 3), None)
        if urgent_exam:
            fallback_recommendations.append({
                "title": f"Daily Plan Complete — Optional Exam Prep: {urgent_exam.get('subject')}",
                "explanation": f"You have completed all scheduled tasks for today. Because your {urgent_exam.get('subject')} exam is in {urgent_exam.get('days_left')} day(s) ({urgent_exam.get('exam_date')}), optional formula revision or light practice drill is recommended.",
                "subject": urgent_exam.get("subject", "General"),
                "topic": f"{urgent_exam.get('subject')} Final Review",
                "score_percentage": 75.0,
                "priority": "Medium",
                "suggested_action": "Optional Formula Review",
                "action_type": "exam_prep",
                "action_label": "Optional Formula Review",
                "estimated_study_time": "30 mins",
                "reason": f"All daily planner tasks completed; optional revision due to exam in {urgent_exam.get('days_left')} day(s).",
                "recommendation": f"Optional formula review for {urgent_exam.get('subject')}.",
                "source": "deterministic_fallback"
            })
        else:
            fallback_recommendations.append({
                "title": "Daily Study Goals Completed",
                "explanation": "Great job! All scheduled study planner tasks for today have been completed. Further practice is optional; consider taking a break or doing light self-study.",
                "subject": "General",
                "topic": "Daily Completion",
                "score_percentage": 100.0,
                "priority": "Low",
                "suggested_action": "Rest or Optional Self-Study",
                "action_type": "concept_review",
                "action_label": "Optional Rest",
                "estimated_study_time": "15 mins",
                "reason": "All daily planner tasks have been successfully completed today.",
                "recommendation": "Daily tasks completed. Further practice is optional.",
                "source": "deterministic_fallback"
            })
        return fallback_recommendations

    # Process explicit weak topics first
    if weak_topics:
        for wt in weak_topics:
            subj = wt.get("subject") or wt.get("topic", "General")
            topic = wt.get("topic") or subj
            score = float(wt.get("score_percentage", 0.0))
            s_norm = subj.strip().lower()
            t_norm = topic.strip().lower()

            ex = exam_by_subj.get(s_norm)
            days = ex.get("days_left") if ex else None
            is_completed_today = (t_norm in completed_topics or s_norm in completed_topics)

            # Avoid re-recommending completed tasks without urgent justification (e.g. exam <= 2 days)
            if is_completed_today and (days is None or days > 2):
                priority = "Low"
                title = f"Task Completed: {topic} Consolidated"
                time_est = "20 mins"
                act = "Optional Deep Dive"
                act_type = "concept_review"
                reason = f"Today's scheduled task for {topic} has been completed. Further practice is optional."
                msg = f"You have already completed your scheduled study session for {topic} today."
            elif (days is not None and days <= 5) or score < 40.0:
                priority = "High"
                title = f"Urgent Revision: {topic}"
                time_est = "60 mins"
                act = "Practice Remedial Quiz"
                act_type = "remedial_quiz"
                reason = f"Score is {score}%" + (f" with an upcoming exam in {days} days ({ex.get('exam_date')})." if days is not None else " indicating high learning difficulty.")
                msg = f"Your current score in {topic} is {score}%. Immediately review core notes and complete remedial questions."
            elif score < 60.0:
                priority = "Medium"
                title = f"Concept Reinforcement: {topic}"
                time_est = "45 mins"
                act = "Revise Study Materials"
                act_type = "read_material"
                reason = f"Score is {score}% indicating emerging learning gaps."
                msg = f"Revise {topic} concepts in your uploaded materials and solve practice problems."
            else:
                priority = "Low"
                title = f"Maintain Mastery: {topic}"
                time_est = "30 mins"
                act = "Quick Review"
                act_type = "concept_review"
                reason = f"Consistent performance at {score}%."
                msg = f"Do a quick periodic review of {topic} to maintain retention."

            fallback_recommendations.append({
                "title": title,
                "explanation": msg,
                "subject": subj,
                "topic": topic,
                "score_percentage": score,
                "priority": priority,
                "suggested_action": act,
                "action_type": act_type,
                "action_label": act,
                "estimated_study_time": time_est,
                "reason": reason,
                "recommendation": msg,
                "source": "deterministic_fallback"
            })

    # If no weak topics were provided, check upcoming exams, pending tasks, or mistakes in context
    elif context:
        if pending_tasks:
            for pt in pending_tasks[:2]:
                subj = pt.get("subject", "General")
                fallback_recommendations.append({
                    "title": f"Pending Study Priority: {pt.get('activity', 'Review')}",
                    "explanation": f"Focus on pending study plan task: '{pt.get('topic', subj)}'. {pt.get('reason', '')}",
                    "subject": subj,
                    "topic": pt.get("topic", subj),
                    "score_percentage": 50.0,
                    "priority": pt.get("priority", "Medium"),
                    "suggested_action": pt.get("activity", "Study Task"),
                    "action_type": "read_material",
                    "action_label": "Start Task",
                    "estimated_study_time": f"{pt.get('duration_minutes', 30)} mins",
                    "reason": pt.get("reason", f"Scheduled pending task in today's study plan."),
                    "recommendation": f"Complete pending task: {pt.get('activity')} on {pt.get('topic')}.",
                    "source": "deterministic_fallback"
                })

        if context.get("upcoming_exams"):
            for ex in context["upcoming_exams"][:2]:
                subj = ex.get("subject", "General")
                days = ex.get("days_left", "?")
                fallback_recommendations.append({
                    "title": f"Upcoming Examination Prep: {subj}",
                    "explanation": f"Your {subj} exam is scheduled for {ex.get('exam_date')} ({days} days remaining). Begin targeted review.",
                    "subject": subj,
                    "topic": f"{subj} Exam Topics",
                    "score_percentage": 50.0,
                    "priority": "High" if (isinstance(days, int) and days <= 7) else "Medium",
                    "suggested_action": "Review Study Materials & Solve PYQs",
                    "action_type": "exam_prep",
                    "action_label": "Exam Prep",
                    "estimated_study_time": "60 mins",
                    "reason": f"Exam scheduled in {days} days on {ex.get('exam_date')}.",
                    "recommendation": f"Focus revision on {subj} exam syllabus.",
                    "source": "deterministic_fallback"
                })

        if not fallback_recommendations and context.get("mistakes"):
            m = context["mistakes"][0]
            subj = m.get("subject") or "General"
            top = m.get("topic") or subj
            fallback_recommendations.append({
                "title": f"Review Missed Quiz Concept: {top}",
                "explanation": f"You previously missed questions regarding {top}. Review the question explanations to address misconceptions.",
                "subject": subj,
                "topic": top,
                "score_percentage": 40.0,
                "priority": "Medium",
                "suggested_action": "Review Question Explanations",
                "action_type": "concept_review",
                "action_label": "Review Explanations",
                "estimated_study_time": "30 mins",
                "reason": f"Recorded incorrect response on '{m.get('question_text', '')[:50]}...'",
                "recommendation": f"Review misconceptions in {top}.",
                "source": "deterministic_fallback"
            })

    return fallback_recommendations