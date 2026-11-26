"""
SQLAlchemy Database Models for Automated Attendance System
"""
from datetime import datetime, date, time, timezone
from sqlalchemy import Column, String, Text, Date, Time, DateTime, ForeignKey, Index, UniqueConstraint
from sqlalchemy.orm import relationship, declarative_base

Base = declarative_base()


def utcnow():
    return datetime.now(timezone.utc).replace(tzinfo=None)


class User(Base):
    __tablename__ = "users"

    user_id = Column(String(50), primary_key=True)
    username = Column(String(100), unique=True, nullable=False)
    password_hash = Column(String(255), nullable=False)
    role = Column(String(50), nullable=False)  # Admin, Teacher, Student, Parent
    created_at = Column(DateTime, default=utcnow)

    teacher = relationship("Teacher", back_populates="user", uselist=False)


class Class(Base):
    __tablename__ = "classes"

    class_id = Column(String(50), primary_key=True)
    class_name = Column(String(100), nullable=False)
    section = Column(String(10), nullable=False)
    academic_year = Column(String(20), nullable=False)
    created_at = Column(DateTime, default=utcnow)

    students = relationship("Student", back_populates="school_class", cascade="all, delete-orphan")
    attendance_records = relationship("Attendance", back_populates="school_class", cascade="all, delete-orphan")

    __table_args__ = (
        UniqueConstraint("class_name", "section", "academic_year", name="uq_class_section_year"),
    )


class Teacher(Base):
    __tablename__ = "teachers"

    teacher_id = Column(String(50), primary_key=True)
    name = Column(String(150), nullable=False)
    email = Column(String(150), unique=True, nullable=False)
    phone = Column(String(30))
    subject = Column(String(100))
    user_id = Column(String(50), ForeignKey("users.user_id", ondelete="SET NULL"), nullable=True)
    created_at = Column(DateTime, default=utcnow)

    user = relationship("User", back_populates="teacher")
    subjects = relationship("Subject", back_populates="teacher")


class Subject(Base):
    __tablename__ = "subjects"

    subject_id = Column(String(50), primary_key=True)
    subject_name = Column(String(100), nullable=False)
    teacher_id = Column(String(50), ForeignKey("teachers.teacher_id", ondelete="SET NULL"), nullable=True)
    created_at = Column(DateTime, default=utcnow)

    teacher = relationship("Teacher", back_populates="subjects")


class Student(Base):
    __tablename__ = "students"

    student_id = Column(String(50), primary_key=True)
    name = Column(String(150), nullable=False)
    roll_number = Column(String(50), nullable=False)
    class_id = Column(String(50), ForeignKey("classes.class_id", ondelete="CASCADE"), nullable=False)
    section = Column(String(10), nullable=False)
    parent_phone = Column(String(30), nullable=False)
    photo = Column(String(255), nullable=True)
    face_embedding = Column(Text, nullable=True)
    qr_code_data = Column(Text, nullable=True)
    created_at = Column(DateTime, default=utcnow)

    school_class = relationship("Class", back_populates="students")
    attendance_records = relationship("Attendance", back_populates="student", cascade="all, delete-orphan")
    notifications = relationship("ParentNotification", back_populates="student", cascade="all, delete-orphan")


class Attendance(Base):
    __tablename__ = "attendance"

    attendance_id = Column(String(50), primary_key=True)
    student_id = Column(String(50), ForeignKey("students.student_id", ondelete="CASCADE"), nullable=False)
    class_id = Column(String(50), ForeignKey("classes.class_id", ondelete="CASCADE"), nullable=False)
    date = Column(Date, nullable=False)
    time = Column(Time, nullable=False)
    status = Column(String(20), nullable=False)  # Present, Absent, Late
    attendance_method = Column(String(50), nullable=False)  # QR Code, Face Recognition, Manual
    sync_status = Column(String(20), nullable=False, default="Pending")  # Pending, Synced
    synced_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=utcnow)

    student = relationship("Student", back_populates="attendance_records")
    school_class = relationship("Class", back_populates="attendance_records")

    __table_args__ = (
        UniqueConstraint("student_id", "class_id", "date", name="uq_student_class_date"),
        Index("idx_att_date", "date"),
        Index("idx_att_student", "student_id"),
        Index("idx_att_class", "class_id"),
        Index("idx_att_sync", "sync_status"),
    )


class ParentNotification(Base):
    __tablename__ = "parent_notifications"

    notification_id = Column(String(50), primary_key=True)
    student_id = Column(String(50), ForeignKey("students.student_id", ondelete="CASCADE"), nullable=False)
    parent_phone = Column(String(30), nullable=False)
    channel = Column(String(30), nullable=False)  # SMS, Push notification, Voice notification
    message = Column(Text, nullable=False)
    sent_at = Column(DateTime, default=utcnow)
    status = Column(String(20), default="Queued")

    student = relationship("Student", back_populates="notifications")
