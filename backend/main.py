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
from sqlalchemy import text, func
from sqlalchemy.orm import Session
from pydantic import BaseModel, EmailStr, Field

from backend.database import engine, Base, SessionLocal
from backend.models import (
    Student, StudyMaterial, QuestionHistory, QuizAttempt, PYQMaterial,
    Exam, StudyPlan, QuestionResponse, StudentSession,
    Conversation, ConversationMessage
)
from backend.auth import (
    create_student_session, revoke_student_session,
    get_current_student, verify_student_access
)
from backend.performance import calculate_performance
from backend.weak_topic import detect_weak_topics
from backend.recommendation import generate_recommendations
from backend.concept_analysis import detect_weak_concepts
from backend.study_planner import generate_adaptive_study_plan, update_study_plan_reactively
from rag.ai_quiz_generator import generate_ai_mcqs, generate_remedial_mcqs
from rag.rag_pipeline import (
    build_knowledge_base,
    build_multi_pdf_knowledge_base,
    ask_question,
    remove_from_knowledge_base_cache
)
from rag.pyq_analysis import analyze_pyq
from backend.agent_orchestrator import process_agent_request



load_dotenv()

app = FastAPI(title="Agentic AI-Powered Personalized Student Assistant")

frontend_url = os.getenv("FRONTEND_URL")
allowed_origins = [
    "http://localhost:5173",
    "http://127.0.0.1:5173",
    "http://localhost:5174",
    "http://127.0.0.1:5174",
]
if frontend_url:
    allowed_origins.append(frontend_url.rstrip("/"))

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_origin_regex=r"https://.*\.onrender\.com",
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
        "ALTER TABLE study_materials ADD COLUMN IF NOT EXISTS student_id INTEGER",
        "ALTER TABLE quiz_attempts ADD COLUMN IF NOT EXISTS difficulty VARCHAR(50) DEFAULT 'Mixed'"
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


class ConversationCreate(BaseModel):
    title: str | None = None
    subject: str | None = None
    material: str | None = None


class AskAIRequest(BaseModel):
    question: str
    material: str
    subject: str
    student_id: int | None = None
    conversation_id: int | None = None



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
    student = db.query(Student).filter(Student.id == current_student.id).first()
    if not student:
        raise HTTPException(status_code=404, detail="Student not found.")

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

        # Invalidate any cached FAISS knowledge bases for this student and subject
        try:
            remove_from_knowledge_base_cache(
                student_id=student.id,
                subject=subject
            )
        except Exception as cache_err:
            print(f"[WARN] Failed to clear knowledge base cache: {cache_err}")

        # Feature 3: Automatically recalculate study plan when study material is uploaded
        try:
            update_study_plan_reactively(
                student_id=student.id,
                db=db,
                trigger_event="material_upload"
            )
        except Exception as plan_err:
            print(f"[WARN] Failed to reactively update study plan on material upload: {plan_err}")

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


# ============================================================
# Feature 4: Persistent Conversational Memory Endpoints
# ============================================================

@app.post("/conversations")
def create_conversation(
    conv_data: ConversationCreate,
    current_student: Student = Depends(get_current_student),
    db: Session = Depends(get_db)
):
    """
    Create a new persistent conversation for the authenticated student.
    """
    now = datetime.now()
    title = (conv_data.title or "").strip() or "New Conversation"
    conversation = Conversation(
        student_id=current_student.id,
        title=title,
        subject=conv_data.subject.strip() if conv_data.subject else None,
        material=conv_data.material.strip() if conv_data.material else None,
        created_at=now,
        updated_at=now
    )
    db.add(conversation)
    db.commit()
    db.refresh(conversation)

    return {
        "status": "success",
        "conversation": {
            "id": conversation.id,
            "student_id": conversation.student_id,
            "title": conversation.title,
            "subject": conversation.subject,
            "material": conversation.material,
            "created_at": conversation.created_at.isoformat(),
            "updated_at": conversation.updated_at.isoformat(),
            "messages": []
        }
    }


@app.get("/conversations")
def list_conversations(
    current_student: Student = Depends(get_current_student),
    db: Session = Depends(get_db)
):
    """
    List all conversations belonging to the authenticated student,
    ordered by latest update.
    """
    conversations = (
        db.query(Conversation)
        .filter(Conversation.student_id == current_student.id)
        .order_by(Conversation.updated_at.desc())
        .all()
    )

    conv_list = []
    for c in conversations:
        # Fetch last message preview
        last_msg = (
            db.query(ConversationMessage)
            .filter(ConversationMessage.conversation_id == c.id)
            .order_by(ConversationMessage.id.desc())
            .first()
        )
        msg_count = (
            db.query(ConversationMessage)
            .filter(ConversationMessage.conversation_id == c.id)
            .count()
        )
        conv_list.append({
            "id": c.id,
            "student_id": c.student_id,
            "title": c.title,
            "subject": c.subject,
            "material": c.material,
            "message_count": msg_count,
            "last_message": last_msg.content[:80] if last_msg else None,
            "created_at": c.created_at.isoformat(),
            "updated_at": c.updated_at.isoformat()
        })

    return {
        "status": "success",
        "conversations": conv_list
    }


@app.get("/conversations/{conversation_id}")
def get_conversation_details(
    conversation_id: int,
    current_student: Student = Depends(get_current_student),
    db: Session = Depends(get_db)
):
    """
    Retrieve full conversation and all its messages.
    Enforces student isolation: rejects cross-student access with 403.
    """
    conversation = (
        db.query(Conversation)
        .filter(Conversation.id == conversation_id)
        .first()
    )

    if conversation is None:
        raise HTTPException(status_code=404, detail="Conversation not found.")

    if conversation.student_id != current_student.id:
        raise HTTPException(
            status_code=403,
            detail="Forbidden: You cannot access another student's conversation."
        )

    messages = (
        db.query(ConversationMessage)
        .filter(ConversationMessage.conversation_id == conversation.id)
        .order_by(ConversationMessage.created_at.asc(), ConversationMessage.id.asc())
        .all()
    )

    return {
        "status": "success",
        "conversation": {
            "id": conversation.id,
            "student_id": conversation.student_id,
            "title": conversation.title,
            "subject": conversation.subject,
            "material": conversation.material,
            "created_at": conversation.created_at.isoformat(),
            "updated_at": conversation.updated_at.isoformat(),
            "messages": [
                {
                    "id": m.id,
                    "conversation_id": m.conversation_id,
                    "role": m.role,
                    "content": m.content,
                    "created_at": m.created_at.isoformat()
                }
                for m in messages
            ]
        }
    }


@app.delete("/conversations/{conversation_id}")
def delete_conversation(
    conversation_id: int,
    current_student: Student = Depends(get_current_student),
    db: Session = Depends(get_db)
):
    """
    Delete a conversation and its messages.
    Enforces student isolation: rejects cross-student deletion with 403.
    """
    conversation = (
        db.query(Conversation)
        .filter(Conversation.id == conversation_id)
        .first()
    )

    if conversation is None:
        raise HTTPException(status_code=404, detail="Conversation not found.")

    if conversation.student_id != current_student.id:
        raise HTTPException(
            status_code=403,
            detail="Forbidden: You cannot delete another student's conversation."
        )

    # Delete all associated messages first
    db.query(ConversationMessage).filter(ConversationMessage.conversation_id == conversation.id).delete()
    db.delete(conversation)
    db.commit()

    return {
        "status": "success",
        "message": "Conversation deleted successfully."
    }


class AgentAskPayload(BaseModel):
    question: str | None = None
    subject: str | None = None
    student_id: int | None = None
    conversation_id: int | None = None


@app.post("/agent/ask")
def agent_orchestrator_ask(
    question: str | None = None,
    subject: str | None = None,
    student_id: int | None = None,
    conversation_id: int | None = None,
    payload: AgentAskPayload | None = None,
    current_student: Student = Depends(get_current_student),
    db: Session = Depends(get_db)
):
    """
    Feature 5: Agentic AI Orchestration Endpoint
    Coordinates multi-tool academic capabilities based on student's natural-language query.
    Enforces server-side authenticated student identity and isolation.
    """
    q = (payload.question if payload and payload.question else question) or ""
    q = q.strip()
    if not q:
        raise HTTPException(status_code=400, detail="Question is required.")

    s_id = (payload.student_id if payload and payload.student_id is not None else student_id)
    if s_id is not None:
        verify_student_access(current_student, s_id)

    subj = (payload.subject if payload and payload.subject else subject)
    if subj:
        subj = subj.strip()
        student_subjects = [
            item.strip()
            for item in (current_student.get_subjects() or [])
            if item and item.strip()
        ]
        if student_subjects:
            matched = next((s for s in student_subjects if s.lower() == subj.lower()), None)
            if matched:
                subj = matched

    conv_id = (payload.conversation_id if payload and payload.conversation_id is not None else conversation_id)

    try:
        result = process_agent_request(
            query=q,
            student_id=current_student.id,
            db=db,
            active_subject=subj,
            conversation_id=conv_id
        )
        return result
    except PermissionError as pe:
        raise HTTPException(status_code=403, detail=str(pe))
    except ValueError as ve:
        raise HTTPException(status_code=404, detail=str(ve))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Agent orchestration failed: {e}")


@app.post("/ask-ai")
def ask_ai(
    question: str,
    subject: str,
    material: str | None = None,
    student_id: int | None = None,
    conversation_id: int | None = None,
    current_student: Student = Depends(get_current_student),
    db: Session = Depends(get_db)
):
    if student_id is not None:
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

    # Retrieve all study materials belonging to the authenticated student for this subject
    subject_materials = (
        db.query(StudyMaterial)
        .filter(
            StudyMaterial.student_id == student.id,
            func.lower(func.trim(StudyMaterial.subject)) == subject.lower()
        )
        .all()
    )

    if not subject_materials:
        raise HTTPException(
            status_code=404,
            detail=f"No study materials uploaded for {subject}. Please upload study materials first."
        )

    # If material was explicitly supplied (legacy or targeted test mode):
    selected_material = None
    if material and material.strip():
        material_clean = material.strip()
        # Ensure that if student provided a material, it belongs to this student
        material_in_db = (
            db.query(StudyMaterial)
            .filter(
                StudyMaterial.student_id == student.id,
                StudyMaterial.filename == material_clean
            )
            .first()
        )
        if material_in_db is None:
            raise HTTPException(
                status_code=404,
                detail="This study material does not belong to the logged-in student."
            )
        if material_in_db.subject.strip().lower() != subject.lower():
            raise HTTPException(
                status_code=400,
                detail="The selected study material is assigned to a different subject."
            )
        selected_material = material_in_db
        materials_to_index = [material_in_db]
        active_material_name = material_clean
    else:
        materials_to_index = subject_materials
        active_material_name = f"All {subject} Materials ({len(subject_materials)} PDFs)"

    # Convert to detached-safe plain objects/dicts before any transaction commit
    materials_info = [
        {
            "id": m.id,
            "filename": m.filename,
            "path": m.path,
            "pages": m.pages,
            "subject": m.subject,
            "student_id": m.student_id
        }
        for m in materials_to_index
    ]

    # Validate or create conversation for conversational memory
    conversation = None
    conversation_history_list = []
    now = datetime.now()

    if conversation_id is not None:
        conversation = (
            db.query(Conversation)
            .filter(Conversation.id == conversation_id)
            .first()
        )
        if conversation is None:
            raise HTTPException(status_code=404, detail="Conversation not found.")
        if conversation.student_id != student.id:
            raise HTTPException(
                status_code=403,
                detail="Forbidden: You cannot access another student's conversation."
            )

        # Retrieve last 10 messages from this conversation for context window limit
        recent_messages = (
            db.query(ConversationMessage)
            .filter(ConversationMessage.conversation_id == conversation.id)
            .order_by(ConversationMessage.id.desc())
            .limit(10)
            .all()
        )
        # Reverse to chronological order
        recent_messages.reverse()
        conversation_history_list = [
            {"role": m.role, "content": m.content}
            for m in recent_messages
        ]
    else:
        # Create a new conversation if none was specified
        # Generate an intelligent initial title from the question
        title_words = question.strip().split()
        title = " ".join(title_words[:6]) + ("..." if len(title_words) > 6 else "")
        conversation = Conversation(
            student_id=student.id,
            title=title or "New Conversation",
            subject=subject,
            material=active_material_name,
            created_at=now,
            updated_at=now
        )
        db.add(conversation)
        db.commit()
        db.refresh(conversation)

    try:
        # Build unified multi-PDF FAISS knowledge base across all permitted materials
        if len(materials_info) == 1 and selected_material:
            store = build_knowledge_base(materials_info[0]["path"])
        else:
            store = build_multi_pdf_knowledge_base(
                materials_list=materials_info,
                student_id=student.id,
                subject=subject
            )

        # Ask question with retrieved chunks, unit-level ranking, and conversation history
        result = ask_question(
            store,
            question,
            conversation_history=conversation_history_list,
            filter_metadata={"student_id": student.id, "subject": subject}
        )
        answer = result["answer"]

        # 1. Save in existing question_history for backwards compatibility
        history = QuestionHistory(
            student_id=student.id,
            question=question,
            answer=answer,
            material=active_material_name,
            created_at=now.isoformat()
        )
        db.add(history)

        # 2. Save user message and assistant message in conversation
        user_msg = ConversationMessage(
            conversation_id=conversation.id,
            student_id=student.id,
            role="user",
            content=question,
            created_at=now
        )
        db.add(user_msg)

        assistant_msg = ConversationMessage(
            conversation_id=conversation.id,
            student_id=student.id,
            role="assistant",
            content=answer,
            created_at=now
        )
        db.add(assistant_msg)

        # 3. Update conversation timestamp and title if it was generic
        conversation.updated_at = now
        if conversation.title == "New Conversation":
            title_words = question.strip().split()
            conversation.title = " ".join(title_words[:6]) + ("..." if len(title_words) > 6 else "")

        db.commit()
        db.refresh(history)
        db.refresh(conversation)

        return {
            "status": "success",
            "material": active_material_name,
            "subject": subject,
            "question": result["question"],
            "answer": answer,
            "sources": result["sources"],
            "source_materials": result.get("source_materials", []),
            "source_citations": result.get("source_citations", []),
            "history_id": history.id,
            "conversation_id": conversation.id,
            "conversation_title": conversation.title
        }

    except ValueError as e:
        db.rollback()
        raise HTTPException(status_code=404, detail=str(e))
    except HTTPException:
        db.rollback()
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
    number_of_questions: int = 5,
    difficulty: str = "Mixed",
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

        # Retrieve student's recent questions to avoid repeating them
        recent_responses = (
            db.query(QuestionResponse)
            .filter(QuestionResponse.student_id == student.id)
            .order_by(QuestionResponse.created_at.desc())
            .limit(15)
            .all()
        )
        past_questions = [r.question_text for r in recent_responses if r.question_text]

        # Enforce bounds on question count
        safe_q_count = max(1, min(int(number_of_questions), 30))

        questions = generate_ai_mcqs(
            all_text,
            number_of_questions=safe_q_count,
            difficulty=difficulty,
            past_questions=past_questions
        )

        # Attach subject while preserving specific subtopics
        for question in questions:
            question["subject"] = subject
            if not question.get("topic") or question.get("topic") == "Unknown":
                question["topic"] = subject

        return {
            "status": "success",
            "student_id": student.id,
            "material": material,
            "subject": subject,
            "number_of_questions": len(questions),
            "difficulty": difficulty,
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
    difficulty: str | None = None,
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
        difficulty=difficulty or "Mixed",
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

    # Generate multi-signal recommendations with updated student context
    student_ctx = build_student_recommendation_context(student_id, db)
    recommendations = generate_recommendations(
        weak_topics,
        context=student_ctx
    )

    # Feature 3: Automatically recalculate adaptive study plan following quiz submission
    updated_plan_record = None
    try:
        updated_plan_record = update_study_plan_reactively(
            student_id=student_id,
            db=db,
            trigger_event="quiz_submission"
        )
    except Exception as plan_err:
        print(f"[WARN] Failed to reactively update study plan on quiz submission: {plan_err}")

    return {
        "status": "success",
        "student_id": student_id,
        "attempt_id": quiz_attempt.id,
        "performance": performance,
        "weak_topics": weak_topics,
        "recommendations": recommendations,
        "weak_concepts": weak_concepts,
        "question_responses": question_responses_payload,
        "study_plan": {
            "id": updated_plan_record.id,
            "tasks": updated_plan_record.get_tasks(),
            "target_minutes": updated_plan_record.target_minutes,
            "total_allocated_minutes": updated_plan_record.total_allocated_minutes,
            "updated_at": updated_plan_record.updated_at.isoformat()
        } if updated_plan_record else None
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
                "difficulty": getattr(attempt, "difficulty", "Mixed") or "Mixed",
                "attempted_at": attempt.attempted_at.isoformat()
            }
            for attempt in attempts
        ]
    }


def build_student_recommendation_context(student_id: int, db: Session) -> dict:
    """
    Collects rich, multi-signal academic context belonging strictly to the authenticated student:
    1. Overall quiz attempts and score trends
    2. Subject-wise and topic-wise breakdown
    3. Repeated mistakes and learning gaps (from QuestionResponse)
    4. Upcoming exams (from Exam)
    5. Available study materials (from StudyMaterial)
    6. PYQ analysis keywords (from PYQMaterial)
    7. Active study plan tasks (from StudyPlan)
    """
    from datetime import date
    today = date.today()

    # 1. Past quiz attempts
    attempts = (
        db.query(QuizAttempt)
        .filter(QuizAttempt.student_id == student_id)
        .order_by(QuizAttempt.attempted_at.desc())
        .all()
    )

    total_attempts = len(attempts)
    avg_score = round(sum(a.score_percentage for a in attempts) / total_attempts, 1) if total_attempts > 0 else 0.0

    # Trend calculation
    trend = "neutral"
    if total_attempts >= 2:
        recent_half = attempts[:len(attempts)//2]
        older_half = attempts[len(attempts)//2:]
        rec_avg = sum(a.score_percentage for a in recent_half) / len(recent_half)
        old_avg = sum(a.score_percentage for a in older_half) / len(older_half)
        if rec_avg > old_avg + 5:
            trend = "improving"
        elif rec_avg < old_avg - 5:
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

    # 2. Mistakes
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

    # 3. Upcoming exams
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

    # 4. Study materials
    materials = (
        db.query(StudyMaterial)
        .filter(StudyMaterial.student_id == student_id)
        .all()
    )
    materials_payload = [
        {
            "id": mat.id,
            "subject": mat.subject,
            "filename": mat.filename
        }
        for mat in materials
    ]

    # 5. PYQ materials
    pyqs = (
        db.query(PYQMaterial)
        .filter(PYQMaterial.student_id == student_id)
        .all()
    )
    pyq_insights = []
    for p in pyqs[:3]:
        kw_list = []
        if p.extracted_text:
            try:
                analysis = analyze_pyq(p.extracted_text[:10000])
                kw_list = [item[0] for item in analysis.get("important_keywords", [])[:4]]
            except Exception:
                pass
        pyq_insights.append({
            "subject": p.subject,
            "filename": p.filename,
            "keywords": kw_list
        })

    # 6. Study plan tasks
    plan_record = (
        db.query(StudyPlan)
        .filter(StudyPlan.student_id == student_id, StudyPlan.plan_date == today)
        .first()
    )
    plan_tasks = plan_record.get_tasks() if plan_record else []

    return {
        "has_activity": total_attempts > 0 or len(mistakes_payload) > 0 or len(upcoming_exams_payload) > 0 or len(materials_payload) > 0,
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
        "pyq_insights": pyq_insights,
        "study_plan_tasks": plan_tasks
    }


@app.get("/recommendations")
def get_student_recommendations(
    student_id: int | None = None,
    current_student: Student = Depends(get_current_student),
    db: Session = Depends(get_db)
):
    """
    Feature 2: Multi-signal, AI-powered personalized study recommendations.
    Synthesizes the student's actual performance history, weak topics, mistakes, exams, and materials.
    """
    verify_student_access(current_student, student_id)
    student = current_student

    # Build rich context from authenticated student's database records
    context = build_student_recommendation_context(student.id, db)

    # Detect weak topics from past quiz attempts or question responses
    topic_attempts = {}
    q_responses = (
        db.query(QuestionResponse)
        .filter(QuestionResponse.student_id == student.id)
        .all()
    )
    for qr in q_responses:
        t_name = qr.topic or qr.subject or "General"
        if t_name not in topic_attempts:
            topic_attempts[t_name] = {"correct": 0, "attempted": 0}
        topic_attempts[t_name]["attempted"] += 1
        if qr.is_correct:
            topic_attempts[t_name]["correct"] += 1

    topic_performance = {}
    for t_name, data in topic_attempts.items():
        if data["attempted"] > 0:
            score = round((data["correct"] / data["attempted"]) * 100, 1)
            topic_performance[t_name] = {
                "score_percentage": score,
                "attempted": data["attempted"],
                "correct": data["correct"]
            }

    weak_topics = detect_weak_topics(topic_performance, threshold=60.0)

    # If no question-level topic data exists yet, check subject-level scores from QuizAttempts
    if not weak_topics and context.get("subject_breakdown"):
        for subj, s_data in context["subject_breakdown"].items():
            if s_data["avg_score"] < 60.0:
                weak_topics.append({
                    "topic": subj,
                    "subject": subj,
                    "score_percentage": s_data["avg_score"],
                    "status": "Weak"
                })

    recs = generate_recommendations(weak_topics, context=context)

    return {
        "status": "success",
        "student_id": student.id,
        "total_recommendations": len(recs),
        "source": recs[0].get("source") if recs else "none",
        "recommendations": recs,
        "weak_topics": weak_topics,
        "context_summary": {
            "total_quizzes": context["overall_quizzes"]["total_attempts"],
            "total_mistakes": len(context["mistakes"]),
            "upcoming_exams": len(context["upcoming_exams"]),
            "study_materials": len(context["study_materials"])
        }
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

@app.post("/generate-remedial-quiz")
def generate_remedial_quiz(
    student_id: int | None = None,
    subject: str | None = None,
    number_of_questions: int = 5,
    difficulty: str = "Mixed",
    current_student: Student = Depends(get_current_student),
    db: Session = Depends(get_db)
):
    """
    Generate an intelligent remedial quiz tailored to the student's actual learning gaps
    and repeated mistakes across their past quiz attempts.
    Supports configurable question count (5-30) and difficulty levels.
    """
    verify_student_access(current_student, student_id)
    student = current_student

    # Query all incorrect responses for this student
    query = db.query(QuestionResponse).filter(
        QuestionResponse.student_id == student.id,
        QuestionResponse.is_correct == False
    )

    if subject and subject.strip():
        query = query.filter(QuestionResponse.subject.ilike(f"%{subject.strip()}%"))

    mistakes = query.order_by(QuestionResponse.created_at.desc()).all()

    if not mistakes:
        return {
            "status": "empty",
            "message": "Congratulations! You have no recorded incorrect answers. Take standard quizzes or study new materials to challenge yourself.",
            "questions": [],
            "subject": subject or "General",
            "number_of_questions": 0,
            "difficulty": difficulty,
            "weak_topics": []
        }

    # Group mistakes by topic and subject to calculate frequency
    topic_mistake_counts = {}
    for m in mistakes:
        key = (m.subject or "General", m.topic or "General")
        topic_mistake_counts[key] = topic_mistake_counts.get(key, 0) + 1

    # Query student's past quiz attempts to check performance scores
    quiz_query = db.query(QuizAttempt).filter(QuizAttempt.student_id == student.id)
    if subject and subject.strip():
        quiz_query = quiz_query.filter(QuizAttempt.subject.ilike(f"%{subject.strip()}%"))
    recent_attempts = quiz_query.all()

    # Calculate average score per subject
    subj_scores = {}
    for qa in recent_attempts:
        s_norm = (qa.subject or "General").strip().lower()
        subj_scores.setdefault(s_norm, []).append(qa.score_percentage)

    # Build prioritized weak topics list
    prioritized_weak_topics = []
    for (s_name, t_name), m_count in sorted(topic_mistake_counts.items(), key=lambda x: x[1], reverse=True):
        scores = subj_scores.get(s_name.lower(), [50.0])
        avg_score = round(sum(scores) / len(scores), 1)
        prioritized_weak_topics.append({
            "subject": s_name,
            "topic": t_name,
            "mistake_count": m_count,
            "score_percentage": avg_score
        })

    # Prepare input for Gemini remedial generator
    past_mistakes_payload = [
        {
            "id": m.id,
            "question_text": m.question_text,
            "selected_answer": m.selected_answer,
            "correct_answer": m.correct_answer,
            "subject": m.subject,
            "topic": m.topic
        }
        for m in mistakes
    ]

    safe_q_count = max(1, min(int(number_of_questions), 30))

    try:
        remedial_questions = generate_remedial_mcqs(
            weak_topics_summary=prioritized_weak_topics,
            past_mistakes=past_mistakes_payload,
            number_of_questions=safe_q_count,
            difficulty=difficulty
        )
    except Exception as e:
        print(f"[WARN] Gemini remedial quiz generation fell back to deterministic generator: {e}")
        remedial_questions = []
        target_sub = prioritized_weak_topics[0]["subject"] if prioritized_weak_topics else (subject or "General")
        for idx in range(1, safe_q_count + 1):
            ref_idx = (idx - 1) % len(past_mistakes_payload) if past_mistakes_payload else 0
            m = past_mistakes_payload[ref_idx] if past_mistakes_payload else {}
            top_name = m.get("topic") or target_sub
            corr_ans = m.get("correct_answer") or f"Core concept of {top_name}"
            sel_ans = m.get("selected_answer") or "Alternative Option A"
            remedial_questions.append({
                "question_number": idx,
                "question": f"Review Drill {idx} on {top_name}: {m.get('question_text', f'Mastery concept in {top_name}')}",
                "options": [
                    corr_ans,
                    sel_ans if sel_ans != corr_ans else "Alternative Concept B",
                    "Alternative Concept C",
                    "Alternative Concept D"
                ],
                "correct_answer": corr_ans,
                "explanation": f"The correct answer is {corr_ans}. Review your notes on {top_name}.",
                "subject": m.get("subject", target_sub),
                "topic": top_name,
                "difficulty": difficulty
            })

    target_subject = prioritized_weak_topics[0]["subject"] if prioritized_weak_topics else (subject or "General")

    return {
        "status": "success",
        "student_id": student.id,
        "subject": target_subject,
        "is_remedial": True,
        "total_questions": len(remedial_questions),
        "number_of_questions": len(remedial_questions),
        "difficulty": difficulty,
        "questions": remedial_questions,
        "weak_topics": prioritized_weak_topics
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

    # Feature 3: Automatically recalculate study plan when PYQ is uploaded
    try:
        update_study_plan_reactively(
            student_id=student.id,
            db=db,
            trigger_event="pyq_upload"
        )
    except Exception as plan_err:
        print(f"[WARN] Failed to reactively update study plan on PYQ upload: {plan_err}")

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

    # Feature 3: Automatically recalculate study plan when an exam is scheduled
    try:
        update_study_plan_reactively(
            student_id=current_student.id,
            db=db,
            trigger_event="exam_create"
        )
    except Exception as plan_err:
        print(f"[WARN] Failed to reactively update study plan on exam create: {plan_err}")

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

    # Feature 3: Automatically recalculate study plan when an exam is updated
    try:
        update_study_plan_reactively(
            student_id=current_student.id,
            db=db,
            trigger_event="exam_update"
        )
    except Exception as plan_err:
        print(f"[WARN] Failed to reactively update study plan on exam update: {plan_err}")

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

    # Feature 3: Automatically recalculate study plan when an exam is deleted
    try:
        update_study_plan_reactively(
            student_id=current_student.id,
            db=db,
            trigger_event="exam_delete"
        )
    except Exception as plan_err:
        print(f"[WARN] Failed to reactively update study plan on exam delete: {plan_err}")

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