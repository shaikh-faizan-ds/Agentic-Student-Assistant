import hashlib
import secrets
from datetime import datetime, timedelta

from fastapi import Depends, HTTPException, Header, status
from sqlalchemy.orm import Session

from backend.database import SessionLocal
from backend.models import Student, StudentSession


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def generate_session_token() -> str:
    """Generate a cryptographically secure random session token."""
    return secrets.token_urlsafe(32)


def hash_token(raw_token: str) -> str:
    """Compute SHA-256 hash of the session token."""
    return hashlib.sha256(raw_token.strip().encode("utf-8")).hexdigest()


def create_student_session(db: Session, student_id: int, duration_days: int = 7) -> str:
    """
    Generate a new session token, store its hash and expiry in the database,
    and return the unhashed token once to the caller.
    """
    raw_token = generate_session_token()
    token_hash = hash_token(raw_token)
    now = datetime.now()
    expires_at = now + timedelta(days=duration_days)

    session = StudentSession(
        student_id=student_id,
        token_hash=token_hash,
        created_at=now,
        expires_at=expires_at,
        revoked_at=None
    )
    db.add(session)
    db.commit()
    db.refresh(session)
    return raw_token


def revoke_student_session(db: Session, raw_token: str) -> bool:
    """
    Revoke an active session token (used during logout).
    Returns True if session was revoked, False if not found or already revoked.
    """
    if not raw_token:
        return False
    token_hash = hash_token(raw_token)
    session = (
        db.query(StudentSession)
        .filter(StudentSession.token_hash == token_hash, StudentSession.revoked_at.is_(None))
        .first()
    )
    if session:
        session.revoked_at = datetime.now()
        db.commit()
        return True
    return False


def get_current_student(
    authorization: str | None = Header(None),
    db: Session = Depends(get_db)
) -> Student:
    """
    Central authentication dependency.
    Validates Bearer token, checks expiration and revocation,
    and returns the authenticated Student model.
    """
    if not authorization:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication token required.",
            headers={"WWW-Authenticate": "Bearer"}
        )

    parts = authorization.strip().split(" ", 1)
    if len(parts) != 2 or parts[0].lower() != "bearer":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authorization header format. Expected 'Bearer <token>'.",
            headers={"WWW-Authenticate": "Bearer"}
        )

    raw_token = parts[1].strip()
    if not raw_token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Session token cannot be empty.",
            headers={"WWW-Authenticate": "Bearer"}
        )

    token_hash = hash_token(raw_token)
    now = datetime.now()

    session = (
        db.query(StudentSession)
        .filter(StudentSession.token_hash == token_hash)
        .first()
    )

    if not session:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid session token.",
            headers={"WWW-Authenticate": "Bearer"}
        )

    if session.revoked_at is not None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Session token has been revoked / logged out.",
            headers={"WWW-Authenticate": "Bearer"}
        )

    if session.expires_at < now:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Session token has expired. Please log in again.",
            headers={"WWW-Authenticate": "Bearer"}
        )

    student = db.query(Student).filter(Student.id == session.student_id).first()
    if not student:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Student associated with this session was not found.",
            headers={"WWW-Authenticate": "Bearer"}
        )

    return student


def verify_student_access(current_student: Student, target_student_id: int | None = None) -> None:
    """
    Prevent IDOR: Ensures the authenticated student matches the target_student_id.
    """
    if target_student_id is not None and current_student.id != target_student_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access forbidden: You cannot access or modify another student's data."
        )
