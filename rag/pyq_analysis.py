import re
from collections import Counter


def extract_questions(text):
    """
    Extract questions from PYQ text.

    Supports:
    1. Numbered questions:
       1. What is CNN?
       2. Explain pooling.

       Q1. What is CNN?
       Q2. Explain pooling.

    2. Unnumbered questions:
       What is CNN?
       Explain pooling.
       What are the different types of pooling?
    """

    if not text or not text.strip():
        return []

    text = text.replace("\r\n", "\n").replace("\r", "\n")

    questions = []

    # ------------------------------------------------------------
    # First try numbered questions
    # ------------------------------------------------------------

    numbered_pattern = (
        r"(?:^|\n)\s*"
        r"(?:Q(?:uestion)?\s*)?"
        r"(\d+)"
        r"[.)]\s*"
        r"(.+?)"
        r"(?=\n\s*(?:Q(?:uestion)?\s*)?\d+[.)]\s*|\Z)"
    )

    numbered_matches = re.findall(
        numbered_pattern,
        text,
        re.DOTALL | re.IGNORECASE
    )

    for number, question in numbered_matches:
        question = " ".join(question.split()).strip()

        if len(question) > 10:
            questions.append({
                "question_number": int(number),
                "question": question
            })

    # ------------------------------------------------------------
    # If numbered questions were found, use them
    # ------------------------------------------------------------

    if questions:
        return questions

    # ------------------------------------------------------------
    # Otherwise handle unnumbered questions
    # ------------------------------------------------------------

    lines = [
        line.strip()
        for line in text.split("\n")
        if line.strip()
    ]

    question_number = 1

    current_question = ""

    for line in lines:

        # Remove common bullets
        line = re.sub(
            r"^[•●▪◦\-]+\s*",
            "",
            line
        ).strip()

        if not line:
            continue

        # Detect lines that look like questions
        looks_like_question = (
            line.endswith("?")
            or re.match(
                r"^(what|why|how|which|where|when|define|explain|describe|discuss|write|state|list|give|mention)\b",
                line,
                re.IGNORECASE
            )
        )

        if looks_like_question:

            # Save previous question
            if current_question:
                cleaned = " ".join(
                    current_question.split()
                ).strip()

                if len(cleaned) > 10:
                    questions.append({
                        "question_number": question_number,
                        "question": cleaned
                    })

                    question_number += 1

            current_question = line

        else:

            # Continue the previous question
            if current_question:
                current_question += " " + line

    # Save final question
    if current_question:
        cleaned = " ".join(
            current_question.split()
        ).strip()

        if len(cleaned) > 10:
            questions.append({
                "question_number": question_number,
                "question": cleaned
            })

    return questions


def extract_keywords(question):
    """
    Extract simple keywords from a question.
    """

    stop_words = {
        "what",
        "is",
        "are",
        "the",
        "of",
        "in",
        "a",
        "an",
        "and",
        "or",
        "to",
        "for",
        "on",
        "with",
        "explain",
        "define",
        "describe",
        "discuss",
        "how",
        "why",
        "which",
        "write",
        "about",
        "different",
        "types",
        "using",
        "used",
        "does",
        "this",
        "that",
        "from",
        "into",
        "their",
        "its"
    }

    words = re.findall(
        r"[A-Za-z]+",
        question.lower()
    )

    keywords = [
        word
        for word in words
        if len(word) > 3
        and word not in stop_words
    ]

    return keywords


def analyze_pyq(text):
    """
    Analyze PYQ text.

    Returns:
    - Total number of questions
    - Extracted questions
    - Frequently occurring keywords
    """

    questions = extract_questions(text)

    all_keywords = []

    for item in questions:
        keywords = extract_keywords(
            item["question"]
        )

        all_keywords.extend(keywords)

    keyword_frequency = Counter(
        all_keywords
    )

    return {
        "total_questions": len(questions),
        "questions": questions,
        "important_keywords": keyword_frequency.most_common(10)
    }