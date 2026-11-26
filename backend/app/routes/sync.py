"""
Offline Synchronization Routes
Handles offline queue pushing, edge SQLite integration, conflict resolution, and status verification.
"""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from datetime import datetime, timezone
from typing import List, Dict, Any

from backend.app.database.connection import get_db
from backend.app.services.auth_service import get_current_user
from backend.app.database.sqlite_offline import offline_db
from backend.app.schemas.schemas import SyncPushRequest, SyncPushResponse, OfflineSyncItem
from backend.app.services.sync_service import sync_service
from backend.app.models.models import Attendance

router = APIRouter(dependencies=[Depends(get_current_user)], prefix="/api/sync", tags=["Synchronization"])


@router.post("/push", response_model=SyncPushResponse)
def sync_push(payload: SyncPushRequest, db: Session = Depends(get_db)):
    """
    Standard Central Sync API endpoint.
    Receives pending offline attendance queue and applies idempotent updates.
    """
    return sync_service.process_sync_queue(db, payload.records, payload.device_id)


@router.get("/status")
def get_sync_status(db: Session = Depends(get_db)):
    """Returns central synchronization metrics."""
    total_records = db.query(Attendance).count()
    synced_records = db.query(Attendance).filter(Attendance.sync_status == "Synced").count()
    pending_records = db.query(Attendance).filter(Attendance.sync_status == "Pending").count()
    edge_pending = len(offline_db.get_pending_records())

    return {
        "status": "Online",
        "central_database": "Connected",
        "total_attendance_records": total_records,
        "synced_records": synced_records,
        "central_pending_records": pending_records,
        "edge_sqlite_pending_records": edge_pending,
        "last_sync_time": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
    }


# ============================================================================
# Edge SQLite Offline Demonstration Endpoints
# (Allows teachers/evaluators to simulate offline attendance & sync in real-time)
# ============================================================================

@router.get("/offline-pending")
def list_offline_pending():
    """Reads all pending records stored in the Edge SQLite database."""
    records = offline_db.get_pending_records()
    return {
        "count": len(records),
        "records": records
    }


@router.post("/offline-record")
def record_in_edge_sqlite(
    student_id: str,
    class_id: str,
    date_str: str,
    time_str: str,
    status: str = "Present",
    method: str = "QR Code"
):
    """
    Simulates teacher taking attendance in rural school with NO internet.
    Stores record locally in SQLite with Sync Status: Pending.
    """
    rec = offline_db.record_offline_attendance(
        student_id=student_id,
        class_id=class_id,
        date_str=date_str,
        time_str=time_str,
        status=status,
        method=method
    )
    return {
        "message": "Recorded in local SQLite storage (Offline)",
        "sync_status": "Pending",
        "record": rec
    }


@router.post("/trigger-offline-sync")
def trigger_offline_sync(db: Session = Depends(get_db)):
    """
    Simulates internet restoration!
    Pushes pending records from Edge SQLite to Central Database,
    and updates Edge SQLite records to 'Synced ✓'.
    """
    pending = offline_db.get_pending_records()
    if not pending:
        return {"success": True, "message": "No pending records to synchronize.", "synced_count": 0}

    # Format into OfflineSyncItem
    sync_items = []
    ids_to_mark = []
    for r in pending:
        try:
            d_val = datetime.strptime(r["date"], "%Y-%m-%d").date()
            t_val = datetime.strptime(r["time"][:8], "%H:%M:%S").time()
            sync_items.append(OfflineSyncItem(
                attendance_id=r["attendance_id"],
                student_id=r["student_id"],
                class_id=r["class_id"],
                date=d_val,
                time=t_val,
                status=r["status"],
                attendance_method=r["attendance_method"]
            ))
            ids_to_mark.append(r["attendance_id"])
        except Exception as e:
            print(f"[WARN] Error parsing offline item {r}: {e}")

    # Process into central database
    response = sync_service.process_sync_queue(db, sync_items, device_id="TEACHER-EDGE-DEVICE-01")

    # Mark only after the central transaction has committed successfully.
    if response.success and response.total_received == len(ids_to_mark):
        offline_db.mark_records_synced(ids_to_mark)

    return {
        "success": True,
        "message": f"Internet connection restored. Synchronized {len(sync_items)} records with central database.",
        "details": response
    }
