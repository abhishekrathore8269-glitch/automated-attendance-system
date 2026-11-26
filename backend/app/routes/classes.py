"""
Classes Management Routes
"""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from typing import List

from backend.app.database.connection import get_db
from backend.app.services.auth_service import get_current_user
from backend.app.models.models import Class, Student
from backend.app.schemas.schemas import ClassCreate, ClassResponse

router = APIRouter(dependencies=[Depends(get_current_user)], prefix="/api/classes", tags=["Classes"])


@router.get("", response_model=List[ClassResponse])
def get_classes(db: Session = Depends(get_db)):
    classes = db.query(Class).all()
    res = []
    for c in classes:
        cnt = db.query(Student).filter(Student.class_id == c.class_id).count()
        res.append(ClassResponse(
            class_id=c.class_id,
            class_name=c.class_name,
            section=c.section,
            academic_year=c.academic_year,
            total_students=cnt
        ))
    return res


@router.post("", response_model=ClassResponse)
def create_class(data: ClassCreate, db: Session = Depends(get_db)):
    c_id = data.class_id or f"CLS-{data.class_name.replace(' ', '')}-{data.section}".upper()
    existing = db.query(Class).filter(Class.class_id == c_id).first()
    if existing:
        raise HTTPException(status_code=400, detail="Class ID already exists")

    new_class = Class(
        class_id=c_id,
        class_name=data.class_name,
        section=data.section,
        academic_year=data.academic_year
    )
    db.add(new_class)
    db.commit()
    db.refresh(new_class)
    return ClassResponse(
        class_id=new_class.class_id,
        class_name=new_class.class_name,
        section=new_class.section,
        academic_year=new_class.academic_year,
        total_students=0
    )


@router.get("/{class_id}")
def get_class_details(class_id: str, db: Session = Depends(get_db)):
    c = db.query(Class).filter(Class.class_id == class_id).first()
    if not c:
        raise HTTPException(status_code=404, detail="Class not found")

    students = db.query(Student).filter(Student.class_id == class_id).order_by(Student.roll_number).all()
    return {
        "class_id": c.class_id,
        "class_name": c.class_name,
        "section": c.section,
        "academic_year": c.academic_year,
        "students": [
            {
                "student_id": s.student_id,
                "name": s.name,
                "roll_number": s.roll_number,
                "parent_phone": s.parent_phone,
                "photo": s.photo,
                "qr_code_data": s.qr_code_data
            } for s in students
        ]
    }
