"""
Parent Notifications Routes
"""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from datetime import datetime, date
from typing import List, Optional

from backend.app.database.connection import get_db
from backend.app.services.auth_service import get_current_user
from backend.app.models.models import ParentNotification, Student, Class, Attendance
from backend.app.schemas.schemas import NotificationRequest, NotificationResponse
from backend.app.services.notification_service import notification_service

router = APIRouter(dependencies=[Depends(get_current_user)], prefix="/api/notifications", tags=["Notifications"])


@router.get("", response_model=List[NotificationResponse])
def get_notifications_log(limit: int = 50, db: Session = Depends(get_db)):
    notifs = db.query(ParentNotification).order_by(ParentNotification.sent_at.desc()).limit(limit).all()
    res = []
    for n in notifs:
        s = n.student
        res.append(NotificationResponse(
            notification_id=n.notification_id,
            student_id=n.student_id,
            student_name=s.name if s else "Student",
            parent_phone=n.parent_phone,
            channel=n.channel,
            message=n.message,
            status=n.status,
            sent_at=n.sent_at
        ))
    return res


@router.post("/send", response_model=NotificationResponse)
def send_parent_notification(req: NotificationRequest, db: Session = Depends(get_db)):
    notif = notification_service.send_notification(
        db=db,
        student_id=req.student_id,
        channel=req.channel,
        date_str=req.date_str,
        custom_message=req.custom_message
    )
    s = notif.student
    return NotificationResponse(
        notification_id=notif.notification_id,
        student_id=notif.student_id,
        student_name=s.name if s else "Student",
        parent_phone=notif.parent_phone,
        channel=notif.channel,
        message=notif.message,
        status=notif.status,
        sent_at=notif.sent_at
    )


@router.post("/notify-absentees")
def notify_absentees(class_id: str, target_date: Optional[date] = None, db: Session = Depends(get_db)):
    """Sends SMS alerts to parents of all students marked absent today."""
    if not target_date:
        target_date = date(2026, 8, 31)

    sent = notification_service.notify_all_absentees_for_date(db, class_id, target_date)
    return {
        "success": True,
        "class_id": class_id,
        "date": str(target_date),
        "total_notified": len(sent),
        "message": f"Successfully dispatched {len(sent)} absence notifications to parents."
    }
