"""
Unit & Integration Tests for Offline-First Architecture & Synchronization
"""
import pytest
from datetime import date, time
from backend.app.database.sqlite_offline import offline_db
from backend.app.database.connection import SessionLocal, init_db
from backend.app.services.sync_service import sync_service
from backend.app.schemas.schemas import OfflineSyncItem
from backend.app.models.models import Attendance


@pytest.fixture(scope="module")
def setup_db():
    init_db()
    yield


def test_edge_sqlite_offline_record_and_sync(setup_db):
    db = SessionLocal()
    try:
        test_student = "ST103"
        test_class = "CLS-8A"
        date_str = "2026-10-01"
        time_str = "08:50:00"

        # 1. Store record in Edge SQLite while offline
        offline_rec = offline_db.record_offline_attendance(
            student_id=test_student,
            class_id=test_class,
            date_str=date_str,
            time_str=time_str,
            status="Present",
            method="QR Code"
        )
        assert offline_rec["sync_status"] == "Pending"

        # 2. Check pending queue
        pending_list = offline_db.get_pending_records()
        assert any(r["attendance_id"] == offline_rec["attendance_id"] for r in pending_list)

        # 3. Simulate internet restoring: push queue to central DB
        sync_item = OfflineSyncItem(
            attendance_id=offline_rec["attendance_id"],
            student_id=test_student,
            class_id=test_class,
            date=date(2026, 10, 1),
            time=time(8, 50, 0),
            status="Present",
            attendance_method="QR Code"
        )
        res = sync_service.process_sync_queue(db, [sync_item], device_id="TEST-DEVICE-01")
        assert res.success is True
        assert res.total_received == 1

        # 4. Verify central DB record status is 'Synced'
        central_rec = db.query(Attendance).filter(
            Attendance.student_id == test_student,
            Attendance.class_id == test_class,
            Attendance.date == date(2026, 10, 1)
        ).first()
        assert central_rec is not None
        assert central_rec.sync_status == "Synced"

        # 5. Mark Edge SQLite record as Synced
        offline_db.mark_records_synced([offline_rec["attendance_id"]])
        updated_pending = offline_db.get_pending_records()
        assert not any(r["attendance_id"] == offline_rec["attendance_id"] for r in updated_pending)
    finally:
        db.close()


def test_sync_rejects_unknown_student_without_partial_commit(setup_db):
    from fastapi import HTTPException
    from backend.app.schemas.schemas import OfflineSyncItem
    before = db_count = None
    db = SessionLocal()
    try:
        before = db.query(Attendance).count()
        invalid = OfflineSyncItem(
            attendance_id="OFF-INVALID", student_id="DOES-NOT-EXIST",
            class_id="CLS-8A", date=date(2026, 10, 2), time=time(8, 50),
            status="Present", attendance_method="QR Code"
        )
        with pytest.raises(HTTPException) as error:
            sync_service.process_sync_queue(db, [invalid], device_id="TEST")
        assert error.value.status_code == 422
        assert db.query(Attendance).count() == before
    finally:
        db.close()
