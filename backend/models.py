import json

from sqlalchemy import Column, Integer, String, Text, Float, DateTime
from backend.database import Base


class Student(Base):
    __tablename__ = "students"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(100), nullable=False)
    email = Column(String(150), unique=True, nullable=False, index=True)
    password_hash = Column(String(255), nullable=True)
    course = Column(String(100), nullable=False)
    branch = Column(String(150), nullable=True)
    year = Column(Integer, nullable=True)
    semester = Column(Integer, nullable=False)
    subjects = Column(Text, nullable=True)
    academic_goal = Column(Text, nullable=True)

    def get_subjects(self):
        if not self.subjects:
            return []
        try:
            return json.loads(self.subjects)
        except (json.JSONDecodeError, TypeError):
            return []


class StudyMaterial(Base):
    __tablename__ = "study_materials"

    id = Column(Integer, primary_key=True, index=True)

    # Every uploaded PDF belongs to a student.
    student_id = Column(Integer, nullable=True, index=True)

    filename = Column(String(255), nullable=False)
    subject = Column(String(150), nullable=False)
    path = Column(String(500), nullable=False)
    pages = Column(Integer, nullable=False)


class QuestionHistory(Base):
    __tablename__ = "question_history"

    id = Column(Integer, primary_key=True, index=True)

    # Every question belongs to the student who asked it.
    student_id = Column(Integer, nullable=True, index=True)

    question = Column(Text, nullable=False)
    answer = Column(Text, nullable=False)
    material = Column(String(255), nullable=True)
    created_at = Column(String, nullable=False)


class QuizAttempt(Base):
    __tablename__ = "quiz_attempts"

    id = Column(Integer, primary_key=True, index=True)

    # Which student took the quiz
    student_id = Column(Integer, nullable=False, index=True)

    # Quiz information
    subject = Column(String(150), nullable=False, index=True)
    material = Column(String(255), nullable=True)

    # Result
    total_questions = Column(Integer, nullable=False)
    correct_answers = Column(Integer, nullable=False)
    incorrect_answers = Column(Integer, nullable=False)
    score_percentage = Column(Float, nullable=False)

    # When the quiz was completed
    attempted_at = Column(DateTime, nullable=False)

class PYQMaterial(Base):
    __tablename__ = "pyq_materials"

    id = Column(Integer, primary_key=True, index=True)

    # PYQ belongs to a specific student
    student_id = Column(Integer, nullable=False, index=True)

    # PYQ belongs to the selected subject
    subject = Column(String(150), nullable=False, index=True)

    filename = Column(String(255), nullable=False)
    path = Column(String(500), nullable=False)

    pages = Column(Integer, nullable=False)

    # Extracted text from the PDF
    extracted_text = Column(Text, nullable=True)