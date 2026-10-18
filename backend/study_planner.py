import json
from datetime import date, datetime
from typing import Optional, Dict, Any, List
from sqlalchemy.orm import Session

from backend.models import Student, Exam, QuizAttempt, PYQMaterial, StudyMaterial, QuestionResponse
from rag.pyq_analysis import analyze_pyq


def calculate_subject_priority(
    subject: str,
    exams_by_subject: dict,
    quizzes_by_subject: dict,
    pyqs_by_subject: dict,
    materials_by_subject: dict,
    mistakes_by_subject: dict,
    today: date
) -> dict:
    """
    Calculate understandable, rule-based priority signals for a subject.
    Never invents statistics; uses only actual records in the database.
    """
    norm = subject.strip().lower()

    # 1. Exam Urgency Signal
    exam = exams_by_subject.get(norm)
    exam_date_str = None
    days_remaining = None
    exam_score = 0.0

    if exam:
        exam_date_str = exam.exam_date.isoformat()
        days_remaining = (exam.exam_date - today).days
        if days_remaining <= 3:
            # Exam in 1-3 days (or overdue) -> HIGH
            exam_score = 100.0
        elif days_remaining <= 7:
            # Exam in 4-7 days -> MEDIUM
            exam_score = 65.0
        elif days_remaining <= 14:
            # Exam in 8-14 days -> NORMAL
            exam_score = 30.0
        else:
            exam_score = 15.0

    # 2. Performance / Quiz Signal
    quizzes = quizzes_by_subject.get(norm, [])
    attempts_count = len(quizzes)
    avg_score = None
    trend = "neutral"
    quiz_score = 0.0

    if attempts_count > 0:
        # Calculate actual average quiz score
        avg_score = round(
            sum(q.score_percentage for q in quizzes) / attempts_count, 1
        )

        # Performance trend if multiple attempts exist
        if attempts_count >= 2:
            sorted_quizzes = sorted(quizzes, key=lambda q: q.attempted_at or datetime.min)
            first_half_avg = sum(q.score_percentage for q in sorted_quizzes[:len(sorted_quizzes)//2]) / (len(sorted_quizzes)//2)
            second_half_avg = sum(q.score_percentage for q in sorted_quizzes[len(sorted_quizzes)//2:]) / (len(sorted_quizzes) - len(sorted_quizzes)//2)
            if second_half_avg > first_half_avg + 5:
                trend = "improving"
            elif second_half_avg < first_half_avg - 5:
                trend = "declining"

        # Explicit priority levels from requirements:
        # HIGH: Average below 40%
        # MEDIUM: Average from 40% to below 60%
        # NORMAL: Average 60% or above
        if avg_score < 40.0:
            quiz_score = 80.0
        elif avg_score < 60.0:
            quiz_score = 55.0
        elif avg_score < 75.0:
            quiz_score = 35.0
        else:
            quiz_score = 15.0

        if trend == "declining":
            quiz_score += 10.0
    else:
        # Unassessed baseline: Needs benchmark quiz
        quiz_score = 25.0

    # 3. PYQ Relevance Signal
    pyqs = pyqs_by_subject.get(norm, [])
    pyq_keywords = []
    pyq_score = 0.0

    if pyqs:
        pyq_score = 25.0
        # Combine extracted texts from up to 2 student PYQs for this subject
        combined_text = " ".join(
            (p.extracted_text or "") for p in pyqs[:2]
        ).strip()
        if combined_text:
            try:
                analysis = analyze_pyq(combined_text[:15000])
                top_kw = analysis.get("important_keywords", [])
                pyq_keywords = [item[0] for item in top_kw[:3]]
            except Exception:
                pyq_keywords = []

    # 4. Study Material Signal
    materials = materials_by_subject.get(norm, [])
    has_materials = len(materials) > 0
    # Bonus for having uploaded materials ready to study
    material_score = 25.0 if has_materials else 0.0

    # 5. Question-Level Mistakes Signal
    subj_mistakes = mistakes_by_subject.get(norm, [])
    mistake_count = len(subj_mistakes)
    mistake_score = 0.0
    if mistake_count > 0:
        # Scale score according to mistake frequency (up to 30 pts)
        mistake_score = min(30.0, mistake_count * 10.0)

    # 6. Composite Score Calculation
    # Exam has primary urgency, followed by quiz weakness, mistakes, materials ready, and PYQ frequency
    composite_score = (
        exam_score * 1.5 +
        quiz_score * 1.2 +
        mistake_score * 1.0 +
        material_score * 0.9 +
        pyq_score * 0.8
    )

    # 7. Priority Tier Designation strictly following user requirements:
    # - HIGH: Exam within 1–3 days OR Quiz average below 40% OR high repeated mistakes (>=3)
    # - MEDIUM: Exam within 4–7 days OR Quiz average 40% to below 60% OR has mistakes
    # - NORMAL: Exam >7 days OR Quiz average 60%+ OR unassessed baseline
    if (days_remaining is not None and days_remaining <= 3) or (avg_score is not None and avg_score < 40.0) or (mistake_count >= 3):
        priority_tier = "High"
    elif (days_remaining is not None and days_remaining <= 7) or (avg_score is not None and avg_score < 60.0) or (mistake_count > 0):
        priority_tier = "Medium"
    else:
        priority_tier = "Normal"

    return {
        "subject": subject,
        "composite_score": composite_score,
        "priority_tier": priority_tier,
        "exam": exam,
        "exam_date": exam_date_str,
        "days_remaining": days_remaining,
        "attempts_count": attempts_count,
        "avg_score": avg_score,
        "trend": trend,
        "pyq_keywords": pyq_keywords,
        "materials": materials,
        "has_materials": has_materials,
        "mistakes": subj_mistakes,
        "mistake_count": mistake_count,
    }


def generate_adaptive_study_plan(
    student_id: int,
    target_minutes: int,
    db: Session,
    today: date | None = None
) -> dict:
    """
    Generate an adaptive daily study plan strictly within the student's
    target daily minutes budget, personalized by exams, quiz weaknesses,
    study materials, and PYQ patterns.
    """
    if today is None:
        today = date.today()
    target_minutes = max(30, min(target_minutes or 120, 480))

    student = db.query(Student).filter(Student.id == student_id).first()
    if not student:
        raise ValueError("Student not found.")

    # 1. Fetch upcoming exams
    upcoming_exams = (
        db.query(Exam)
        .filter(Exam.student_id == student_id, Exam.exam_date >= today)
        .order_by(Exam.exam_date.asc())
        .all()
    )
    exams_by_subject = {}
    for exam in upcoming_exams:
        norm = exam.subject.strip().lower()
        if norm not in exams_by_subject:
            exams_by_subject[norm] = exam

    # 2. Fetch quiz attempts
    all_quizzes = (
        db.query(QuizAttempt)
        .filter(QuizAttempt.student_id == student_id)
        .all()
    )
    quizzes_by_subject = {}
    for q in all_quizzes:
        norm = (q.subject or "").strip().lower()
        quizzes_by_subject.setdefault(norm, []).append(q)

    # 3. Fetch PYQ materials
    all_pyqs = (
        db.query(PYQMaterial)
        .filter(PYQMaterial.student_id == student_id)
        .all()
    )
    pyqs_by_subject = {}
    for p in all_pyqs:
        norm = (p.subject or "").strip().lower()
        pyqs_by_subject.setdefault(norm, []).append(p)

    # 4. Fetch study materials (order by latest first by id)
    all_materials = (
        db.query(StudyMaterial)
        .filter(StudyMaterial.student_id == student_id)
        .order_by(StudyMaterial.id.desc())
        .all()
    )
    materials_by_subject = {}
    for m in all_materials:
        norm = (m.subject or "").strip().lower()
        materials_by_subject.setdefault(norm, []).append(m)

    # 4b. Fetch question-level mistakes (incorrect responses)
    all_mistakes = (
        db.query(QuestionResponse)
        .filter(QuestionResponse.student_id == student_id, QuestionResponse.is_correct == False)
        .all()
    )
    mistakes_by_subject = {}
    for m in all_mistakes:
        norm = (m.subject or m.topic or "").strip().lower()
        mistakes_by_subject.setdefault(norm, []).append(m)

    # 5. Candidate subject universe
    subject_map = {}
    # Subjects from student's profile
    for s in student.get_subjects():
        if s and s.strip():
            subject_map[s.strip().lower()] = s.strip()

    # Subjects with uploaded study materials
    for m in all_materials:
        if m.subject and m.subject.strip():
            subject_map.setdefault(m.subject.strip().lower(), m.subject.strip())

    # Subjects with exams
    for exam in upcoming_exams:
        if exam.subject and exam.subject.strip():
            subject_map.setdefault(exam.subject.strip().lower(), exam.subject.strip())

    # Subjects with quizzes
    for q in all_quizzes:
        if q.subject and q.subject.strip():
            subject_map.setdefault(q.subject.strip().lower(), q.subject.strip())

    # Subjects with mistakes
    for m in all_mistakes:
        if m.subject and m.subject.strip():
            subject_map.setdefault(m.subject.strip().lower(), m.subject.strip())

    candidate_subjects = list(subject_map.values())

    if not candidate_subjects:
        return {
            "plan_date": today.isoformat(),
            "target_minutes": target_minutes,
            "total_allocated_minutes": 0,
            "summary": "No subjects found in your profile or study materials. Add subjects in your profile to generate a plan.",
            "tasks": []
        }

    # 6. Score and rank subjects
    scored_subjects = []
    for subj in candidate_subjects:
        metrics = calculate_subject_priority(
            subj,
            exams_by_subject,
            quizzes_by_subject,
            pyqs_by_subject,
            materials_by_subject,
            mistakes_by_subject,
            today
        )
        scored_subjects.append(metrics)

    # Sort descending by composite score
    # Primary sort: composite_score desc. Tie-breaker: has_materials desc, then attempts_count desc
    scored_subjects.sort(
        key=lambda x: (x["composite_score"], 1 if x["has_materials"] else 0, x["attempts_count"]),
        reverse=True
    )

    # 7. Select subjects to include in today's plan
    # Rule: If multiple subjects have study materials or urgent needs, ensure broad coverage
    # Determine appropriate number of tasks and duration based on target_minutes:
    # 60m  -> 2 tasks (30m each) or (35m + 25m)
    # 90m  -> 2-3 tasks (45m+45m or 35m+30m+25m)
    # 120m -> 3-4 tasks (30m-45m each)
    # 180m -> 4-5 tasks (30m-45m each)

    # Filter out empty profile subjects if there are sufficient subjects with materials/exams/quizzes/mistakes
    active_subjects = [s for s in scored_subjects if s["has_materials"] or s["exam"] or s["attempts_count"] > 0 or s["mistake_count"] > 0]
    unstudied_subjects = [s for s in scored_subjects if not s["has_materials"] and not s["exam"] and s["attempts_count"] == 0 and s["mistake_count"] == 0]

    # Target number of tasks
    if target_minutes <= 60:
        desired_task_count = 2
    elif target_minutes <= 90:
        desired_task_count = 3 if len(active_subjects) >= 3 else 2
    elif target_minutes <= 120:
        desired_task_count = 4 if len(active_subjects) >= 4 else 3
    else:
        desired_task_count = min(5, max(3, len(active_subjects)))

    # Determine subjects/tasks to schedule:
    # If the student has an active subject with multiple materials (e.g. 2+ PDFs in GAN) and few overall active subjects (<=2),
    # prioritize distinct tasks across the uploaded materials of that active subject before filling with unstudied profile subjects.
    tasks_to_build = []  # list of tuples: (scored_subject_dict, material_object, duration_placeholder, activity_hint)

    if len(active_subjects) == 1 and len(active_subjects[0]["materials"]) >= 2 and target_minutes >= 60:
        # Schedule 2 tasks for this primary active subject using distinct PDFs
        primary = active_subjects[0]
        tasks_to_build.append((primary, primary["materials"][0], "primary_review"))
        tasks_to_build.append((primary, primary["materials"][1], "secondary_material"))

        # If desired_task_count >= 3 and there are unstudied profile subjects, add 1 unstudied subject for syllabus exploration
        if desired_task_count >= 3 and unstudied_subjects:
            tasks_to_build.append((unstudied_subjects[0], None, "benchmark"))
    else:
        # Distribute across distinct active subjects
        for s in active_subjects:
            mat = s["materials"][0] if s["materials"] else None
            tasks_to_build.append((s, mat, "standard"))
            if len(tasks_to_build) >= desired_task_count:
                break

        # If not enough active subjects to fill desired slots, include unstudied profile subjects
        if len(tasks_to_build) < desired_task_count:
            for s in unstudied_subjects:
                tasks_to_build.append((s, None, "benchmark"))
                if len(tasks_to_build) >= desired_task_count:
                    break

    # 8. Allocate Time Durations
    num_slots = max(1, len(tasks_to_build))
    base_duration = target_minutes // num_slots
    remainder = target_minutes % num_slots

    slot_durations = [base_duration] * num_slots
    for i in range(remainder):
        slot_durations[i % num_slots] += 1

    # Clamp slot durations to sensible 15m - 60m range
    # (If any slot > 60, re-adjust)
    tasks = []
    task_counter = 1

    def create_task_item(item, mat_obj, duration, task_index):
        subj = item["subject"]
        days = item["days_remaining"]
        avg = item["avg_score"]
        attempts = item["attempts_count"]
        trend = item["trend"]
        kw = item["pyq_keywords"]
        mat_filename = mat_obj.filename if mat_obj else None
        mistake_cnt = item.get("mistake_count", 0)
        mistake_objs = item.get("mistakes", [])
        mistake_topics = list({m.topic for m in mistake_objs if m.topic and m.topic.strip() and m.topic.lower() != subj.lower()})

        # Build activity, topic, and reason based on actual data
        if days is not None and days <= 3:
            activity = "Immediate Exam Drill & Formula Practice"
            topic = f"Exam Preparation: {mat_filename}" if mat_filename else f"Core Syllabus: {subj}"
            reason = f"Exam is approaching in {days} day{'s' if days != 1 else ''} ({item['exam_date']}). High priority review."
            if mistake_cnt > 0:
                reason += f" Includes review of {mistake_cnt} previously missed question(s)."
        elif mistake_cnt >= 2:
            activity = "Mistake Revision & Remediation"
            topic = f"Error Review: {', '.join(mistake_topics[:2])}" if mistake_topics else (f"Error Review: {mat_filename}" if mat_filename else f"Mistake Correction: {subj}")
            reason = f"Identified {mistake_cnt} incorrect question responses in recent quizzes. Targeted review recommended."
        elif avg is not None and avg < 40.0:
            activity = "Targeted Weak-Topic Revision & Notes"
            topic = f"Concept Reinforcement: {mat_filename}" if mat_filename else f"Foundational Review: {subj}"
            reason = f"Average quiz score is {avg}% across {attempts} attempt{'s' if attempts > 1 else ''}, indicating a weak subject requiring remediation."
        elif avg is not None and avg < 60.0:
            activity = "Review Mistakes & Concept Reinforcement"
            topic = f"Practice & Notes: {mat_filename}" if mat_filename else f"Syllabus Revision: {subj}"
            reason = (
                f"Average quiz score is {avg}% across {attempts} attempt{'s' if attempts > 1 else ''}. "
                + ("Performance has been declining recently; review previous errors." if trend == "declining" else "Review previous errors to improve retention.")
            )
        elif mistake_cnt == 1:
            activity = "Review Incorrect Quiz Questions"
            topic = f"Error Review: {mistake_topics[0]}" if mistake_topics else (f"Review Errors: {mat_filename}" if mat_filename else f"Error Review: {subj}")
            reason = f"1 question answered incorrectly in recent quiz. Review explanation and underlying concept."
        elif kw:
            activity = "Solve High-Frequency PYQ Questions"
            topic = f"PYQ Topics: {', '.join(k.title() for k in kw)}"
            reason = f"Important exam terms ({', '.join(kw)}) appeared repeatedly in uploaded PYQ papers."
        elif days is not None and days <= 7:
            activity = "Exam Practice & Rapid Revision"
            topic = f"Chapter Review: {mat_filename}" if mat_filename else f"Revision: {subj}"
            reason = f"Upcoming exam in {days} days ({item['exam_date']}). Consolidate review notes."
        elif attempts == 0:
            activity = "Benchmark Assessment (AI Quiz)"
            topic = f"Baseline Evaluation: {mat_filename}" if mat_filename else f"Core Syllabus: {subj}"
            reason = (
                f"No quiz attempts recorded yet. Take an initial benchmark quiz to evaluate readiness."
                if mat_filename else
                f"Enrolled in profile without quiz attempts or uploaded notes. Benchmark baseline knowledge."
            )
        elif avg is not None and avg >= 60.0:
            activity = "Advanced Concept Study & Practice"
            topic = f"Material Study: {mat_filename}" if mat_filename else f"Syllabus Mastery: {subj}"
            reason = (
                f"Good baseline ({avg}% over {attempts} attempt{'s' if attempts > 1 else ''}). "
                + ("Progress is improving; proceed with deeper practice." if trend == "improving" else "Maintain steady retention with topic practice.")
            )
        else:
            activity = "Concept Review & Self-Assessment"
            topic = f"Study Material: {mat_filename}" if mat_filename else f"Core Syllabus: {subj}"
            reason = "Scheduled revision to maintain steady academic pace."

        return {
            "id": f"task_{student_id}_{task_index}",
            "subject": subj,
            "topic": topic,
            "activity": activity,
            "reason": reason,
            "duration_minutes": duration,
            "priority": item["priority_tier"],
            "mistake_count": mistake_cnt,
            "completed": False,
            "exam_date": item["exam_date"],
            "days_remaining": days,
        }

    for idx, (item, mat_obj, hint) in enumerate(tasks_to_build):
        dur = slot_durations[idx]
        task = create_task_item(item, mat_obj, dur, task_counter)
        if hint == "secondary_material" and mat_obj:
            task["activity"] = "Deep-Dive Practice & Advanced Review"
            task["topic"] = f"Material Study: {mat_obj.filename}"
            task["reason"] = f"Extend subject mastery using second uploaded material '{mat_obj.filename}'."
        tasks.append(task)
        task_counter += 1

    total_allocated = sum(t["duration_minutes"] for t in tasks)

    # Build clear human-readable summary
    summary = (
        f"Optimized {total_allocated}-minute daily plan across {len(tasks)} tasks "
        f"prioritizing approaching exams, quiz weaknesses, and uploaded study materials."
    )

    return {
        "plan_date": today.isoformat(),
        "target_minutes": target_minutes,
        "total_allocated_minutes": total_allocated,
        "summary": summary,
        "tasks": tasks
    }


def update_study_plan_reactively(
    student_id: int,
    db: Session,
    trigger_event: str = "activity_update",
    target_minutes: Optional[int] = None
):
    """
    Feature 3: Automatically recalculates or updates the student's adaptive study plan
    whenever new quizzes, remedial sessions, exams, study materials, or PYQs are updated.
    Preserves completed tasks and the daily target budget, while re-evaluating pending tasks.
    """
    from backend.models import StudyPlan

    today = date.today()
    existing_plan = (
        db.query(StudyPlan)
        .filter(StudyPlan.student_id == student_id, StudyPlan.plan_date == today)
        .first()
    )

    if target_minutes is None:
        target_minutes = existing_plan.target_minutes if existing_plan else 120
    else:
        if existing_plan:
            existing_plan.target_minutes = target_minutes

    if not existing_plan:
        # Generate fresh plan based on latest signals
        new_plan_data = generate_adaptive_study_plan(
            student_id=student_id,
            target_minutes=target_minutes,
            db=db,
            today=today
        )
        plan_record = StudyPlan(
            student_id=student_id,
            plan_date=today,
            target_minutes=new_plan_data["target_minutes"],
            total_allocated_minutes=new_plan_data["total_allocated_minutes"],
            tasks=json.dumps(new_plan_data["tasks"]),
            created_at=datetime.now(),
            updated_at=datetime.now()
        )
        db.add(plan_record)
        db.commit()
        db.refresh(plan_record)
        return plan_record

    # If plan already exists today:
    existing_tasks = existing_plan.get_tasks() or []
    completed_tasks = [t for t in existing_tasks if t.get("completed") is True]
    completed_subjects = {t.get("subject", "").strip().lower() for t in completed_tasks}
    completed_duration = sum(t.get("duration_minutes", 0) for t in completed_tasks)

    # Remaining time budget for pending tasks
    remaining_minutes = max(0, target_minutes - completed_duration)

    if remaining_minutes <= 0:
        # Student already completed tasks reaching or exceeding target! Keep completed tasks.
        existing_plan.tasks = json.dumps(completed_tasks)
        existing_plan.total_allocated_minutes = completed_duration
        existing_plan.updated_at = datetime.now()
        db.commit()
        db.refresh(existing_plan)
        return existing_plan

    # Generate fresh prioritization candidate tasks for remaining time
    new_plan_data = generate_adaptive_study_plan(
        student_id=student_id,
        target_minutes=remaining_minutes,
        db=db,
        today=today
    )
    candidate_pending = new_plan_data.get("tasks", [])

    # Filter candidates to avoid duplicating subjects that are already completed
    filtered_pending = []
    seen_pending_subjects = set()
    for task in candidate_pending:
        s_norm = task.get("subject", "").strip().lower()
        # Avoid duplicate of already completed subject if other subjects exist
        if s_norm in completed_subjects and len(candidate_pending) > len(completed_tasks):
            continue
        if s_norm in seen_pending_subjects:
            continue
        seen_pending_subjects.add(s_norm)
        filtered_pending.append(task)

    # If all candidate tasks were filtered out, allow non-completed candidate tasks
    if not filtered_pending:
        for task in candidate_pending:
            if not task.get("completed"):
                filtered_pending.append(task)

    # Rebalance durations of pending tasks so total_allocated does not exceed target_minutes
    if filtered_pending:
        slot_cnt = len(filtered_pending)
        base_dur = remaining_minutes // slot_cnt
        remainder = remaining_minutes % slot_cnt
        for idx, pt in enumerate(filtered_pending):
            dur = max(15, base_dur + (1 if idx < remainder else 0))
            pt["duration_minutes"] = dur

    # Re-index pending tasks cleanly following completed tasks
    merged_tasks = list(completed_tasks)
    start_idx = len(merged_tasks) + 1
    for pt in filtered_pending:
        pt["id"] = f"task_{student_id}_{start_idx}"
        pt["completed"] = False
        merged_tasks.append(pt)
        start_idx += 1

    total_allocated = sum(t.get("duration_minutes", 0) for t in merged_tasks)

    existing_plan.tasks = json.dumps(merged_tasks)
    existing_plan.total_allocated_minutes = total_allocated
    existing_plan.updated_at = datetime.now()
    db.commit()
    db.refresh(existing_plan)
    return existing_plan



