"""
Attendance Recording & Verification Routes
Supports QR Code scan, Face Recognition matching, manual roster entry, and session analytics.
"""
from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import PlainTextResponse
from sqlalchemy.orm import Session
from datetime import datetime, date, time, timezone
from typing import List, Optional
import json
import uuid
import io
import csv

from backend.app.database.connection import get_db
from backend.app.services.auth_service import get_current_user
from backend.app.models.models import Attendance, Student, Class
from backend.app.schemas.schemas import (
    AttendanceRecordCreate,
    AttendanceBatchCreate,
    QRScanRequest,
    FaceScanRequest,
    AttendanceResponse,
    ClassSessionSummary
)
from backend.app.services.ai_service import ai_service

router = APIRouter(dependencies=[Depends(get_current_user)], prefix="/api/attendance", tags=["Attendance"])


@router.get("", response_model=List[AttendanceResponse])
def get_attendance(
    class_id: Optional[str] = None,
    target_date: Optional[date] = None,
    student_id: Optional[str] = None,
    db: Session = Depends(get_db)
):
    query = db.query(Attendance)
    if class_id:
        query = query.filter(Attendance.class_id == class_id)
    if target_date:
        query = query.filter(Attendance.date == target_date)
    if student_id:
        query = query.filter(Attendance.student_id == student_id)

    records = query.order_by(Attendance.time.desc()).all()
    results = []
    for r in records:
        s = r.student
        results.append(AttendanceResponse(
            attendance_id=r.attendance_id,
            student_id=r.student_id,
            student_name=s.name if s else "Unknown",
            roll_number=s.roll_number if s else "",
            class_id=r.class_id,
            date=r.date,
            time=r.time,
            status=r.status,
            attendance_method=r.attendance_method,
            sync_status=r.sync_status,
            synced_at=r.synced_at
        ))
    return results


@router.post("/record", response_model=AttendanceResponse)
def record_attendance(data: AttendanceRecordCreate, db: Session = Depends(get_db)):
    rec_date = data.date or date.today()
    rec_time = data.time or datetime.now().time()

    student = db.query(Student).filter(Student.student_id == data.student_id).first()
    if not student:
        raise HTTPException(status_code=404, detail="Student not found")

    school_class = db.query(Class).filter(Class.class_id == data.class_id).first()
    if not school_class or student.class_id != data.class_id:
        raise HTTPException(status_code=400, detail="Student does not belong to the selected class")

    # Check for existing record on that date (duplicate prevention within same session)
    existing = db.query(Attendance).filter(
        Attendance.student_id == data.student_id,
        Attendance.class_id == data.class_id,
        Attendance.date == rec_date
    ).first()

    if existing:
        existing.status = data.status
        existing.time = rec_time
        existing.attendance_method = data.attendance_method
        existing.sync_status = data.sync_status
        db.commit()
        db.refresh(existing)
        target_rec = existing
    else:
        target_rec = Attendance(
            attendance_id=f"ATT-{uuid.uuid4().hex[:8].upper()}",
            student_id=data.student_id,
            class_id=data.class_id,
            date=rec_date,
            time=rec_time,
            status=data.status,
            attendance_method=data.attendance_method,
            sync_status=data.sync_status,
            synced_at=datetime.now(timezone.utc).replace(tzinfo=None) if data.sync_status == "Synced" else None
        )
        db.add(target_rec)
        db.commit()
        db.refresh(target_rec)

    return AttendanceResponse(
        attendance_id=target_rec.attendance_id,
        student_id=target_rec.student_id,
        student_name=student.name,
        roll_number=student.roll_number,
        class_id=target_rec.class_id,
        date=target_rec.date,
        time=target_rec.time,
        status=target_rec.status,
        attendance_method=target_rec.attendance_method,
        sync_status=target_rec.sync_status,
        synced_at=target_rec.synced_at
    )


@router.post("/scan-qr")
def scan_qr_code(data: QRScanRequest, db: Session = Depends(get_db)):
    """
    Decodes scanned QR data payload or student ID, validates enrolled student,
    and marks attendance immediately. Prevents duplicates in the same session.
    """
    raw_content = data.qr_content.strip()
    student_id = raw_content
    qr_class_id = None

    # Check if raw_content is JSON formatted QR
    if raw_content.startswith("{") and raw_content.endswith("}"):
        try:
            parsed = json.loads(raw_content)
            student_id = parsed.get("student_id", student_id)
            qr_class_id = parsed.get("class_id")
        except Exception:
            pass

    student = db.query(Student).filter(Student.student_id == student_id).first()
    if not student:
        raise HTTPException(status_code=404, detail=f"No enrolled student found with ID: {student_id}")

    target_date = data.date or date.today()
    current_time = datetime.now().time()
    if student.class_id != data.class_id or (raw_content.startswith("{") and qr_class_id and qr_class_id != data.class_id):
        raise HTTPException(status_code=400, detail="QR code student does not belong to the selected class")

    existing = db.query(Attendance).filter(
        Attendance.student_id == student.student_id,
        Attendance.class_id == data.class_id,
        Attendance.date == target_date
    ).first()

    is_duplicate = False
    if existing:
        is_duplicate = True
        rec = existing  # Idempotent duplicate scan: preserve the original attendance. 
    else:
        rec = Attendance(
            attendance_id=f"ATT-QR-{uuid.uuid4().hex[:8].upper()}",
            student_id=student.student_id,
            class_id=data.class_id,
            date=target_date,
            time=current_time,
            status=data.status,
            attendance_method="QR Code",
            sync_status="Synced",
            synced_at=datetime.now(timezone.utc).replace(tzinfo=None)
        )
        db.add(rec)

    db.commit()

    return {
        "success": True,
        "is_duplicate_updated": is_duplicate,
        "duplicate": is_duplicate,
        "message": f"Attendance recorded for {student.name} ({student.student_id})",
        "student": {
            "student_id": student.student_id,
            "name": student.name,
            "roll_number": student.roll_number,
            "status": rec.status,
            "time": rec.time.strftime("%H:%M:%S"),
            "method": "QR Code",
            "sync_status": rec.sync_status
        }
    }


@router.post("/scan-face")
def scan_face_recognition(data: FaceScanRequest, db: Session = Depends(get_db)):
    """
    Processes video capture frame, matches face using OpenCV embeddings,
    and marks verified attendance.
    """
    match_result = ai_service.recognize_student_from_image(db, data.class_id, data.image_base64)
    if not match_result.get("matched"):
        return {
            "success": False,
            "matched": False,
            "message": match_result.get("message", "Face not recognized. Please scan QR Code instead."),
            "confidence": match_result.get("confidence", 0.0)
        }

    student_id = match_result["student_id"]
    student = db.query(Student).filter(Student.student_id == student_id).first()
    if not student or student.class_id != data.class_id:
        raise HTTPException(status_code=404, detail="Recognized student is not enrolled in the selected class")
    target_date = data.date or date.today()
    current_time = datetime.now().time()

    existing = db.query(Attendance).filter(
        Attendance.student_id == student_id,
        Attendance.class_id == data.class_id,
        Attendance.date == target_date
    ).first()

    if existing:
        rec = existing  # A second scan must not overwrite the original attendance event.
    else:
        rec = Attendance(
            attendance_id=f"ATT-FACE-{uuid.uuid4().hex[:8].upper()}",
            student_id=student_id,
            class_id=data.class_id,
            date=target_date,
            time=current_time,
            status="Present",
            attendance_method="Face Recognition",
            sync_status="Synced",
            synced_at=datetime.now(timezone.utc).replace(tzinfo=None)
        )
        db.add(rec)

    db.commit()

    return {
        "success": True,
        "matched": True,
        "confidence": match_result.get("confidence"),
        "message": f"Verified: {student.name} via Face Recognition",
        "student": {
            "student_id": student.student_id,
            "name": student.name,
            "roll_number": student.roll_number,
            "status": "Present",
            "time": rec.time.strftime("%H:%M:%S"),
            "method": "Face Recognition"
        }
    }


@router.post("/batch")
def record_batch_attendance(data: AttendanceBatchCreate, db: Session = Depends(get_db)):
    """Saves entire class attendance roster in a single transaction."""
    current_time = datetime.now().time()
    for item in data.records:
        s_id = item["student_id"]
        status_val = item.get("status", "Present")
        method = item.get("attendance_method", "Manual")

        existing = db.query(Attendance).filter(
            Attendance.student_id == s_id,
            Attendance.class_id == data.class_id,
            Attendance.date == data.date
        ).first()

        if existing:
            existing.status = status_val
            existing.attendance_method = method
            existing.time = current_time
        else:
            rec = Attendance(
                attendance_id=f"ATT-BCH-{uuid.uuid4().hex[:8].upper()}",
                student_id=s_id,
                class_id=data.class_id,
                date=data.date,
                time=current_time,
                status=status_val,
                attendance_method=method,
                sync_status="Synced",
                synced_at=datetime.now(timezone.utc).replace(tzinfo=None)
            )
            db.add(rec)

    db.commit()
    return {"success": True, "count": len(data.records), "date": str(data.date)}


@router.get("/session-summary", response_model=ClassSessionSummary)
def get_session_summary(
    class_id: str,
    target_date: Optional[date] = None,
    db: Session = Depends(get_db)
):
    """
    Returns dashboard statistics for teachers (matches Page 5 & 6 format):
    CLASS 8 - SECTION A
    Total Students: 40 | Present: 35 | Absent: 5 | Attendance Percentage: 87.5%
    """
    if not target_date:
        target_date = date(2026, 8, 31)

    c = db.query(Class).filter(Class.class_id == class_id).first()
    if not c:
        raise HTTPException(status_code=404, detail="Class not found")

    total_students = db.query(Student).filter(Student.class_id == class_id).count()
    records = db.query(Attendance).filter(
        Attendance.class_id == class_id,
        Attendance.date == target_date
    ).all()

    present_count = sum(1 for r in records if r.status == "Present")
    late_count = sum(1 for r in records if r.status == "Late")
    absent_count = sum(1 for r in records if r.status == "Absent")

    # If some students don't have records yet, consider remaining as unmarked/absent
    unmarked = max(0, total_students - len(records))
    absent_count += unmarked

    pct = round(((present_count + late_count) / total_students) * 100, 1) if total_students > 0 else 0.0

    return ClassSessionSummary(
        class_name=c.class_name,
        section=c.section,
        date=target_date,
        total_students=total_students,
        present=present_count,
        absent=absent_count,
        late=late_count,
        attendance_percentage=pct
    )


@router.get("/export")
def export_attendance_csv(class_id: Optional[str] = None, db: Session = Depends(get_db)):
    """Exports attendance records to CSV for administrative and reporting use."""
    query = db.query(Attendance)
    if class_id:
        query = query.filter(Attendance.class_id == class_id)
    records = query.order_by(Attendance.date.desc(), Attendance.time.asc()).all()

    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["Attendance_ID", "Student_ID", "Student_Name", "Class_ID", "Date", "Time", "Status", "Method", "Sync_Status"])

    for r in records:
        s_name = r.student.name if r.student else ""
        writer.writerow([
            r.attendance_id,
            r.student_id,
            s_name,
            r.class_id,
            str(r.date),
            str(r.time),
            r.status,
            r.attendance_method,
            r.sync_status
        ])

    return PlainTextResponse(output.getvalue(), media_type="text/csv", headers={
        "Content-Disposition": "attachment; filename=attendance_report.csv"
    })
