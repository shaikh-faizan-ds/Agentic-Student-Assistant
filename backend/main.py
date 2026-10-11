import os
import json
import hashlib
import hmac
import secrets
import fitz
from datetime import datetime, date

from dotenv import load_dotenv
from fastapi import FastAPI, Depends, HTTPException, UploadFile, File, Header
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text
from sqlalchemy.orm import Session
from pydantic import BaseModel, EmailStr, Field

from backend.database import engine, Base, SessionLocal
from backend.models import (
    Student, StudyMaterial, QuestionHistory, QuizAttempt, PYQMaterial,
    Exam, StudyPlan, QuestionResponse, StudentSession
)
from backend.auth import (
    create_student_session, revoke_student_session,
    get_current_student, verify_student_access
)
from backend.performance import calculate_performance
from backend.weak_topic import detect_weak_topics
from backend.recommendation import generate_recommendations
from backend.concept_analysis import detect_weak_concepts
from backend.study_planner import generate_adaptive_study_plan
from rag.ai_quiz_generator import generate_ai_mcqs
from rag.rag_pipeline import build_knowledge_base, ask_question
from rag.pyq_analysis import analyze_pyq



load_dotenv()

app = FastAPI(title="Agentic AI-Powered Personalized Student Assistant")

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:5174",
        "http://127.0.0.1:5174"
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

Base.metadata.create_all(bind=engine)


def update_database_schema():
    statements = [
        "ALTER TABLE students ADD COLUMN IF NOT EXISTS password_hash VARCHAR(255)",
        "ALTER TABLE students ADD COLUMN IF NOT EXISTS branch VARCHAR(150)",
        "ALTER TABLE students ADD COLUMN IF NOT EXISTS year INTEGER",
        "ALTER TABLE students ADD COLUMN IF NOT EXISTS subjects TEXT",
        "ALTER TABLE question_history ADD COLUMN IF NOT EXISTS student_id INTEGER",
        "ALTER TABLE study_materials ADD COLUMN IF NOT EXISTS student_id INTEGER"
    ]
    try:
        with engine.begin() as connection:
            for statement in statements:
                connection.execute(text(statement))
    except Exception as e:
        print("Database schema update warning:", e)


update_database_schema()


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    password_hash = hashlib.pbkdf2_hmac(
        "sha256", password.encode("utf-8"), salt, 100000
    )
    return salt.hex() + ":" + password_hash.hex()


def verify_password(password: str, stored_hash: str) -> bool:
    try:
        salt_hex, hash_hex = stored_hash.split(":")
        salt = bytes.fromhex(salt_hex)
        expected_hash = bytes.fromhex(hash_hex)
        actual_hash = hashlib.pbkdf2_hmac(
            "sha256", password.encode("utf-8"), salt, 100000
        )
        return hmac.compare_digest(actual_hash, expected_hash)
    except Exception:
        return False


def is_profile_complete(student):
    subjects = student.get_subjects()
    return bool(
        student.course
        and student.branch
        and student.year
        and student.year >= 1
        and student.semester
        and student.semester >= 1
        and subjects
    )


class StudentCreate(BaseModel):
    name: str
    email: EmailStr
    password: str
    course: str | None = None
    branch: str | None = None
    year: int | None = None
    semester: int | None = None
    subjects: list[str] = Field(default_factory=list)
    academic_goal: str | None = None


class StudentLogin(BaseModel):
    email: EmailStr
    password: str


class StudentProfileUpdate(BaseModel):
    course: str
    branch: str
    year: int
    semester: int
    subjects: list[str] = Field(default_factory=list)
    academic_goal: str | None = None


class QuizResult(BaseModel):
    topic: str
    question: str | None = None
    selected_answer: str | None = None
    correct_answer: str | None = None
    correct: bool | None = None
    subject: str | None = None


def get_student_or_404(student_id: int, db: Session):
    student = db.query(Student).filter(Student.id == student_id).first()
    if student is None:
        raise HTTPException(status_code=404, detail="Student not found.")
    return student


@app.get("/")
def home():
    return {"message": "Agentic AI Student Assistant API is running!"}


@app.get("/test-db")
def test_database():
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
        return {
            "status": "success",
            "message": "PostgreSQL database connected successfully!"
        }
    except Exception as e:
        return {"status": "error", "message": str(e)}


@app.post("/students")
def create_student(student: StudentCreate, db: Session = Depends(get_db)):
    existing_student = (
        db.query(Student).filter(Student.email == student.email).first()
    )
    if existing_student:
        raise HTTPException(
            status_code=400,
            detail="A student with this email already exists."
        )

    if len(student.password) < 6:
        raise HTTPException(
            status_code=400,
            detail="Password must contain at least 6 characters."
        )

    if student.year is not None and not 1 <= student.year <= 4:
        raise HTTPException(
            status_code=400,
            detail="Year must be between 1 and 4."
        )

    if student.semester is not None and not 1 <= student.semester <= 8:
        raise HTTPException(
            status_code=400,
            detail="Semester must be between 1 and 8."
        )

    if student.course and not student.branch:
        raise HTTPException(
            status_code=400,
            detail="Branch is required when course is provided."
        )

    if student.branch and not student.course:
        raise HTTPException(
            status_code=400,
            detail="Course is required when branch is provided."
        )

    if student.year is not None and student.semester is None:
        raise HTTPException(
            status_code=400,
            detail="Semester is required when year is provided."
        )

    if student.semester is not None and student.year is None:
        raise HTTPException(
            status_code=400,
            detail="Year is required when semester is provided."
        )

    new_student = Student(
        name=student.name,
        email=student.email,
        password_hash=hash_password(student.password),
        course=student.course or "",
        branch=student.branch or "",
        year=student.year or 0,
        semester=student.semester or 0,
        subjects=json.dumps(student.subjects or []),
        academic_goal=student.academic_goal
    )

    db.add(new_student)
    db.commit()
    db.refresh(new_student)

    session_token = create_student_session(db, new_student.id)

    return {
        "status": "success",
        "message": "Student account created successfully!",
        "token": session_token,
        "student": {
            "id": new_student.id,
            "name": new_student.name,
            "email": new_student.email,
            "token": session_token,
            "course": new_student.course,
            "branch": new_student.branch,
            "year": new_student.year,
            "semester": new_student.semester,
            "subjects": new_student.get_subjects(),
            "academic_goal": new_student.academic_goal,
            "profile_completed": is_profile_complete(new_student)
        }
    }


@app.post("/students/login")
def login_student(login_data: StudentLogin, db: Session = Depends(get_db)):
    student = (
        db.query(Student).filter(Student.email == login_data.email).first()
    )

    if student is None:
        raise HTTPException(status_code=401, detail="Invalid email or password.")

    if not student.password_hash:
        raise HTTPException(
            status_code=400,
            detail=(
                "This student account does not have a password yet. "
                "Please create a new account."
            )
        )

    if not verify_password(login_data.password, student.password_hash):
        raise HTTPException(status_code=401, detail="Invalid email or password.")

    session_token = create_student_session(db, student.id)

    return {
        "status": "success",
        "message": "Login successful!",
        "token": session_token,
        "student": {
            "id": student.id,
            "name": student.name,
            "email": student.email,
            "token": session_token,
            "course": student.course,
            "branch": student.branch,
            "year": student.year,
            "semester": student.semester,
            "subjects": student.get_subjects(),
            "academic_goal": student.academic_goal,
            "profile_completed": is_profile_complete(student)
        }
    }


@app.post("/students/logout")
def logout_student(
    authorization: str | None = Header(None),
    current_student: Student = Depends(get_current_student),
    db: Session = Depends(get_db)
):
    if authorization and authorization.lower().startswith("bearer "):
        raw_token = authorization.split(" ", 1)[1].strip()
        revoke_student_session(db, raw_token)
    return {
        "status": "success",
        "message": "Logged out successfully. Session revoked."
    }


@app.get("/students/me")
def get_current_student_profile(
    current_student: Student = Depends(get_current_student)
):
    return {
        "status": "success",
        "student": {
            "id": current_student.id,
            "name": current_student.name,
            "email": current_student.email,
            "course": current_student.course,
            "branch": current_student.branch,
            "year": current_student.year,
            "semester": current_student.semester,
            "subjects": current_student.get_subjects(),
            "academic_goal": current_student.academic_goal,
            "profile_completed": is_profile_complete(current_student)
        }
    }


@app.put("/students/{student_id}/profile")
def update_student_profile(
    student_id: int,
    profile: StudentProfileUpdate,
    current_student: Student = Depends(get_current_student),
    db: Session = Depends(get_db)
):
    verify_student_access(current_student, student_id)
    student = current_student

    if not 1 <= profile.year <= 4:
        raise HTTPException(status_code=400, detail="Year must be between 1 and 4.")

    if not 1 <= profile.semester <= 8:
        raise HTTPException(
            status_code=400,
            detail="Semester must be between 1 and 8."
        )

    if not profile.course.strip():
        raise HTTPException(status_code=400, detail="Course is required.")

    if not profile.branch.strip():
        raise HTTPException(status_code=400, detail="Branch is required.")

    cleaned_subjects = [
        subject.strip()
        for subject in profile.subjects
        if subject and subject.strip()
    ]

    if not cleaned_subjects:
        raise HTTPException(
            status_code=400,
            detail="Please enter at least one subject."
        )

    student.course = profile.course.strip()
    student.branch = profile.branch.strip()
    student.year = profile.year
    student.semester = profile.semester
    student.subjects = json.dumps(cleaned_subjects)
    student.academic_goal = (
        profile.academic_goal.strip()
        if profile.academic_goal
        else None
    )

    db.commit()
    db.refresh(student)

    return {
        "status": "success",
        "message": "Student profile saved successfully!",
        "student": {
            "id": student.id,
            "name": student.name,
            "email": student.email,
            "course": student.course,
            "branch": student.branch,
            "year": student.year,
            "semester": student.semester,
            "subjects": student.get_subjects(),
            "academic_goal": student.academic_goal,
            "profile_completed": is_profile_complete(student)
        }
    }


@app.get("/students/{student_id}")
def get_student_profile(
    student_id: int,
    current_student: Student = Depends(get_current_student),
    db: Session = Depends(get_db)
):
    verify_student_access(current_student, student_id)
    student = current_student
    return {
        "status": "success",
        "student": {
            "id": student.id,
            "name": student.name,
            "email": student.email,
            "course": student.course,
            "branch": student.branch,
            "year": student.year,
            "semester": student.semester,
            "subjects": student.get_subjects(),
            "academic_goal": student.academic_goal,
            "profile_completed": is_profile_complete(student)
        }
    }


@app.get("/students")
def get_students(
    current_student: Student = Depends(get_current_student),
    db: Session = Depends(get_db)
):
    students = db.query(Student).all()
    return {
        "count": len(students),
        "students": [
            {
                "id": student.id,
                "name": student.name,
                "email": student.email,
                "course": student.course,
                "branch": student.branch,
                "year": student.year,
                "semester": student.semester,
                "subjects": student.get_subjects(),
                "academic_goal": student.academic_goal,
                "profile_completed": is_profile_complete(student)
            }
            for student in students
        ]
    }


@app.post("/upload-material")
async def upload_material(
    student_id: int,
    subject: str,
    file: UploadFile = File(...),
    current_student: Student = Depends(get_current_student),
    db: Session = Depends(get_db)
):
    verify_student_access(current_student, student_id)
    student = current_student

    subject = subject.strip()
    if not subject:
        raise HTTPException(
            status_code=400,
            detail="Subject is required when uploading a PDF."
        )

    student_subjects = [
        item.strip()
        for item in (student.get_subjects() or [])
        if item and item.strip()
    ]

    matched_subject = next(
        (item for item in student_subjects if item.lower() == subject.lower()),
        None
    )

    if matched_subject is None:
        raise HTTPException(
            status_code=400,
            detail="Please select a subject from your saved student profile."
        )

    subject = matched_subject

    if not file.filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Only PDF files are allowed.")

    student_upload_dir = os.path.join("uploads", f"student_{student.id}")
    os.makedirs(student_upload_dir, exist_ok=True)

    safe_filename = os.path.basename(file.filename)
    file_path = os.path.join(student_upload_dir, safe_filename)

    file_content = await file.read()
    with open(file_path, "wb") as buffer:
        buffer.write(file_content)

    document = fitz.open(file_path)
    extracted_text = ""
    for page in document:
        extracted_text += page.get_text() + "\n"
    pages = len(document)
    document.close()

    if not extracted_text.strip():
        raise HTTPException(
            status_code=400,
            detail="The uploaded PDF contains no readable text."
        )

    # IMPORTANT: The subject is supplied by the student.
    # Do not automatically detect the subject from PDF content.

    try:
        existing_material = (
            db.query(StudyMaterial)
            .filter(
                StudyMaterial.student_id == student.id,
                StudyMaterial.filename == safe_filename
            )
            .first()
        )

        if existing_material:
            existing_material.subject = subject
            existing_material.path = file_path
            existing_material.pages = pages
            db.commit()
            db.refresh(existing_material)

            return {
                "status": "success",
                "message": "Study material already exists for this student. Existing record updated.",
                "student_id": student.id,
                "filename": existing_material.filename,
                "subject": existing_material.subject,
                "pages": existing_material.pages,
                "text_length": len(extracted_text),
                "text_preview": extracted_text[:500]
            }

        new_material = StudyMaterial(
            student_id=student.id,
            filename=safe_filename,
            subject=subject,
            path=file_path,
            pages=pages
        )

        db.add(new_material)
        db.commit()
        db.refresh(new_material)

        return {
            "status": "success",
            "message": "Study material uploaded successfully!",
            "student_id": student.id,
            "filename": new_material.filename,
            "subject": new_material.subject,
            "pages": new_material.pages,
            "text_length": len(extracted_text),
            "text_preview": extracted_text[:500]
        }

    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/study-materials")
def get_study_materials(
    student_id: int,
    current_student: Student = Depends(get_current_student),
    db: Session = Depends(get_db)
):
    verify_student_access(current_student, student_id)

    materials = (
        db.query(StudyMaterial)
        .filter(StudyMaterial.student_id == current_student.id)
        .order_by(StudyMaterial.id.desc())
        .all()
    )

    return {
        "status": "success",
        "student_id": current_student.id,
        "materials": [
            {
                "id": material.id,
                "filename": material.filename,
                "subject": material.subject,
                "path": material.path,
                "pages": material.pages
            }
            for material in materials
        ]
    }


@app.post("/ask-ai")
def ask_ai(
    question: str,
    material: str,
    subject: str,
    student_id: int,
    current_student: Student = Depends(get_current_student),
    db: Session = Depends(get_db)
):
    verify_student_access(current_student, student_id)
    student = current_student

    subject = subject.strip()
    student_subjects = [
        item.strip()
        for item in (student.get_subjects() or [])
        if item and item.strip()
    ]
    matched_subject = next(
        (item for item in student_subjects if item.lower() == subject.lower()),
        None
    )
    if matched_subject is None:
        raise HTTPException(
            status_code=400,
            detail="Please select a valid active subject from your profile."
        )
    subject = matched_subject

    selected_material = (
        db.query(StudyMaterial)
        .filter(
            StudyMaterial.student_id == student.id,
            StudyMaterial.filename == material
        )
        .first()
    )

    if selected_material is None:
        raise HTTPException(
            status_code=404,
            detail="This study material does not belong to the logged-in student."
        )

    if selected_material.subject.strip().lower() != subject.lower():
        raise HTTPException(
            status_code=400,
            detail="The selected study material is assigned to a different subject."
        )

    try:
        # IMPORTANT:
        # Use the exact PDF path belonging to the logged-in student.
        # Do NOT pass only the filename because another student may
        # have a PDF with the same filename.
        store = build_knowledge_base(selected_material.path)

        result = ask_question(
            store,
            question
        )
        answer = result["answer"]

        history = QuestionHistory(
            student_id=student.id,
            question=question,
            answer=answer,
            material=material,
            created_at=datetime.now().isoformat()
        )

        db.add(history)
        db.commit()
        db.refresh(history)

        return {
            "status": "success",
            "material": material,
            "subject": subject,
            "question": result["question"],
            "answer": answer,
            "sources": result["sources"],
            "history_id": history.id
        }

    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except HTTPException:
        raise
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/question-history")
def get_question_history(
    student_id: int,
    current_student: Student = Depends(get_current_student),
    db: Session = Depends(get_db)
):
    verify_student_access(current_student, student_id)

    history = (
        db.query(QuestionHistory)
        .filter(QuestionHistory.student_id == current_student.id)
        .order_by(QuestionHistory.id.desc())
        .all()
    )

    return {
        "status": "success",
        "student_id": current_student.id,
        "history": [
            {
                "id": item.id,
                "question": item.question,
                "answer": item.answer,
                "material": item.material,
                "created_at": item.created_at
            }
            for item in history
        ]
    }


@app.post("/generate-quiz")
def generate_quiz(
    material: str,
    subject: str,
    student_id: int,
    current_student: Student = Depends(get_current_student),
    db: Session = Depends(get_db)
):
    verify_student_access(current_student, student_id)
    student = current_student

    subject = subject.strip()
    student_subjects = [
        item.strip()
        for item in (student.get_subjects() or [])
        if item and item.strip()
    ]
    matched_subject = next(
        (item for item in student_subjects if item.lower() == subject.lower()),
        None
    )
    if matched_subject is None:
        raise HTTPException(
            status_code=400,
            detail="Please select a valid active subject from your profile."
        )
    subject = matched_subject

    selected_material = (
        db.query(StudyMaterial)
        .filter(
            StudyMaterial.student_id == student.id,
            StudyMaterial.filename == material
        )
        .first()
    )

    if selected_material is None:
        raise HTTPException(
            status_code=404,
            detail="Selected study material was not found for this student."
        )

    if selected_material.subject.strip().lower() != subject.lower():
        raise HTTPException(
            status_code=400,
            detail="The selected study material is assigned to a different subject."
        )

    file_path = selected_material.path

    if not os.path.exists(file_path):
        raise HTTPException(
            status_code=404,
            detail="Selected study material PDF not found."
        )

    try:
        document = fitz.open(file_path)
        all_text = ""
        for page in document:
            all_text += page.get_text() + "\n"
        document.close()

        if not all_text.strip():
            raise HTTPException(
                status_code=400,
                detail="Selected PDF contains no readable text."
            )

        questions = generate_ai_mcqs(
            all_text,
            number_of_questions=5
        )

        # Use the subject explicitly selected by the student.
        for question in questions:
            question["topic"] = subject

        return {
            "status": "success",
            "student_id": student.id,
            "material": material,
            "subject": subject,
            "questions": questions
        }

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/generate-pyq-quiz")
def generate_pyq_quiz(
    pyq_id: int,
    student_id: int,
    current_student: Student = Depends(get_current_student),
    db: Session = Depends(get_db)
):
    verify_student_access(current_student, student_id)
    student = current_student

    pyq = (
        db.query(PYQMaterial)
        .filter(
            PYQMaterial.id == pyq_id,
            PYQMaterial.student_id == student.id
        )
        .first()
    )

    if pyq is None:
        raise HTTPException(
            status_code=404,
            detail="Selected PYQ was not found for this student."
        )

    if not pyq.extracted_text:
        raise HTTPException(
            status_code=400,
            detail="Selected PYQ contains no readable text."
        )

    try:
        pyq_analysis = analyze_pyq(pyq.extracted_text)

        extracted_questions = pyq_analysis.get("questions", [])

        if not extracted_questions:
            raise HTTPException(
                status_code=400,
                detail="No questions could be extracted from this PYQ."
            )

        # Take up to 10 PYQ questions
        pyq_text = "\n".join(
            f"{item['question_number']}. {item['question']}"
            for item in extracted_questions[:10]
        )

        # Ask the same AI quiz generator to create MCQs
        questions = generate_ai_mcqs(
            pyq_text,
            number_of_questions=5
        )

        # Attach the selected subject
        for index, question in enumerate(questions, start=1):
            question["question_number"] = index
            question["topic"] = pyq.subject

        return {
            "status": "success",
            "student_id": student.id,
            "pyq_id": pyq.id,
            "material": pyq.filename,
            "subject": pyq.subject,
            "questions": questions
        }

    except HTTPException:
        raise

    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=str(e)
        )
@app.post("/analyze-performance")
def analyze_performance(
    results: list[QuizResult],
    student_id: int | None = None,
    material: str | None = None,
    current_student: Student = Depends(get_current_student),
    db: Session = Depends(get_db)
):
    if not results:
        raise HTTPException(
            status_code=400,
            detail="No quiz results provided."
        )

    verify_student_access(current_student, student_id)
    student = current_student
    student_id = current_student.id

    processed_results = []
    for r in results:
        # Determine correctness server-side if both selected and correct answers are provided,
        # otherwise preserve the explicit boolean sent for backwards compatibility.
        if r.selected_answer is not None and r.correct_answer is not None:
            is_correct = (r.selected_answer.strip().lower() == r.correct_answer.strip().lower())
        elif r.correct is not None:
            is_correct = bool(r.correct)
        else:
            is_correct = False

        processed_results.append({
            "topic": r.topic or "General",
            "question": r.question or "",
            "selected_answer": r.selected_answer,
            "correct_answer": r.correct_answer,
            "correct": is_correct,
            "subject": r.subject or r.topic or "General"
        })

    result_data = [
        {
            "topic": item["topic"],
            "question": item["question"],
            "correct": item["correct"]
        }
        for item in processed_results
    ]

    # Existing performance analysis
    performance = calculate_performance(result_data)
    weak_topics = detect_weak_topics(
        performance["topic_performance"]
    )
    recommendations = generate_recommendations(
        weak_topics
    )
    weak_concepts = detect_weak_concepts(
        result_data
    )

    # Use the topic of the first quiz question or subject
    subject = processed_results[0]["subject"] or processed_results[0]["topic"] or "Unknown"

    # Save this quiz attempt for THIS student
    now = datetime.now()
    quiz_attempt = QuizAttempt(
        student_id=student_id,
        subject=subject,
        material=material,
        total_questions=performance["total_questions"],
        correct_answers=performance["correct_answers"],
        incorrect_answers=performance["incorrect_answers"],
        score_percentage=performance["score_percentage"],
        attempted_at=now
    )

    db.add(quiz_attempt)
    db.commit()
    db.refresh(quiz_attempt)

    # Save individual question responses
    stored_responses = []
    for item in processed_results:
        q_resp = QuestionResponse(
            student_id=student_id,
            quiz_attempt_id=quiz_attempt.id,
            question_text=item["question"] or "Untitled Question",
            selected_answer=item["selected_answer"] or "",
            correct_answer=item["correct_answer"] or "",
            topic=item["topic"],
            subject=subject,
            is_correct=item["correct"],
            created_at=now
        )
        db.add(q_resp)
        stored_responses.append(q_resp)

    db.commit()

    # Build question responses payload for frontend
    question_responses_payload = [
        {
            "id": resp.id,
            "question_text": resp.question_text,
            "selected_answer": resp.selected_answer,
            "correct_answer": resp.correct_answer,
            "topic": resp.topic,
            "subject": resp.subject,
            "is_correct": resp.is_correct,
            "created_at": resp.created_at.isoformat()
        }
        for resp in stored_responses
    ]

    return {
        "status": "success",
        "student_id": student_id,
        "attempt_id": quiz_attempt.id,
        "performance": performance,
        "weak_topics": weak_topics,
        "recommendations": recommendations,
        "weak_concepts": weak_concepts,
        "question_responses": question_responses_payload
    }

@app.get("/performance-history")
def get_performance_history(
    student_id: int,
    current_student: Student = Depends(get_current_student),
    db: Session = Depends(get_db)
):
    verify_student_access(current_student, student_id)

    # Get ONLY this student's quiz attempts
    attempts = (
        db.query(QuizAttempt)
        .filter(QuizAttempt.student_id == current_student.id)
        .order_by(QuizAttempt.attempted_at.desc())
        .all()
    )

    return {
        "status": "success",
        "student_id": current_student.id,
        "attempts": [
            {
                "id": attempt.id,
                "subject": attempt.subject,
                "material": attempt.material,
                "total_questions": attempt.total_questions,
                "correct_answers": attempt.correct_answers,
                "incorrect_answers": attempt.incorrect_answers,
                "score_percentage": attempt.score_percentage,
                "attempted_at": attempt.attempted_at.isoformat()
            }
            for attempt in attempts
        ]
    }


@app.get("/mistakes")
def get_student_mistakes(
    student_id: int,
    subject: str | None = None,
    topic: str | None = None,
    incorrect_only: bool = True,
    current_student: Student = Depends(get_current_student),
    db: Session = Depends(get_db)
):
    verify_student_access(current_student, student_id)

    query = db.query(QuestionResponse).filter(QuestionResponse.student_id == current_student.id)

    if incorrect_only:
        query = query.filter(QuestionResponse.is_correct == False)

    if subject and subject.strip():
        query = query.filter(QuestionResponse.subject.ilike(f"%{subject.strip()}%"))

    if topic and topic.strip():
        query = query.filter(QuestionResponse.topic.ilike(f"%{topic.strip()}%"))

    responses = query.order_by(QuestionResponse.created_at.desc(), QuestionResponse.id.desc()).all()

    # Calculate summary metrics for the student's mistakes
    total_reviewed = len(responses)
    topics_with_mistakes = {}
    for r in responses:
        t_key = r.topic or r.subject or "General"
        topics_with_mistakes[t_key] = topics_with_mistakes.get(t_key, 0) + 1

    frequent_mistake_topics = sorted(
        [{"topic": k, "count": v} for k, v in topics_with_mistakes.items()],
        key=lambda x: x["count"],
        reverse=True
    )

    return {
        "status": "success",
        "student_id": current_student.id,
        "total_count": total_reviewed,
        "frequent_topics": frequent_mistake_topics,
        "mistakes": [
            {
                "id": resp.id,
                "quiz_attempt_id": resp.quiz_attempt_id,
                "question_text": resp.question_text,
                "selected_answer": resp.selected_answer,
                "correct_answer": resp.correct_answer,
                "topic": resp.topic,
                "subject": resp.subject,
                "is_correct": resp.is_correct,
                "created_at": resp.created_at.isoformat()
            }
            for resp in responses
        ]
    }

@app.post("/upload-pyq")
async def upload_pyq(
    student_id: int,
    subject: str,
    file: UploadFile = File(...),
    current_student: Student = Depends(get_current_student),
    db: Session = Depends(get_db)
):
    verify_student_access(current_student, student_id)
    student = current_student

    subject = subject.strip()

    if not subject:
        raise HTTPException(
            status_code=400,
            detail="Subject is required when uploading a PYQ."
        )

    # Make sure the subject belongs to this student's profile
    student_subjects = [
        item.strip()
        for item in (student.get_subjects() or [])
        if item and item.strip()
    ]

    matched_subject = next(
        (
            item
            for item in student_subjects
            if item.lower() == subject.lower()
        ),
        None
    )

    if matched_subject is None:
        raise HTTPException(
            status_code=400,
            detail="Please select a subject from your saved student profile."
        )

    subject = matched_subject

    # Only PDF files
    if not file.filename.lower().endswith(".pdf"):
        raise HTTPException(
            status_code=400,
            detail="Only PDF files are allowed."
        )

    # Separate folder for this student's PYQs
    student_pyq_dir = os.path.join(
        "uploads",
        f"student_{student.id}",
        "pyqs"
    )

    os.makedirs(student_pyq_dir, exist_ok=True)

    safe_filename = os.path.basename(file.filename)

    file_path = os.path.join(
        student_pyq_dir,
        safe_filename
    )

    # Save file
    file_content = await file.read()

    with open(file_path, "wb") as buffer:
        buffer.write(file_content)

    # Extract PDF text
    document = fitz.open(file_path)

    extracted_text = ""

    for page in document:
        extracted_text += page.get_text() + "\n"

    pages = len(document)

    document.close()

    if not extracted_text.strip():
        raise HTTPException(
            status_code=400,
            detail="The uploaded PYQ PDF contains no readable text."
        )

    # Check whether this PYQ already exists
    existing_pyq = (
        db.query(PYQMaterial)
        .filter(
            PYQMaterial.student_id == student.id,
            PYQMaterial.filename == safe_filename
        )
        .first()
    )

    if existing_pyq:
        existing_pyq.subject = subject
        existing_pyq.path = file_path
        existing_pyq.pages = pages
        existing_pyq.extracted_text = extracted_text

        db.commit()
        db.refresh(existing_pyq)

        return {
            "status": "success",
            "message": "PYQ already exists for this student. Existing record updated.",
            "student_id": student.id,
            "filename": existing_pyq.filename,
            "subject": existing_pyq.subject,
            "pages": existing_pyq.pages,
            "text_length": len(extracted_text),
            "text_preview": extracted_text[:500]
        }

    # Create new PYQ record
    new_pyq = PYQMaterial(
        student_id=student.id,
        subject=subject,
        filename=safe_filename,
        path=file_path,
        pages=pages,
        extracted_text=extracted_text
    )

    db.add(new_pyq)
    db.commit()
    db.refresh(new_pyq)

    return {
        "status": "success",
        "message": "PYQ uploaded successfully!",
        "student_id": student.id,
        "pyq_id": new_pyq.id,
        "filename": new_pyq.filename,
        "subject": new_pyq.subject,
        "pages": new_pyq.pages,
        "text_length": len(extracted_text),
        "text_preview": extracted_text[:500]
    }
@app.post("/analyze-pyq")
def analyze_uploaded_pyq(
    student_id: int,
    pyq_id: int,
    current_student: Student = Depends(get_current_student),
    db: Session = Depends(get_db)
):
    verify_student_access(current_student, student_id)
    student = current_student

    pyq = (
        db.query(PYQMaterial)
        .filter(
            PYQMaterial.id == pyq_id,
            PYQMaterial.student_id == current_student.id
        )
        .first()
    )

    if not pyq:
        raise HTTPException(
            status_code=404,
            detail="PYQ not found for this student."
        )

    if not pyq.extracted_text:
        raise HTTPException(
            status_code=400,
            detail="No extracted text available for this PYQ."
        )

    analysis = analyze_pyq(pyq.extracted_text)

    return {
        "status": "success",
        "student_id": current_student.id,
        "pyq_id": pyq.id,
        "subject": pyq.subject,
        "filename": pyq.filename,
        "analysis": analysis
    }

@app.get("/pyq-materials")
def get_pyq_materials(
    student_id: int,
    subject: str | None = None,
    current_student: Student = Depends(get_current_student),
    db: Session = Depends(get_db)
):
    verify_student_access(current_student, student_id)

    query = (
        db.query(PYQMaterial)
        .filter(PYQMaterial.student_id == current_student.id)
    )

    if subject:
        query = query.filter(
            PYQMaterial.subject == subject
        )

    pyqs = query.order_by(
        PYQMaterial.id.desc()
    ).all()

    return {
        "status": "success",
        "student_id": current_student.id,
        "pyqs": [
            {
                "id": pyq.id,
                "filename": pyq.filename,
                "subject": pyq.subject,
                "pages": pyq.pages
            }
            for pyq in pyqs
        ]
    }


# ============================================================
# Exam Timetable Endpoints
# ============================================================

class ExamCreate(BaseModel):
    student_id: int
    subject: str
    exam_date: date
    start_time: str | None = None
    end_time: str | None = None
    venue: str | None = None


class ExamUpdate(BaseModel):
    student_id: int
    subject: str | None = None
    exam_date: date | None = None
    start_time: str | None = None
    end_time: str | None = None
    venue: str | None = None


@app.post("/exams")
def create_exam(
    exam_data: ExamCreate,
    current_student: Student = Depends(get_current_student),
    db: Session = Depends(get_db)
):
    verify_student_access(current_student, exam_data.student_id)
    student = current_student

    subject = exam_data.subject.strip()
    if not subject:
        raise HTTPException(
            status_code=400,
            detail="Subject is required."
        )

    student_subjects = [
        item.strip()
        for item in (student.get_subjects() or [])
        if item and item.strip()
    ]
    matched_subject = next(
        (item for item in student_subjects if item.lower() == subject.lower()),
        subject
    )

    new_exam = Exam(
        student_id=current_student.id,
        subject=matched_subject,
        exam_date=exam_data.exam_date,
        start_time=exam_data.start_time.strip() if exam_data.start_time and exam_data.start_time.strip() else None,
        end_time=exam_data.end_time.strip() if exam_data.end_time and exam_data.end_time.strip() else None,
        venue=exam_data.venue.strip() if exam_data.venue and exam_data.venue.strip() else None,
        created_at=datetime.now()
    )

    db.add(new_exam)
    db.commit()
    db.refresh(new_exam)

    return {
        "status": "success",
        "message": "Exam scheduled successfully!",
        "exam": {
            "id": new_exam.id,
            "student_id": new_exam.student_id,
            "subject": new_exam.subject,
            "exam_date": new_exam.exam_date.isoformat(),
            "start_time": new_exam.start_time,
            "end_time": new_exam.end_time,
            "venue": new_exam.venue,
            "created_at": new_exam.created_at.isoformat()
        }
    }


@app.get("/exams")
def get_student_exams(
    student_id: int,
    current_student: Student = Depends(get_current_student),
    db: Session = Depends(get_db)
):
    verify_student_access(current_student, student_id)

    exams = (
        db.query(Exam)
        .filter(Exam.student_id == current_student.id)
        .order_by(Exam.exam_date.asc(), Exam.start_time.asc())
        .all()
    )

    return {
        "status": "success",
        "student_id": current_student.id,
        "exams": [
            {
                "id": exam.id,
                "student_id": exam.student_id,
                "subject": exam.subject,
                "exam_date": exam.exam_date.isoformat(),
                "start_time": exam.start_time,
                "end_time": exam.end_time,
                "venue": exam.venue,
                "created_at": exam.created_at.isoformat()
            }
            for exam in exams
        ]
    }


@app.get("/exams/next")
def get_next_exam(
    student_id: int,
    current_student: Student = Depends(get_current_student),
    db: Session = Depends(get_db)
):
    verify_student_access(current_student, student_id)
    today = date.today()

    next_exam = (
        db.query(Exam)
        .filter(Exam.student_id == current_student.id, Exam.exam_date >= today)
        .order_by(Exam.exam_date.asc(), Exam.start_time.asc())
        .first()
    )

    if not next_exam:
        return {
            "status": "success",
            "student_id": current_student.id,
            "next_exam": None
        }

    days_remaining = (next_exam.exam_date - today).days

    return {
        "status": "success",
        "student_id": current_student.id,
        "next_exam": {
            "id": next_exam.id,
            "student_id": next_exam.student_id,
            "subject": next_exam.subject,
            "exam_date": next_exam.exam_date.isoformat(),
            "start_time": next_exam.start_time,
            "end_time": next_exam.end_time,
            "venue": next_exam.venue,
            "days_remaining": days_remaining,
            "created_at": next_exam.created_at.isoformat()
        }
    }


@app.put("/exams/{exam_id}")
def update_exam(
    exam_id: int,
    exam_data: ExamUpdate,
    current_student: Student = Depends(get_current_student),
    db: Session = Depends(get_db)
):
    verify_student_access(current_student, exam_data.student_id)

    exam = db.query(Exam).filter(Exam.id == exam_id).first()
    if not exam:
        raise HTTPException(
            status_code=404,
            detail="Exam not found."
        )

    if exam.student_id != current_student.id:
        raise HTTPException(
            status_code=403,
            detail="You are not authorized to update this exam."
        )

    if exam_data.subject is not None:
        subj = exam_data.subject.strip()
        if not subj:
            raise HTTPException(
                status_code=400,
                detail="Subject cannot be empty."
            )
        exam.subject = subj

    if exam_data.exam_date is not None:
        exam.exam_date = exam_data.exam_date

    if exam_data.start_time is not None:
        exam.start_time = exam_data.start_time.strip() if exam_data.start_time.strip() else None

    if exam_data.end_time is not None:
        exam.end_time = exam_data.end_time.strip() if exam_data.end_time.strip() else None

    if exam_data.venue is not None:
        exam.venue = exam_data.venue.strip() if exam_data.venue.strip() else None

    db.commit()
    db.refresh(exam)

    return {
        "status": "success",
        "message": "Exam updated successfully!",
        "exam": {
            "id": exam.id,
            "student_id": exam.student_id,
            "subject": exam.subject,
            "exam_date": exam.exam_date.isoformat(),
            "start_time": exam.start_time,
            "end_time": exam.end_time,
            "venue": exam.venue,
            "created_at": exam.created_at.isoformat()
        }
    }


@app.delete("/exams/{exam_id}")
def delete_exam(
    exam_id: int,
    student_id: int,
    current_student: Student = Depends(get_current_student),
    db: Session = Depends(get_db)
):
    verify_student_access(current_student, student_id)

    exam = db.query(Exam).filter(Exam.id == exam_id).first()
    if not exam:
        raise HTTPException(
            status_code=404,
            detail="Exam not found."
        )

    if exam.student_id != current_student.id:
        raise HTTPException(
            status_code=403,
            detail="You are not authorized to delete this exam."
        )

    db.delete(exam)
    db.commit()

    return {
        "status": "success",
        "message": "Exam deleted successfully!"
    }


# ============================================================
# Adaptive Study Planner Endpoints
# ============================================================

class GeneratePlanRequest(BaseModel):
    student_id: int
    target_minutes: int | None = 120


class ToggleTaskRequest(BaseModel):
    student_id: int
    completed: bool | None = None


@app.get("/study-plan")
def get_study_plan(
    student_id: int,
    current_student: Student = Depends(get_current_student),
    db: Session = Depends(get_db)
):
    verify_student_access(current_student, student_id)
    today = date.today()

    plan = (
        db.query(StudyPlan)
        .filter(StudyPlan.student_id == current_student.id, StudyPlan.plan_date == today)
        .first()
    )

    if not plan:
        plan = (
            db.query(StudyPlan)
            .filter(StudyPlan.student_id == current_student.id)
            .order_by(StudyPlan.plan_date.desc(), StudyPlan.id.desc())
            .first()
        )

    if not plan:
        return {
            "status": "success",
            "student_id": current_student.id,
            "plan": None
        }

    return {
        "status": "success",
        "student_id": current_student.id,
        "plan": {
            "id": plan.id,
            "plan_date": plan.plan_date.isoformat(),
            "target_minutes": plan.target_minutes,
            "total_allocated_minutes": plan.total_allocated_minutes,
            "tasks": plan.get_tasks(),
            "created_at": plan.created_at.isoformat(),
            "updated_at": plan.updated_at.isoformat()
        }
    }


@app.post("/study-plan/generate")
def generate_study_plan_endpoint(
    req: GeneratePlanRequest,
    current_student: Student = Depends(get_current_student),
    db: Session = Depends(get_db)
):
    verify_student_access(current_student, req.student_id)

    plan_data = generate_adaptive_study_plan(
        student_id=current_student.id,
        target_minutes=req.target_minutes or 120,
        db=db
    )

    today = date.today()

    existing_plan = (
        db.query(StudyPlan)
        .filter(StudyPlan.student_id == current_student.id, StudyPlan.plan_date == today)
        .first()
    )

    if existing_plan:
        existing_plan.target_minutes = plan_data["target_minutes"]
        existing_plan.total_allocated_minutes = plan_data["total_allocated_minutes"]
        existing_plan.tasks = json.dumps(plan_data["tasks"])
        existing_plan.updated_at = datetime.now()
        db.commit()
        db.refresh(existing_plan)
        saved_plan = existing_plan
    else:
        new_plan = StudyPlan(
            student_id=current_student.id,
            plan_date=today,
            target_minutes=plan_data["target_minutes"],
            total_allocated_minutes=plan_data["total_allocated_minutes"],
            tasks=json.dumps(plan_data["tasks"]),
            created_at=datetime.now(),
            updated_at=datetime.now()
        )
        db.add(new_plan)
        db.commit()
        db.refresh(new_plan)
        saved_plan = new_plan

    return {
        "status": "success",
        "message": "Adaptive study plan generated successfully!",
        "plan": {
            "id": saved_plan.id,
            "plan_date": saved_plan.plan_date.isoformat(),
            "target_minutes": saved_plan.target_minutes,
            "total_allocated_minutes": saved_plan.total_allocated_minutes,
            "summary": plan_data["summary"],
            "tasks": saved_plan.get_tasks(),
            "created_at": saved_plan.created_at.isoformat(),
            "updated_at": saved_plan.updated_at.isoformat()
        }
    }


@app.put("/study-plan/tasks/{task_id}/toggle")
def toggle_study_task(
    task_id: str,
    req: ToggleTaskRequest,
    current_student: Student = Depends(get_current_student),
    db: Session = Depends(get_db)
):
    verify_student_access(current_student, req.student_id)

    plan = (
        db.query(StudyPlan)
        .filter(StudyPlan.student_id == current_student.id)
        .order_by(StudyPlan.plan_date.desc(), StudyPlan.id.desc())
        .first()
    )

    if not plan:
        raise HTTPException(
            status_code=404,
            detail="No study plan found for this student."
        )

    tasks = plan.get_tasks()
    found = False

    for t in tasks:
        if t.get("id") == task_id:
            found = True
            if req.completed is not None:
                t["completed"] = bool(req.completed)
            else:
                t["completed"] = not t.get("completed", False)
            break

    if not found:
        raise HTTPException(
            status_code=404,
            detail=f"Task '{task_id}' was not found in the current study plan."
        )

    plan.tasks = json.dumps(tasks)
    plan.updated_at = datetime.now()
    db.commit()
    db.refresh(plan)

    return {
        "status": "success",
        "message": "Task completion updated!",
        "plan": {
            "id": plan.id,
            "plan_date": plan.plan_date.isoformat(),
            "target_minutes": plan.target_minutes,
            "total_allocated_minutes": plan.total_allocated_minutes,
            "tasks": plan.get_tasks(),
            "created_at": plan.created_at.isoformat(),
            "updated_at": plan.updated_at.isoformat()
        }
    }