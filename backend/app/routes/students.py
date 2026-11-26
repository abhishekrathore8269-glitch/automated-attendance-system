"""
Students Management Routes
"""
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session
from typing import List, Optional
import os
import uuid

from backend.app.database.connection import get_db, generate_student_assets, BASE_DIR
from backend.app.services.auth_service import get_current_user
from backend.app.models.models import Student, Class, Attendance
from backend.app.schemas.schemas import StudentCreate, StudentResponse
from ml.face_recognition.face_engine import face_engine

router = APIRouter(dependencies=[Depends(get_current_user)], prefix="/api/students", tags=["Students"])


@router.get("", response_model=List[StudentResponse])
def get_students(class_id: Optional[str] = None, db: Session = Depends(get_db)):
    query = db.query(Student)
    if class_id:
        query = query.filter(Student.class_id == class_id)
    return query.order_by(Student.roll_number).all()


@router.post("", response_model=StudentResponse)
def create_student(data: StudentCreate, db: Session = Depends(get_db)):
    s_id = data.student_id or f"ST{uuid.uuid4().hex[:5].upper()}"
    existing = db.query(Student).filter(Student.student_id == s_id).first()
    if existing:
        raise HTTPException(status_code=400, detail="Student ID already exists")

    school_class = db.query(Class).filter(Class.class_id == data.class_id).first()
    if not school_class:
        raise HTTPException(status_code=404, detail="Class not found")
    if data.section != school_class.section:
        raise HTTPException(status_code=400, detail="Student section must match the selected class")

    existing_roll = db.query(Student).filter(
        Student.class_id == data.class_id,
        Student.roll_number == data.roll_number
    ).first()
    if existing_roll:
        raise HTTPException(status_code=400, detail="Roll number already exists in this class")

    # Generate QR Code & Photo
    _, photo_url, qr_data = generate_student_assets(s_id, data.name, data.class_id)

    student = Student(
        student_id=s_id,
        name=data.name,
        roll_number=data.roll_number,
        class_id=data.class_id,
        section=data.section,
        parent_phone=data.parent_phone,
        photo=photo_url,
        qr_code_data=qr_data
    )
    db.add(student)
    db.commit()
    db.refresh(student)
    return student


@router.get("/{student_id}")
def get_student_detail(student_id: str, db: Session = Depends(get_db)):
    student = db.query(Student).filter(Student.student_id == student_id).first()
    if not student:
        raise HTTPException(status_code=404, detail="Student not found")

    # Attendance stats
    records = db.query(Attendance).filter(Attendance.student_id == student_id).all()
    total = len(records)
    present = sum(1 for r in records if r.status in ("Present", "Late"))
    pct = round((present / total) * 100, 1) if total > 0 else 0.0

    return {
        "student_id": student.student_id,
        "name": student.name,
        "roll_number": student.roll_number,
        "class_id": student.class_id,
        "section": student.section,
        "parent_phone": student.parent_phone,
        "photo": student.photo,
        "qr_code_data": student.qr_code_data,
        "total_days": total,
        "present_days": present,
        "attendance_percentage": pct
    }


@router.get("/{student_id}/qr")
def get_student_qr_image(student_id: str):
    file_path = os.path.join(BASE_DIR, "frontend", "static", "qrcodes", f"{student_id}_qr.png")
    if not os.path.exists(file_path):
        raise HTTPException(status_code=404, detail="QR Code image not found")
    return FileResponse(file_path, media_type="image/png")


@router.post("/{student_id}/photo")
async def upload_student_photo(student_id: str, file: UploadFile = File(...), db: Session = Depends(get_db)):
    student = db.query(Student).filter(Student.student_id == student_id).first()
    if not student:
        raise HTTPException(status_code=404, detail="Student not found")

    photos_dir = os.path.join(BASE_DIR, "frontend", "static", "photos")
    os.makedirs(photos_dir, exist_ok=True)
    filename = f"{student_id}_{file.filename}"
    file_path = os.path.join(photos_dir, filename)

    contents = await file.read()
    with open(file_path, "wb") as f:
        f.write(contents)

    student.photo = f"/static/photos/{filename}"

    # Extract and store face embedding using OpenCV
    try:
        import cv2
        import numpy as np
        nparr = np.frombuffer(contents, np.uint8)
        img = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
        if img is not None:
            emb = face_engine.extract_face_embedding(img)
            if emb is not None:
                student.face_embedding = face_engine.embedding_to_string(emb)
    except Exception as e:
        print(f"[WARN] Could not compute face embedding: {e}")

    db.commit()
    return {"message": "Photo uploaded successfully", "photo_url": student.photo}
