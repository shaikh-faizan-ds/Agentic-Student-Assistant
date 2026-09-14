import os
import fitz

from fastapi import UploadFile, File
from fastapi import FastAPI, Depends, HTTPException
from sqlalchemy import text
from sqlalchemy.orm import Session
from pydantic import BaseModel, EmailStr

from backend.database import engine, Base, SessionLocal
from backend.models import Student

app = FastAPI(
    title="Agentic AI-Powered Personalized Student Assistant"
)

# Create database tables
Base.metadata.create_all(bind=engine)


# -----------------------------
# Database Session
# -----------------------------
def get_db():
    db = SessionLocal()

    try:
        yield db
    finally:
        db.close()


# -----------------------------
# Student Request Model
# -----------------------------
class StudentCreate(BaseModel):
    name: str
    email: EmailStr
    course: str
    semester: int
    academic_goal: str | None = None


# -----------------------------
# Home
# -----------------------------
@app.get("/")
def home():
    return {
        "message": "Agentic AI Student Assistant API is running!"
    }


# -----------------------------
# Test Database
# -----------------------------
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
        return {
            "status": "error",
            "message": str(e)
        }


# -----------------------------
# Create Student
# -----------------------------
@app.post("/students")
def create_student(
    student: StudentCreate,
    db: Session = Depends(get_db)
):
    existing_student = (
        db.query(Student)
        .filter(Student.email == student.email)
        .first()
    )

    if existing_student:
        raise HTTPException(
            status_code=400,
            detail="A student with this email already exists."
        )

    new_student = Student(
        name=student.name,
        email=student.email,
        course=student.course,
        semester=student.semester,
        academic_goal=student.academic_goal
    )

    db.add(new_student)
    db.commit()
    db.refresh(new_student)

    return {
        "status": "success",
        "message": "Student onboarded successfully!",
        "student": {
            "id": new_student.id,
            "name": new_student.name,
            "email": new_student.email,
            "course": new_student.course,
            "semester": new_student.semester,
            "academic_goal": new_student.academic_goal
        }
    }


# -----------------------------
# Get All Students
# -----------------------------
@app.get("/students")
def get_students(db: Session = Depends(get_db)):
    students = db.query(Student).all()

    return {
        "count": len(students),
        "students": students
    }
@app.post("/upload-material")
async def upload_material(file: UploadFile = File(...)):

    # Check file type
    if not file.filename.lower().endswith(".pdf"):
        raise HTTPException(
            status_code=400,
            detail="Only PDF files are allowed."
        )

    # Create uploads folder
    os.makedirs("uploads", exist_ok=True)

    # Save uploaded PDF
    file_path = os.path.join("uploads", file.filename)

    file_content = await file.read()

    with open(file_path, "wb") as buffer:
        buffer.write(file_content)

    # Extract text from PDF
    document = fitz.open(file_path)

    extracted_text = ""

    for page in document:
        extracted_text += page.get_text()

    document.close()

    return {
        "status": "success",
        "message": "Study material uploaded successfully!",
        "filename": file.filename,
        "pages": len(fitz.open(file_path)),
        "text_length": len(extracted_text),
        "text_preview": extracted_text[:500]
    }