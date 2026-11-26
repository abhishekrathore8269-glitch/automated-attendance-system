"""
Pydantic Schemas for Request & Response Validation
"""
from pydantic import BaseModel, Field, ConfigDict, field_validator
from typing import Optional, List, Dict, Any
from datetime import date as dt_date, time as dt_time, datetime as dt_datetime


# Auth Schemas
class UserLogin(BaseModel):
    username: str = Field(min_length=1, max_length=100)
    password: str = Field(min_length=1, max_length=256)


class UserRegister(BaseModel):
    username: str = Field(min_length=3, max_length=100, pattern=r"^[A-Za-z0-9_.-]+$")
    password: str = Field(min_length=8, max_length=256)
    role: str = "Teacher"

    @field_validator("role")
    @classmethod
    def validate_role(cls, value):
        if value != "Teacher":
            raise ValueError("Public registration is limited to Teacher accounts")
        return value


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: Dict[str, Any]


class UserResponse(BaseModel):
    user_id: str
    username: str
    role: str
    teacher_id: Optional[str] = None
    name: Optional[str] = None


# Teacher Schemas
class TeacherBase(BaseModel):
    name: str
    email: str
    phone: Optional[str] = None
    subject: Optional[str] = None


class TeacherCreate(TeacherBase):
    teacher_id: Optional[str] = None
    username: Optional[str] = None
    password: Optional[str] = None


class TeacherResponse(TeacherBase):
    model_config = ConfigDict(from_attributes=True)
    teacher_id: str
    user_id: Optional[str] = None
    created_at: Optional[dt_datetime] = None


# Class Schemas
class ClassCreate(BaseModel):
    class_id: Optional[str] = None
    class_name: str
    section: str
    academic_year: str = "2026-2027"


class ClassResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    class_id: str
    class_name: str
    section: str
    academic_year: str
    total_students: Optional[int] = 0


# Student Schemas
class StudentBase(BaseModel):
    name: str
    roll_number: str
    class_id: str
    section: str
    parent_phone: str
    photo: Optional[str] = None


class StudentCreate(StudentBase):
    student_id: Optional[str] = None


class StudentResponse(StudentBase):
    model_config = ConfigDict(from_attributes=True)
    student_id: str
    qr_code_data: Optional[str] = None
    created_at: Optional[dt_datetime] = None


# Attendance Schemas
class AttendanceRecordCreate(BaseModel):
    student_id: str = Field(min_length=1, max_length=50)
    class_id: str = Field(min_length=1, max_length=50)
    date: Optional[dt_date] = None
    time: Optional[dt_time] = None
    status: str = "Present"  # Present, Absent, Late
    attendance_method: str = "Manual"  # QR Code, Face Recognition, Manual
    sync_status: str = "Pending"  # Pending or Synced

    @field_validator("status")
    @classmethod
    def validate_status(cls, value):
        if value not in {"Present", "Absent", "Late"}:
            raise ValueError("Status must be Present, Absent, or Late")
        return value

    @field_validator("attendance_method")
    @classmethod
    def validate_method(cls, value):
        if value not in {"Manual", "QR Code", "Face Recognition"}:
            raise ValueError("Unsupported attendance method")
        return value

    @field_validator("sync_status")
    @classmethod
    def validate_sync_status(cls, value):
        if value not in {"Pending", "Synced"}:
            raise ValueError("Sync status must be Pending or Synced")
        return value


class AttendanceBatchCreate(BaseModel):
    class_id: str
    date: dt_date
    records: List[Dict[str, str]]


class QRScanRequest(BaseModel):
    qr_content: str = Field(min_length=1, max_length=4096)
    class_id: str = Field(min_length=1, max_length=50)
    date: Optional[dt_date] = None
    status: str = "Present"

    @field_validator("status")
    @classmethod
    def validate_status(cls, value):
        if value not in {"Present", "Absent", "Late"}:
            raise ValueError("Status must be Present, Absent, or Late")
        return value


class FaceScanRequest(BaseModel):
    image_base64: str = Field(min_length=1, max_length=7_000_000)
    class_id: str = Field(min_length=1, max_length=50)
    date: Optional[dt_date] = None


class AttendanceResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    attendance_id: str
    student_id: str
    student_name: Optional[str] = None
    roll_number: Optional[str] = None
    class_id: str
    date: dt_date
    time: dt_time
    status: str
    attendance_method: str
    sync_status: str
    synced_at: Optional[dt_datetime] = None


# Sync Schemas
class OfflineSyncItem(BaseModel):
    attendance_id: Optional[str] = None
    student_id: str
    class_id: str
    date: dt_date
    time: dt_time
    status: str
    attendance_method: str


class SyncPushRequest(BaseModel):
    device_id: str = Field(min_length=1, max_length=100)
    records: List[OfflineSyncItem] = Field(max_length=500)


class SyncPushResponse(BaseModel):
    success: bool
    total_received: int
    new_synced: int
    duplicates_updated: int
    synced_at: dt_datetime
    message: str
    rejected_count: int = 0


# Analytics & Reports Schemas
class ClassSessionSummary(BaseModel):
    class_name: str
    section: str
    date: dt_date
    total_students: int
    present: int
    absent: int
    late: int
    attendance_percentage: float


# Notification Schemas
class NotificationRequest(BaseModel):
    student_id: str
    parent_phone: str
    channel: str = "SMS"
    date_str: Optional[str] = None
    custom_message: Optional[str] = None


class NotificationResponse(BaseModel):
    notification_id: str
    student_id: str
    student_name: str
    parent_phone: str
    channel: str
    message: str
    status: str
    sent_at: dt_datetime
