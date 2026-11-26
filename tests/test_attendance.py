"""
Unit & Integration Tests for Attendance Management & Duplicate Handling
"""
import pytest
from datetime import date, time
from backend.app.database.connection import SessionLocal, init_db
from backend.app.models.models import Attendance, Student, Class
from backend.app.schemas.schemas import AttendanceRecordCreate
from backend.app.routes.attendance import record_attendance


@pytest.fixture(scope="module")
def setup_db():
    init_db()
    yield


def test_attendance_recording_and_deduplication(setup_db):
    db = SessionLocal()
    try:
        test_date = date(2026, 9, 15)
        student_id = "ST102"
        class_id = "CLS-8A"

        # Record 1: Present via QR Code
        req1 = AttendanceRecordCreate(
            student_id=student_id,
            class_id=class_id,
            date=test_date,
            time=time(8, 55, 0),
            status="Present",
            attendance_method="QR Code",
            sync_status="Synced"
        )
        res1 = record_attendance(req1, db)
        assert res1.status == "Present"
        assert res1.attendance_method == "QR Code"

        # Record 2 on SAME DATE: Should update existing record without duplicating primary key
        req2 = AttendanceRecordCreate(
            student_id=student_id,
            class_id=class_id,
            date=test_date,
            time=time(9, 5, 0),
            status="Late",
            attendance_method="Manual",
            sync_status="Synced"
        )
        res2 = record_attendance(req2, db)
        assert res2.attendance_id == res1.attendance_id
        assert res2.status == "Late"

        # Verify only one record in database for this student and date
        count = db.query(Attendance).filter(
            Attendance.student_id == student_id,
            Attendance.class_id == class_id,
            Attendance.date == test_date
        ).count()
        assert count == 1
    finally:
        db.close()
