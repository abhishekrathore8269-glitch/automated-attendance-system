"""
Teachers Management Routes
"""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError
from typing import List
import uuid

from backend.app.database.connection import get_db, hash_password
from backend.app.services.auth_service import get_current_user
from backend.app.models.models import Teacher, User, Subject
from backend.app.schemas.schemas import TeacherCreate, TeacherResponse

router = APIRouter(dependencies=[Depends(get_current_user)], prefix="/api/teachers", tags=["Teachers"])


@router.get("", response_model=List[TeacherResponse])
def get_teachers(db: Session = Depends(get_db)):
    teachers = db.query(Teacher).all()
    return teachers


@router.post("", response_model=TeacherResponse)
def create_teacher(data: TeacherCreate, db: Session = Depends(get_db), current_user=Depends(get_current_user)):
    if current_user.get("role") != "Admin":
        raise HTTPException(status_code=403, detail="Only administrators can create teacher accounts")
    t_id = data.teacher_id or f"TCH-{uuid.uuid4().hex[:8].upper()}"
    if db.query(Teacher).filter(Teacher.email == data.email).first():
        raise HTTPException(status_code=400, detail="Teacher with this email already exists")
    if bool(data.username) != bool(data.password):
        raise HTTPException(status_code=400, detail="Both username and password are required to create a login")

    user_id = None
    if data.username and data.password:
        if db.query(User).filter(User.username == data.username).first():
            raise HTTPException(status_code=400, detail="Username already exists")
        user_id = f"USR-{uuid.uuid4().hex[:8].upper()}"
        db.add(User(
            user_id=user_id, username=data.username,
            password_hash=hash_password(data.password), role="Teacher"
        ))

    teacher = Teacher(
        teacher_id=t_id, name=data.name, email=data.email,
        phone=data.phone, subject=data.subject, user_id=user_id
    )
    db.add(teacher)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="Teacher or username already exists")
    db.refresh(teacher)
    return teacher


@router.get("/{teacher_id}")
def get_teacher_profile(teacher_id: str, db: Session = Depends(get_db)):
    t = db.query(Teacher).filter(Teacher.teacher_id == teacher_id).first()
    if not t:
        raise HTTPException(status_code=404, detail="Teacher not found")

    subjects = db.query(Subject).filter(Subject.teacher_id == teacher_id).all()
    return {
        "teacher_id": t.teacher_id,
        "name": t.name,
        "email": t.email,
        "phone": t.phone,
        "subject": t.subject,
        "assigned_subjects": [s.subject_name for s in subjects],
        "assigned_classes": ["Class 8 - Section A", "Class 9 - Section A"]
    }
