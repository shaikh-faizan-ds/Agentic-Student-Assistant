import os
import json

from dotenv import load_dotenv
from google import genai

load_dotenv()

api_key = os.getenv("GEMINI_API_KEY")

if not api_key:
    raise ValueError("GEMINI_API_KEY was not found in .env")

client = genai.Client(api_key=api_key)


def generate_ai_mcqs(text, number_of_questions=5):
    """
    Generate meaningful MCQs from the provided study material
    using Gemini.
    """

    # Limit context so the request does not become unnecessarily large
    text = text[:30000]

    prompt = f"""
You are an educational quiz generator.

Generate exactly {number_of_questions} multiple-choice questions
ONLY from the study material provided below.

Rules:
1. Questions must test understanding of the study material.
2. Each question must have exactly 4 options.
3. Only one option must be correct.
4. Do not use information outside the provided material.
5. Keep questions clear and suitable for a college student.
6. Return ONLY valid JSON.
7. Do not include markdown or ```json.

Return this exact structure:

[
  {{
    "question_number": 1,
    "question": "Question here",
    "options": [
      "Option A",
      "Option B",
      "Option C",
      "Option D"
    ],
    "correct_answer": "Option A"
  }}
]

STUDY MATERIAL:
{text}
"""

    response = client.models.generate_content(
        model="gemini-3.5-flash-lite",
        contents=prompt
    )

    response_text = response.text.strip()

    # Remove accidental markdown formatting
    if response_text.startswith("```"):
        response_text = response_text.replace("```json", "")
        response_text = response_text.replace("```", "")
        response_text = response_text.strip()

    questions = json.loads(response_text)

    return questions