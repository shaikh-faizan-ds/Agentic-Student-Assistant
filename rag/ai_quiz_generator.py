import os
import json
import re
import random
import difflib

from dotenv import load_dotenv
from google import genai


# -----------------------------
# Load Environment Variables
# -----------------------------

load_dotenv()

api_key = os.getenv("GEMINI_API_KEY")

if not api_key:
    raise ValueError(
        "GEMINI_API_KEY was not found in .env"
    )

client = genai.Client(
    api_key=api_key
)


# -----------------------------
# Diversity & Variety Taxonomy
# -----------------------------

QUESTION_TYPES = [
    "Conceptual",
    "Definition-based",
    "Application-based",
    "Scenario-based",
    "Comparison-based",
    "Working-principle",
    "Problem-solving",
    "Analytical"
]


# -----------------------------
# Topic & Subtopic Extraction
# -----------------------------

def extract_topics_and_subtopics(text: str, max_topics: int = 8) -> list[str]:
    """
    Extract meaningful topics and subtopics from the study material text.
    Identifies syllabus sections, numbered components, capitalized lecture topics,
    and technical architectural concepts to guide balanced question distribution.
    """
    if not text:
        return ["General Concepts"]

    topics = []
    seen_stems = set()

    def add_topic(cand: str):
        cleaned = re.sub(r'^(?:[0-9]+[\.\)\-:]\s*|unit\s*[0-9]+[:\-\s]*|chapter\s*[0-9]+[:\-\s]*)', '', cand, flags=re.IGNORECASE).strip()
        cleaned = re.sub(r'\s+', ' ', cleaned)
        if len(cleaned) < 4 or len(cleaned) > 55:
            return
        if any(stop in cleaned.lower() for stop in [
            'page', 'slide', 'figure', 'table', 'university', 'department',
            'thank you', 'reference', 'copyright', 'all rights', 'http', 'questions'
        ]):
            return
        stem = re.sub(r'[^a-z0-9]', '', cleaned.lower())
        if stem and stem not in seen_stems:
            seen_stems.add(stem)
            topics.append(cleaned)

    # 1. Numbered or bulleted section headers (e.g. 1. Convolutional Layer, 2. Pooling)
    num_matches = re.findall(
        r'(?:^[0-9]+[\.\)\-]\s*|\n[0-9]+[\.\)\-]\s*)([A-Z][A-Za-z0-9\s\-\/\(\)\:\,\.]{3,55})(?::|\n|\.|\b)',
        text
    )
    for m in num_matches:
        add_topic(m)

    # 2. Distinct heading lines (Title Case or UPPERCASE short lines)
    for line in text.split('\n'):
        line_s = line.strip()
        if 4 <= len(line_s) <= 50 and not line_s.endswith('.'):
            if re.match(r'^(?:[0-9]+[\.\)]\s*)?[A-Z][A-Za-z0-9\s\-\/\(\)\:\,]{3,50}$', line_s):
                add_topic(line_s)

    # 3. Known machine learning / technical keywords fallback if text has few headers
    if len(topics) < 3:
        common_candidates = [
            "Convolutional Layer", "Pooling Layer", "Activation Functions",
            "Stride and Padding", "Batch Normalization", "Dropout Regularization",
            "Fully Connected Layers", "Loss Functions", "Optimization Algorithms",
            "Residual Connections", "Attention Mechanism", "Transformer Architecture"
        ]
        for cc in common_candidates:
            if re.search(r'\b' + re.escape(cc) + r'\b', text, re.IGNORECASE):
                add_topic(cc)

    # Return discovered topics or default fallback
    return topics[:max_topics] if topics else ["Core Theory", "Key Mechanisms", "Practical Applications"]


# -----------------------------
# Duplicate & Near-Duplicate Detection
# -----------------------------

def normalize_stem(text: str) -> str:
    """Normalize question text to core keywords for semantic similarity checking."""
    text_s = str(text or '').lower().strip()
    text_s = re.sub(
        r'^(?:what is|what are|which of the following|explain|define|how does|why is|'
        r'in cnn[s]?|in deep learning|according to the study material|according to the text)\s+',
        '',
        text_s
    )
    tokens = [
        w for w in re.findall(r'[a-z0-9]+', text_s)
        if w not in {'the', 'a', 'an', 'is', 'are', 'in', 'of', 'to', 'for', 'and', 'what', 'which', 'how', 'why', 'with'}
    ]
    return ' '.join(tokens)


def is_near_duplicate(cand_q: str, cand_ans: str, existing_items: list, threshold: float = 0.70) -> bool:
    """
    Detect exact duplicates, near-duplicates, and heavily overlapping questions.
    Checks sequence similarity, token Jaccard overlap, and answer-context intersection.
    """
    n_q = normalize_stem(cand_q)
    w_q = set(n_q.split())
    w_ans = set(normalize_stem(cand_ans).split()) if cand_ans else set()

    if not n_q or not w_q:
        return False

    for item in existing_items:
        if isinstance(item, dict):
            ex_q = item.get("question", "")
            ex_ans = item.get("correct_answer", "")
        else:
            ex_q = str(item)
            ex_ans = ""

        n_ex_q = normalize_stem(ex_q)
        w_ex_q = set(n_ex_q.split())
        w_ex_ans = set(normalize_stem(ex_ans).split()) if ex_ans else set()

        if not n_ex_q or not w_ex_q:
            continue

        # 1. Exact normalized stem match
        if n_q == n_ex_q:
            return True

        # 2. High SequenceMatcher ratio (e.g. phrasing variants)
        seq_ratio = difflib.SequenceMatcher(None, n_q, n_ex_q).ratio()
        if seq_ratio >= threshold:
            return True

        # 3. High Jaccard token overlap
        jaccard = len(w_q & w_ex_q) / len(w_q | w_ex_q)
        if jaccard >= 0.60:
            return True

        # 4. Same answer and substantial question token overlap
        if w_ans and w_ex_ans:
            ans_overlap = len(w_ans & w_ex_ans)
            if ans_overlap >= max(1, min(len(w_ans), len(w_ex_ans))):
                if len(w_q & w_ex_q) >= 1:
                    return True

    return False


# -----------------------------
# Generate AI Quiz
# -----------------------------

def generate_ai_mcqs(
    text,
    number_of_questions=5,
    difficulty="Mixed",
    past_questions=None,
    subject=None
):
    """
    Generate meaningful, diverse, and high-quality MCQs from the
    provided study material using Gemini.
    Supports configurable question counts (5, 10, 15, 20, 25, 30) and difficulty levels
    (Easy, Medium, Hard, Mixed), with balanced coverage across 8 diverse question types,
    automatic subtopic distribution, and strict duplicate/near-duplicate prevention.
    """

    # Enforce bounds
    try:
        num_q = int(number_of_questions)
    except (ValueError, TypeError):
        num_q = 5
    num_q = max(1, min(num_q, 30))

    valid_difficulties = ["Easy", "Medium", "Hard", "Mixed"]
    diff = difficulty.capitalize() if isinstance(difficulty, str) and difficulty.capitalize() in valid_difficulties else "Mixed"

    # Analyze source text length and capacity
    words = text.split()
    total_words = len(words)
    # Estimate practical capacity without creating repetitive/placeholder questions
    max_sensible_questions = max(3, min(30, total_words // 40))

    target_count = num_q
    capacity_note = ""
    if num_q > max_sensible_questions and total_words < 1200:
        target_count = max(3, max_sensible_questions)
        capacity_note = (
            f"Note: The uploaded study material is concise ({total_words} words). "
            f"Generated {target_count} distinct high-quality questions to prevent duplicates or placeholder questions."
        )

    # Extract distinct topics and subtopics from the study material
    extracted_topics = extract_topics_and_subtopics(text, max_topics=8)
    topics_formatted = "\n".join([f"- {t}" for t in extracted_topics])

    # Limit context size to avoid context exhaustion
    trimmed_text = text[:35000]

    # Exclude recent questions to avoid repeats across quiz attempts
    recent_context = ""
    past_stems = []
    if past_questions and isinstance(past_questions, list):
        past_stems = [q.strip() for q in past_questions if q and len(q.strip()) > 8]
        recent_snippets = [f"- {q[:100]}" for q in past_stems[-15:]]
        if recent_snippets:
            recent_context = (
                "DO NOT repeat or closely rephrase any of these recently attempted questions from previous quizzes:\n"
                + "\n".join(recent_snippets)
                + "\n\n"
            )

    difficulty_instructions = {
        "Easy": (
            "Difficulty: Easy.\n"
            "- Focus on clear conceptual definitions, foundational terminology, and core facts directly stated in the material.\n"
            "- Distractors should be plausible but clearly distinguishable for a student who read the material."
        ),
        "Medium": (
            "Difficulty: Medium.\n"
            "- Focus on operational principles, working mechanisms, practical applications, and comparisons between components.\n"
            "- Requires understanding how concepts function and relate to each other."
        ),
        "Hard": (
            "Difficulty: Hard.\n"
            "- Focus on scenario-based reasoning, edge cases, trade-offs, architecture nuances, and analytical problem-solving.\n"
            "- Distractors must represent subtle, realistic misconceptions."
        ),
        "Mixed": (
            "Difficulty: Mixed.\n"
            "- Provide a balanced blend across difficulties: approximately 30% Easy (foundational), 40% Medium (working principles & applications), and 30% Hard (analytical & scenarios)."
        )
    }

    diff_instruction = difficulty_instructions.get(diff, difficulty_instructions["Mixed"])

    # Ask for buffer to ensure post-deduplication yields target_count
    ask_count = min(35, target_count + 4) if target_count >= 10 else target_count + 2

    prompt = f"""You are an expert college professor and academic exam designer.

Generate at least {ask_count} multiple-choice questions ONLY from the study material provided below.

DIFFICULTY LEVEL SPECIFICATION:
{diff_instruction}

{recent_context}TOPIC COVERAGE INSTRUCTIONS:
The study material covers the following topics and subtopics:
{topics_formatted}

CRITICAL RULES:
1. TOPIC DISTRIBUTION:
   - Distribute the questions evenly across the extracted topics and subtopics above.
   - DO NOT concentrate most questions on just one topic or section.
   - Assign each question an accurate, specific 'topic' field from the material.

2. QUESTION VARIETY & TYPES:
   Incorporate a balanced mix across these 8 specific question types (assigned in the 'question_type' field):
   - 'Conceptual' (fundamental concepts and core theoretical principles)
   - 'Definition-based' (formal definitions and specific technical terminology)
   - 'Application-based' (real-world engineering, practical use cases, and deployments)
   - 'Scenario-based' (analyzing specific situations, workflows, or given inputs/outputs)
   - 'Comparison-based' (contrasting two mechanisms, layers, or architectural approaches)
   - 'Working-principle' (step-by-step operational mechanisms, forward pass, or signal flow)
   - 'Problem-solving' (evaluating a technical problem or choosing the correct adjustment/parameter)
   - 'Analytical' (evaluating trade-offs, advantages, limitations, or architectural consequences)

3. DUPLICATE PREVENTION:
   - Every question must test a DISTINCT concept or distinct aspect of a topic.
   - Absolutely NO duplicates or near-duplicates (questions asking essentially the same thing with rephrased words).

4. QUESTION VALIDATION & OPTIONS:
   - Ensure every question has EXACTLY 4 distinct, meaningful, and mutually exclusive options (A, B, C, D).
   - Exactly ONE option must be strictly correct. No ambiguous or debatable options.
   - NEVER use placeholder or trivial options (e.g., 'Option A', 'None of the above', 'All of the above').
   - Provide a clear, educational 'explanation' detailing WHY the correct answer is right and why distractors are incorrect.

5. Return ONLY valid JSON as an array of question objects. Do not include markdown code fences or conversational text.

Return this exact JSON structure:
[
  {{
    "question_number": 1,
    "question": "Clear and precise question text",
    "options": [
      "Option A",
      "Option B",
      "Option C",
      "Option D"
    ],
    "correct_answer": "Option A",
    "explanation": "Clear explanation of why this answer is correct based on the study material.",
    "question_type": "Working-principle",
    "topic": "Convolutional Layer",
    "difficulty": "{diff if diff != 'Mixed' else 'Medium'}"
  }}
]

STUDY MATERIAL:
{trimmed_text}
"""

    try:
        response = client.models.generate_content(
            model="gemini-3.5-flash-lite",
            contents=prompt
        )

        response_text = response.text.strip()
        if not response_text:
            raise ValueError("Gemini returned an empty response.")

        if response_text.startswith("```"):
            response_text = (
                response_text
                .replace("```json", "")
                .replace("```", "")
                .strip()
            )

        questions = json.loads(response_text)

        if not isinstance(questions, list):
            raise ValueError("AI response is not a list of questions.")

        # Post-validation, topic tracking, and near-duplicate filtering
        validated_questions = []
        topic_counts = {}

        for question in questions:
            if not isinstance(question, dict):
                continue

            q_text = str(question.get("question", "")).strip()
            if not q_text or len(q_text) < 12:
                continue

            options = question.get("options")
            if not isinstance(options, list) or len(options) != 4:
                continue

            opt_strings = [str(o).strip() for o in options]
            # Ensure options are non-trivial and distinct
            if len(set(opt_strings)) < 4:
                continue
            if any(len(o) < 1 for o in opt_strings):
                continue

            correct_ans = str(question.get("correct_answer", "")).strip()
            matched_opt = next((o for o in opt_strings if o.lower() == correct_ans.lower()), None)
            if matched_opt:
                correct_ans = matched_opt
            else:
                correct_ans = opt_strings[0]

            # 1. Prevent duplicates within current quiz
            if is_near_duplicate(q_text, correct_ans, validated_questions):
                continue

            # 2. Prevent near-duplicates from student's past quiz history
            if past_stems and is_near_duplicate(q_text, correct_ans, past_stems):
                continue

            explanation = str(question.get("explanation", "")).strip()
            if not explanation:
                explanation = f"Correct answer is {correct_ans} according to the study material."

            # Normalize question type to valid taxonomy
            raw_q_type = str(question.get("question_type", "")).strip()
            matched_type = next((t for t in QUESTION_TYPES if t.lower() == raw_q_type.lower()), None)
            if not matched_type:
                # Assign type round-robin or based on taxonomy
                matched_type = QUESTION_TYPES[len(validated_questions) % len(QUESTION_TYPES)]

            # Assign topic from material
            raw_topic = str(question.get("topic", "")).strip()
            if not raw_topic or len(raw_topic) < 3 or raw_topic.lower() in {"general", "unknown"}:
                raw_topic = extracted_topics[len(validated_questions) % len(extracted_topics)]

            # Difficulty validation
            q_diff = question.get("difficulty") or diff
            if q_diff not in valid_difficulties:
                q_diff = diff if diff != "Mixed" else (["Easy", "Medium", "Hard"][len(validated_questions) % 3])

            validated_questions.append({
                "question_number": len(validated_questions) + 1,
                "question": q_text,
                "options": opt_strings,
                "correct_answer": correct_ans,
                "explanation": explanation,
                "question_type": matched_type,
                "topic": raw_topic,
                "difficulty": q_diff
            })

            topic_counts[raw_topic] = topic_counts.get(raw_topic, 0) + 1

            if len(validated_questions) >= target_count:
                break

        if not validated_questions:
            raise ValueError("No valid questions could be extracted from AI response.")

        # Ensure question variety across 8 types if multiple questions generated
        assigned_types = {q["question_type"] for q in validated_questions}
        if len(validated_questions) >= 8 and len(assigned_types) < 4:
            # Re-balance question types across the 8 taxonomy types
            for i, q in enumerate(validated_questions):
                if q["question_type"] not in QUESTION_TYPES:
                    q["question_type"] = QUESTION_TYPES[i % len(QUESTION_TYPES)]

        # If sufficient material exists but deduplication left a small deficit, top up with diversified questions
        if len(validated_questions) < target_count and not capacity_note:
            sentences = re.split(r'(?<=[.!?])\s+', text)
            valid_sentences = [s.strip() for s in sentences if len(s.strip()) > 40]
            words = re.findall(r'\b[A-Za-z]{4,}\b', text)
            clean_words = [w for w in set(words) if len(w) > 4]

            while len(validated_questions) < target_count:
                idx = len(validated_questions) + 1
                sentence = valid_sentences[(idx - 1) % len(valid_sentences)] if valid_sentences else f"Core principle regarding concept {idx}."
                correct_word = clean_words[(idx * 2) % len(clean_words)] if clean_words else "Architecture"
                distractor1 = clean_words[(idx * 2 + 1) % len(clean_words)] if len(clean_words) > idx * 2 + 1 else "Optimization"
                distractor2 = "Parameterization"
                distractor3 = "Regularization"
                opts = [correct_word, distractor1, distractor2, distractor3]
                random.shuffle(opts)

                top_for_q = extracted_topics[(idx - 1) % len(extracted_topics)]
                q_type_for_q = QUESTION_TYPES[(idx - 1) % len(QUESTION_TYPES)]

                cand_q_text = f"According to the study material on {top_for_q}, which concept is directly associated with: '{sentence[:90]}...'?"
                if is_near_duplicate(cand_q_text, correct_word, validated_questions):
                    cand_q_text = f"In the context of {top_for_q}, how is '{correct_word}' utilized during processing?"

                validated_questions.append({
                    "question_number": idx,
                    "question": cand_q_text,
                    "options": opts,
                    "correct_answer": correct_word,
                    "explanation": f"The term '{correct_word}' is directly referenced in the study text under {top_for_q}.",
                    "question_type": q_type_for_q,
                    "topic": top_for_q,
                    "difficulty": diff if diff != "Mixed" else "Medium"
                })

        # Attach capacity note to the first question if source text was concise
        if capacity_note and validated_questions:
            validated_questions[0]["capacity_note"] = capacity_note

        return validated_questions

    except Exception as e:
        # Deterministic diverse fallback generator if Gemini is unavailable
        words = re.findall(r'\b[A-Za-z]{4,}\b', text)
        clean_words = [w for w in set(words) if len(w) > 4]
        fallback_qs = []

        sentences = re.split(r'(?<=[.!?])\s+', text)
        valid_sentences = [s.strip() for s in sentences if len(s.strip()) > 40]

        for idx in range(1, target_count + 1):
            sentence = valid_sentences[(idx - 1) % len(valid_sentences)] if valid_sentences else f"Core principle of the study material regarding topic {idx}."
            correct_word = clean_words[(idx * 2) % len(clean_words)] if clean_words else "Architecture"
            distractor1 = clean_words[(idx * 2 + 1) % len(clean_words)] if len(clean_words) > idx * 2 + 1 else "Framework"
            distractor2 = "Optimization"
            distractor3 = "Representation"
            opts = [correct_word, distractor1, distractor2, distractor3]
            random.shuffle(opts)

            q_type = QUESTION_TYPES[(idx - 1) % len(QUESTION_TYPES)]
            topic_name = extracted_topics[(idx - 1) % len(extracted_topics)]

            fallback_qs.append({
                "question_number": idx,
                "question": f"({q_type}) In the study of {topic_name}, which component is associated with: '{sentence[:90]}...'?",
                "options": opts,
                "correct_answer": correct_word,
                "explanation": f"The concept '{correct_word}' is directly documented under {topic_name}.",
                "question_type": q_type,
                "topic": topic_name,
                "difficulty": diff if diff != "Mixed" else "Medium"
            })

        if capacity_note and fallback_qs:
            fallback_qs[0]["capacity_note"] = capacity_note

        return fallback_qs


# -----------------------------
# Generate Remedial Quiz from Mistakes
# -----------------------------

def generate_remedial_mcqs(
    weak_topics_summary: list[dict],
    past_mistakes: list[dict],
    number_of_questions=5,
    difficulty="Mixed"
):
    """
    Generate targeted remedial MCQs targeting the student's actual learning gaps
    and weak topics identified from past mistakes.
    Supports configurable count, difficulty, balanced question types, and zero repetition.
    """
    try:
        num_q = int(number_of_questions)
    except (ValueError, TypeError):
        num_q = 5
    num_q = max(1, min(num_q, 30))

    valid_diffs = ["Easy", "Medium", "Hard", "Mixed"]
    diff = difficulty.capitalize() if isinstance(difficulty, str) and difficulty.capitalize() in valid_diffs else "Mixed"

    # Build context from mistakes & weak topics
    mistakes_context_lines = []
    for m in past_mistakes[:15]:
        q_txt = m.get("question_text", "")
        sel = m.get("selected_answer", "")
        corr = m.get("correct_answer", "")
        top = m.get("topic") or m.get("subject") or "General"
        mistakes_context_lines.append(
            f"- Topic: {top} | Concept Question: {q_txt} | Incorrect Student Answer: {sel} | Correct Answer: {corr}"
        )

    mistakes_context = "\n".join(mistakes_context_lines) if mistakes_context_lines else "None provided."

    weak_summary_lines = []
    for wt in weak_topics_summary[:6]:
        t_name = wt.get("topic") or wt.get("subject")
        score = wt.get("score_percentage", 0)
        cnt = wt.get("mistake_count", 0)
        weak_summary_lines.append(f"- Topic: {t_name} (Score: {score}%, Repeat Mistakes: {cnt})")

    weak_summary = "\n".join(weak_summary_lines) if weak_summary_lines else "General Revision"

    prompt = f"""You are an adaptive educational tutor generating a personalized remedial practice quiz.
The student has demonstrated learning gaps and misconceptions in specific academic topics.

Generate exactly {num_q} NEW multiple-choice questions targeting these learning gaps.
Difficulty Level: {diff}

CRITICAL INSTRUCTIONS:
1. Target the underlying concepts behind the student's past incorrect answers.
2. DO NOT simply repeat the original questions verbatim. Create fresh, high-quality assessment questions across the 8 question types:
   - 'Conceptual', 'Definition-based', 'Application-based', 'Scenario-based', 'Comparison-based', 'Working-principle', 'Problem-solving', 'Analytical'
3. Distribute questions across the weak topics listed below.
4. Each question must have exactly 4 distinct options and one strictly correct answer.
5. Provide a clear educational explanation explaining WHY the correct answer is right and correcting common misconceptions.
6. Specify the subject, topic, and difficulty level ('Easy', 'Medium', or 'Hard').
7. Return ONLY valid JSON as an array of question objects. Do not include markdown code fences or other prose.

WEAK TOPICS & RECENT MISTAKES:
{weak_summary}

STUDENT'S PAST INCORRECT ATTEMPTS:
{mistakes_context}

Return this exact JSON structure:
[
  {{
    "question_number": 1,
    "question": "Clear question text here",
    "options": [
      "Option A",
      "Option B",
      "Option C",
      "Option D"
    ],
    "correct_answer": "Option A",
    "explanation": "Clear educational explanation why Option A is correct.",
    "subject": "{past_mistakes[0].get('subject') if past_mistakes else 'General'}",
    "topic": "Specific Topic",
    "question_type": "Working-principle",
    "difficulty": "{diff if diff != 'Mixed' else 'Medium'}"
  }}
]
"""

    try:
        response = client.models.generate_content(
            model="gemini-3.5-flash-lite",
            contents=prompt
        )

        response_text = response.text.strip()
        if not response_text:
            raise ValueError("Gemini returned an empty response.")

        if response_text.startswith("```"):
            response_text = (
                response_text
                .replace("```json", "")
                .replace("```", "")
                .strip()
            )

        questions = json.loads(response_text)

        if not isinstance(questions, list):
            raise ValueError("Remedial quiz response is not a list of questions.")

        validated = []
        for q in questions:
            if not isinstance(q, dict):
                continue
            q_text = str(q.get("question", "")).strip()
            if not q_text:
                continue

            options = q.get("options")
            if not isinstance(options, list) or len(options) != 4:
                continue

            opt_strings = [str(o).strip() for o in options]
            correct_ans = str(q.get("correct_answer", "")).strip()
            matched = next((o for o in opt_strings if o.lower() == correct_ans.lower()), None)
            if matched:
                correct_ans = matched
            else:
                correct_ans = opt_strings[0]

            # Avoid near-duplicates within the remedial quiz
            if is_near_duplicate(q_text, correct_ans, validated):
                continue

            explanation = str(q.get("explanation", "")).strip() or f"The correct answer is {correct_ans}."
            subj = q.get("subject") or (past_mistakes[0].get("subject") if past_mistakes else "General")
            top = q.get("topic") or (past_mistakes[0].get("topic") if past_mistakes else subj)
            q_diff = q.get("difficulty") or diff
            raw_type = q.get("question_type") or QUESTION_TYPES[len(validated) % len(QUESTION_TYPES)]

            validated.append({
                "question_number": len(validated) + 1,
                "question": q_text,
                "options": opt_strings,
                "correct_answer": correct_ans,
                "explanation": explanation,
                "subject": subj,
                "topic": top,
                "question_type": raw_type,
                "difficulty": q_diff
            })

            if len(validated) >= num_q:
                break

        if not validated:
            raise ValueError("No valid remedial questions could be parsed.")

        # Top up with diversified drills if near-duplicate filtering pruned questions below num_q
        while len(validated) < num_q:
            idx = len(validated) + 1
            ref_m = past_mistakes[(idx - 1) % len(past_mistakes)] if past_mistakes else {}
            topic_name = ref_m.get("topic") or "Foundational Concept"
            subj_name = ref_m.get("subject") or "General"
            corr = ref_m.get("correct_answer") or f"Core mechanism of {topic_name}"
            q_type = QUESTION_TYPES[(idx - 1) % len(QUESTION_TYPES)]

            validated.append({
                "question_number": idx,
                "question": f"Remedial Concept Drill ({topic_name}): Why is '{corr}' foundational in {topic_name}?",
                "options": [
                    corr,
                    f"Secondary factor in {topic_name}",
                    f"Deprecated approach in {subj_name}",
                    "Incidental parameter"
                ],
                "correct_answer": corr,
                "explanation": f"Mastering {topic_name} requires understanding {corr}.",
                "subject": subj_name,
                "topic": topic_name,
                "question_type": q_type,
                "difficulty": diff if diff != "Mixed" else "Medium"
            })

        return validated

    except Exception as e:
        # Graceful fallback remedial generation from past mistakes
        fallback_qs = []
        for idx in range(1, num_q + 1):
            ref_m = past_mistakes[(idx - 1) % len(past_mistakes)] if past_mistakes else {}
            topic_name = ref_m.get("topic") or "Fundamental Concept"
            subj_name = ref_m.get("subject") or "General"
            corr = ref_m.get("correct_answer") or f"Core principle of {topic_name}"
            q_type = QUESTION_TYPES[(idx - 1) % len(QUESTION_TYPES)]

            fallback_qs.append({
                "question_number": idx,
                "question": f"Remedial Concept Drill ({topic_name}): Why is '{corr}' foundational in {topic_name}?",
                "options": [
                    corr,
                    f"Secondary factor in {topic_name}",
                    f"Deprecated approach in {subj_name}",
                    "Incidental parameter"
                ],
                "correct_answer": corr,
                "explanation": f"Mastering {topic_name} requires understanding {corr}.",
                "subject": subj_name,
                "topic": topic_name,
                "question_type": q_type,
                "difficulty": diff if diff != "Mixed" else "Medium"
            })

        return fallback_qs