import json

from sqlalchemy import Column, Integer, String, Text, Float, DateTime, Date, Boolean, ForeignKey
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

    # Phase 6: Quiz configuration (Difficulty Level: Easy, Medium, Hard, Mixed)
    difficulty = Column(String(50), nullable=True, default="Mixed")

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


class Exam(Base):
    __tablename__ = "exams"

    id = Column(Integer, primary_key=True, index=True)
    student_id = Column(Integer, nullable=False, index=True)
    subject = Column(String(150), nullable=False, index=True)
    exam_date = Column(Date, nullable=False, index=True)
    start_time = Column(String(50), nullable=True)
    end_time = Column(String(50), nullable=True)
    venue = Column(String(255), nullable=True)
    created_at = Column(DateTime, nullable=False)


class StudyPlan(Base):
    __tablename__ = "study_plans"

    id = Column(Integer, primary_key=True, index=True)
    student_id = Column(Integer, nullable=False, index=True)
    plan_date = Column(Date, nullable=False, index=True)
    target_minutes = Column(Integer, nullable=False, default=120)
    total_allocated_minutes = Column(Integer, nullable=False, default=0)
    tasks = Column(Text, nullable=False, default="[]")
    created_at = Column(DateTime, nullable=False)
    updated_at = Column(DateTime, nullable=False)

    def get_tasks(self):
        if not self.tasks:
            return []
        try:
            return json.loads(self.tasks)
        except (json.JSONDecodeError, TypeError):
            return []


class QuestionResponse(Base):
    __tablename__ = "question_responses"

    id = Column(Integer, primary_key=True, index=True)
    student_id = Column(Integer, ForeignKey("students.id"), nullable=False, index=True)
    quiz_attempt_id = Column(Integer, ForeignKey("quiz_attempts.id"), nullable=False, index=True)
    question_text = Column(Text, nullable=False)
    selected_answer = Column(Text, nullable=True)
    correct_answer = Column(Text, nullable=False)
    topic = Column(String(150), nullable=True, index=True)
    subject = Column(String(150), nullable=True, index=True)
    is_correct = Column(Boolean, nullable=False, index=True)
    created_at = Column(DateTime, nullable=False)


class StudentSession(Base):
    __tablename__ = "student_sessions"

    id = Column(Integer, primary_key=True, index=True)
    student_id = Column(Integer, ForeignKey("students.id"), nullable=False, index=True)
    token_hash = Column(String(64), nullable=False, unique=True, index=True)
    created_at = Column(DateTime, nullable=False)
    expires_at = Column(DateTime, nullable=False, index=True)
    revoked_at = Column(DateTime, nullable=True, index=True)


class Conversation(Base):
    __tablename__ = "conversations"

    id = Column(Integer, primary_key=True, index=True)
    student_id = Column(Integer, ForeignKey("students.id"), nullable=False, index=True)
    title = Column(String(255), nullable=False, default="New Conversation")
    subject = Column(String(150), nullable=True, index=True)
    material = Column(String(255), nullable=True)
    created_at = Column(DateTime, nullable=False)
    updated_at = Column(DateTime, nullable=False)


class ConversationMessage(Base):
    __tablename__ = "conversation_messages"

    id = Column(Integer, primary_key=True, index=True)
    conversation_id = Column(Integer, ForeignKey("conversations.id", ondelete="CASCADE"), nullable=False, index=True)
    student_id = Column(Integer, ForeignKey("students.id"), nullable=False, index=True)
    role = Column(String(50), nullable=False)  # "user" or "assistant"
    content = Column(Text, nullable=False)
    created_at = Column(DateTime, nullable=False)

