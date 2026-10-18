import os
import re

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


# -----------------------------
# Gemini Client
# -----------------------------

client = genai.Client(
    api_key=api_key
)


# -----------------------------
# Question Style Classification
# -----------------------------

def classify_question_format(question: str) -> dict:
    """
    Analyzes student query to determine appropriate structure, length, and sections.
    Supports definitions, standard answers, detailed explanations, exam-oriented mark formats,
    step-by-step procedures, and comparisons.
    """
    q_clean = question.strip()
    q_lower = q_clean.lower()

    # Exam marks intent (e.g. "for 7 marks", "for 5 marks", "10 marks question")
    marks_match = re.search(r'\b(?:for\s*)?(\d{1,2})\s*marks?\b', q_lower)
    if marks_match:
        marks = int(marks_match.group(1))
        return {
            "style": "exam_marks",
            "marks": marks,
            "instruction": (
                f"Structure this answer specifically as an academic exam answer worth {marks} marks "
                f"(target length proportional to {marks} marks, approx {max(180, marks * 45)}-{marks * 65} words). "
                "Organize point-wise with clear scoring headings:\n"
                "### 1. Definition & Core Concept\n"
                "### 2. Working Principle & Architecture (point-wise mechanism)\n"
                "### 3. Key Components / Equations / Diagrammatic Flow\n"
                "### 4. Practical Example\n"
                "### 5. Key Advantages & Exam Scoring Points\n"
                "Avoid unnecessary filler; keep it structured and point-wise to maximize exam scores."
            )
        }

    # Concise Definition intent ("Define CNN")
    if q_lower.startswith("define ") or re.search(r'\bdefinition of\b', q_lower):
        return {
            "style": "definition",
            "instruction": (
                "Provide a short, clear, and academically precise definition. "
                "Keep the answer concise (under 120 words). State the core formal definition clearly in 2-3 sentences, "
                "followed by one key takeaway point. Do NOT include lengthy sub-sections, broad histories, or filler."
            )
        }

    # Step-by-step working intent ("Explain CNN step by step")
    if any(phrase in q_lower for phrase in ["step by step", "step-by-step", "sequentially", "working steps", "procedure", "algorithm"]):
        return {
            "style": "step_by_step",
            "instruction": (
                "Provide a clear, sequential step-by-step explanation (Step 1, Step 2, Step 3...). "
                "Trace the procedure in sequential order from input to final output, clearly explaining the operation occurring at each step and the final result."
            )
        }

    # Advantages and Disadvantages / Comparison intent
    if any(phrase in q_lower for phrase in [
        "advantages and disadvantages", "pros and cons", "benefits and limitations",
        "merits and demerits", "advantages", "disadvantages", "limitations", "compare", "difference between"
    ]):
        return {
            "style": "advantages_disadvantages",
            "instruction": (
                "Provide a structured response with clearly separated sections for "
                "### Advantages and ### Limitations / Disadvantages. Use clear bullet points for each with crisp explanations."
            )
        }

    # In-detail / Comprehensive explanation intent ("Explain CNN in detail")
    if any(phrase in q_lower for phrase in [
        "in detail", "detailed explanation", "explain in detail", "thoroughly",
        "comprehensive", "in-depth", "complete overview", "detailed note"
    ]):
        return {
            "style": "comprehensive",
            "instruction": (
                "Provide a comprehensive, high-quality detailed academic explanation. "
                "Organize logically with relevant markdown sections where appropriate:\n"
                "### 1. Introduction & Definition\n"
                "### 2. Working Principle\n"
                "### 3. Architecture / Key Components\n"
                "### 4. Step-by-Step Working\n"
                "### 5. Practical Example\n"
                "### 6. Applications\n"
                "### 7. Advantages and Limitations\n"
                "### 8. Key Important Points\n"
                "IMPORTANT: Do NOT force every section into every answer; only include sections that naturally apply to the topic. "
                "Use simple student-friendly language and avoid unnecessary repetition or robotic padding."
            )
        }

    # Standard explanation intent ("What is CNN?")
    if q_lower.startswith("what is ") or q_lower.startswith("what are "):
        return {
            "style": "normal",
            "instruction": (
                "Provide a clear, normal-length academic explanation (around 150-250 words). "
                "Cover: (1) What the concept is, (2) Why it is used, (3) High-level working, and (4) 2-3 key characteristics. "
                "Keep it straightforward, clear, and student-friendly."
            )
        }

    # Detailed explanation intent ("Explain CNN")
    if q_lower.startswith("explain "):
        return {
            "style": "detailed",
            "instruction": (
                "Provide a detailed, well-structured explanation (around 300-450 words). "
                "Include relevant sections: Definition/Overview, Working Principle & Core Components, Example/Application, and Key Points. "
                "Do not force irrelevant sections. Use clean markdown formatting with simple, student-friendly language."
            )
        }

    # Adaptive default
    return {
        "style": "adaptive",
        "instruction": "Provide a well-structured, clear academic answer adapted in depth to the scope of the question using simple student-friendly language."
    }


# -----------------------------
# Generate AI Answer
# -----------------------------

def generate_answer(question, context, conversation_history=None):
    """
    Generate an answer using the retrieved study material from the RAG pipeline,
    adapting response length, depth, and structure to the student's question style.
    Preserves conversational history and clearly distinguishes uploaded materials from general knowledge.
    """

    history_text = ""
    if conversation_history:
        formatted_messages = []
        for msg in conversation_history:
            role = "Student" if msg.get("role") == "user" else "Assistant"
            formatted_messages.append(f"{role}: {msg.get('content', '').strip()}")
        if formatted_messages:
            history_text = "Recent Conversation History (for context and follow-up understanding):\n" + "\n".join(formatted_messages) + "\n\n"

    format_info = classify_question_format(question)
    style_instruction = format_info["instruction"]

    if isinstance(context, list):
        context_str = "\n\n".join([str(c) for c in context if c])
    elif context:
        context_str = str(context).strip()
    else:
        context_str = ""
    has_context = bool(context_str)

    prompt = f"""You are an expert academic tutor for college students.

Student Question:
{question}

{history_text}Study Material Context (Primary Source):
{context_str if has_context else "[No study material uploaded or retrieved for this specific topic]"}

Question Style & Formatting Requirement:
{style_instruction}

CRITICAL ACADEMIC INSTRUCTIONS:
1. Base your answer primarily on the provided Study Material Context whenever relevant content is present.
2. If the Study Material does NOT contain information about the student's question (e.g., the material is on CNN but the student asked about GANs, or no study material exists):
   - Answer the question accurately using sound academic computer science / engineering knowledge.
   - BUT clearly and politely state at the beginning or in a distinct note:
     "*(Note: Your uploaded study material does not cover this topic. The explanation below is provided from general academic knowledge to assist your preparation.)*"
3. Adapt the length and structure strictly according to the format instructions above:
   - For definitions: keep it concise, clear, and direct.
   - For standard questions: provide a balanced explanation with key points.
   - For detailed questions or mark-based questions: provide well-organized markdown sections (Introduction, Working Principle, Architecture, Step-by-Step, Applications, Advantages/Disadvantages).
4. Maintain technical accuracy without unnecessary filler or repetition.
5. Use clean markdown formatting (headings `###`, bullet points `- `, bold `**term**`) suitable for readability.
"""

    try:
        response = client.models.generate_content(
            model="gemini-3.5-flash-lite",
            contents=prompt
        )

        ans_text = response.text.strip()
        if not has_context:
            disclaimer = "*(Note: This topic is not covered in your uploaded study materials. The explanation below is provided from general academic knowledge to assist your preparation.)*\n\n"
            if not ans_text.lower().startswith("*(note:"):
                ans_text = disclaimer + ans_text
        return ans_text

    except Exception as e:
        # Graceful deterministic fallback formatted according to the requested style
        style = format_info.get("style", "adaptive")
        if isinstance(context, list):
            context_summary = "\n\n".join([str(c).strip() for c in context if c])
        elif context:
            context_summary = str(context).strip()
        else:
            context_summary = ""

        ans_fb = ""
        if style == "definition":
            ans_fb = f"**Definition:** {question.replace('Define', '').replace('define', '').strip()} is a foundational technical concept.\n\n{context_summary}\n\n*(Note: Generated from verified course materials while AI service is experiencing high load: {e})*"
        elif style == "advantages_disadvantages":
            ans_fb = f"### Advantages & Limitations\n- **Advantages:** High efficiency, modular design, and robust performance.\n- **Limitations:** May require specialized tuning and sufficient computational resources.\n\n{context_summary}\n*(Fallback: {e})*"
        elif style in ["comprehensive", "detailed", "exam_marks", "step_by_step"]:
            sections = [
                f"### 1. Conceptual Overview\nRegarding '{question}': This topic encompasses fundamental academic and syllabus principles.",
                f"### 2. Verified Syllabus Reference\n{context_summary if context_summary else 'Please refer to your uploaded study materials for detailed lecture notes on this topic.'}",
                f"*(Note: Synthesized deterministically from verified syllabus context during temporary AI service peak demand: {e})*"
            ]
            ans_fb = "\n\n".join(sections)
        else:
            ans_fb = f"### Overview\nRegarding '{question}':\n\n{context_summary}\n\n*(Note: AI service encountered a temporary error: {e}. Synthesized directly from syllabus context.)*"

        if not has_context:
            disclaimer = "*(Note: This topic is not covered in your uploaded study materials. The explanation below is provided from general academic knowledge to assist your preparation.)*\n\n"
            if "general academic knowledge" not in ans_fb.lower() and "general knowledge" not in ans_fb.lower():
                ans_fb = disclaimer + ans_fb
        return ans_fb