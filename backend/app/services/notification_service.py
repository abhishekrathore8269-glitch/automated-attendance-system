"""
Parent Notification Service
Dispatches automated absence notifications via SMS, Push, or Voice.
"""
from datetime import datetime, date
import os
from typing import List, Dict, Any, Optional
from sqlalchemy.orm import Session
import uuid

from backend.app.models.models import ParentNotification, Student, Class


class NotificationService:
    @staticmethod
    def format_absence_message(student_name: str, class_name: str, section: str, date_str: str) -> str:
        """
        Formats standardized message matching page 6 of the project specification.
        """
        first_name = student_name.split()[0]
        return (
            f"Dear Parent,\n\n"
            f"Your child {first_name} was marked absent from {class_name}-{section} on {date_str}.\n\n"
            f"School Attendance System"
        )

    @staticmethod
    def send_notification(
        db: Session,
        student_id: str,
        channel: str = "SMS",
        date_str: Optional[str] = None,
        custom_message: Optional[str] = None
    ) -> ParentNotification:
        student = db.query(Student).filter(Student.student_id == student_id).first()
        if not student:
            raise ValueError(f"Student {student_id} not found")

        school_class = student.school_class
        class_name = school_class.class_name if school_class else "Class"
        section = school_class.section if school_class else student.section

        if not date_str:
            date_str = datetime.now().astimezone().strftime("%d %B %Y")

        if custom_message:
            msg = custom_message
        else:
            msg = NotificationService.format_absence_message(
                student_name=student.name,
                class_name=class_name,
                section=section,
                date_str=date_str
            )

        # Prevent repeated absence alerts for the same student and exact message.
        existing_notification = db.query(ParentNotification).filter(
            ParentNotification.student_id == student_id,
            ParentNotification.message == msg,
            ParentNotification.channel == channel,
        ).first()
        if existing_notification:
            return existing_notification

        notif_id = f"NOTIF-{uuid.uuid4().hex[:8].upper()}"
        notif = ParentNotification(
            notification_id=notif_id,
            student_id=student_id,
            parent_phone=student.parent_phone,
            channel=channel,
            message=msg,
            status="Queued",
            sent_at=datetime.now().astimezone().replace(tzinfo=None)
        )
        db.add(notif)
        db.commit()
        db.refresh(notif)
        return notif

    @staticmethod
    def notify_all_absentees_for_date(db: Session, class_id: str, target_date: date) -> List[ParentNotification]:
        """Automatically notifies parents for all students marked absent in a class on target date."""
        from backend.app.models.models import Attendance
        absentees = db.query(Attendance).filter(
            Attendance.class_id == class_id,
            Attendance.date == target_date,
            Attendance.status == "Absent"
        ).all()

        date_formatted = target_date.strftime("%d %B %Y")
        notifications_sent = []
        for att in absentees:
            notif = NotificationService.send_notification(
                db=db,
                student_id=att.student_id,
                channel="SMS",
                date_str=date_formatted
            )
            notifications_sent.append(notif)
        return notifications_sent


notification_service = NotificationService()
