"""Transactional, validated and idempotent offline attendance synchronization."""
from datetime import datetime, timezone
from typing import List
from fastapi import HTTPException
from sqlalchemy.orm import Session
import uuid

from backend.app.models.models import Attendance, Student, Class
from backend.app.schemas.schemas import OfflineSyncItem, SyncPushResponse


class SyncService:
    @staticmethod
    def process_sync_queue(db: Session, records: List[OfflineSyncItem], device_id: str) -> SyncPushResponse:
        now = datetime.now(timezone.utc).replace(tzinfo=None)
        inserted = updated = 0
        try:
            for item in records:
                student = db.query(Student).filter(Student.student_id == item.student_id).first()
                school_class = db.query(Class).filter(Class.class_id == item.class_id).first()
                if not student or not school_class:
                    raise HTTPException(status_code=422, detail=f"Unknown student or class: {item.student_id}/{item.class_id}")
                if student.class_id != item.class_id:
                    raise HTTPException(status_code=422, detail=f"Student {item.student_id} does not belong to class {item.class_id}")
                if item.status not in {"Present", "Absent", "Late"}:
                    raise HTTPException(status_code=422, detail="Invalid attendance status")
                if item.attendance_method not in {"Manual", "QR Code", "Face Recognition"}:
                    raise HTTPException(status_code=422, detail="Invalid attendance method")

                existing = db.query(Attendance).filter(
                    Attendance.student_id == item.student_id,
                    Attendance.class_id == item.class_id,
                    Attendance.date == item.date,
                ).with_for_update().first()
                if existing:
                    existing.status = item.status
                    existing.time = item.time
                    existing.attendance_method = item.attendance_method
                    existing.sync_status = "Synced"
                    existing.synced_at = now
                    updated += 1
                else:
                    db.add(Attendance(
                        attendance_id=item.attendance_id or f"ATT-SYNC-{uuid.uuid4().hex[:12].upper()}",
                        student_id=item.student_id, class_id=item.class_id, date=item.date,
                        time=item.time, status=item.status, attendance_method=item.attendance_method,
                        sync_status="Synced", synced_at=now,
                    ))
                    inserted += 1
            db.commit()
        except Exception:
            db.rollback()
            raise
        return SyncPushResponse(
            success=True, total_received=len(records), new_synced=inserted,
            duplicates_updated=updated, synced_at=now,
            message=f"Sync completed: {inserted} inserted, {updated} reconciled.", rejected_count=0,
        )


sync_service = SyncService()
