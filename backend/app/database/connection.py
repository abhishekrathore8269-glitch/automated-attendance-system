"""
Central Database Connection & Development Seeding Engine
Uses SQLite by default and any configured SQLAlchemy database URL (MySQL in Docker)
"""
import os
import hashlib
import hmac
import secrets
from datetime import datetime, date, time, timedelta, timezone
import random
import qrcode
from PIL import Image, ImageDraw, ImageFont
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, Session

from backend.app.models.models import Base, User, Class, Teacher, Subject, Student, Attendance, ParentNotification
from ml.face_recognition.face_engine import face_engine

BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
DB_PATH = os.path.join(BASE_DIR, "attendance_central.db")
DATABASE_URL = os.getenv("DATABASE_URL", f"sqlite:///{DB_PATH}")

engine = create_engine(
    DATABASE_URL,
    connect_args={"check_same_thread": False} if "sqlite" in DATABASE_URL else {},
    echo=False,
    pool_pre_ping=True,
)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def hash_password(password: str) -> str:
    """Hash passwords with PBKDF2-HMAC-SHA256 and a per-password random salt."""
    if not isinstance(password, str) or len(password) < 8:
        raise ValueError("Password must contain at least 8 characters")
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, 310_000)
    return f"pbkdf2_sha256$310000${salt.hex()}${digest.hex()}"


def verify_password(password: str, stored_hash: str) -> bool:
    """Verify modern PBKDF2 hashes and legacy SHA-256 hashes during migration."""
    if stored_hash.startswith("pbkdf2_sha256$"):
        try:
            _, rounds, salt_hex, digest_hex = stored_hash.split("$", 3)
            candidate = hashlib.pbkdf2_hmac(
                "sha256", password.encode("utf-8"), bytes.fromhex(salt_hex), int(rounds)
            ).hex()
            return hmac.compare_digest(candidate, digest_hex)
        except (ValueError, TypeError):
            return False
    # Backward compatibility for databases created by the original demo version.
    legacy = hashlib.sha256(password.encode("utf-8")).hexdigest()
    return hmac.compare_digest(legacy, stored_hash)


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def generate_student_assets(student_id: str, name: str, class_id: str) -> tuple[str, str]:
    """Generates QR Code and sample Avatar photo for student."""
    qrcodes_dir = os.path.join(BASE_DIR, "frontend", "static", "qrcodes")
    photos_dir = os.path.join(BASE_DIR, "frontend", "static", "photos")
    os.makedirs(qrcodes_dir, exist_ok=True)
    os.makedirs(photos_dir, exist_ok=True)

    qr_filename = f"{student_id}_qr.png"
    qr_filepath = os.path.join(qrcodes_dir, qr_filename)
    qr_data = f'{{"student_id":"{student_id}","name":"{name}","class_id":"{class_id}"}}'

    # Generate QR Code
    qr = qrcode.QRCode(version=1, box_size=8, border=2)
    qr.add_data(qr_data)
    qr.make(fit=True)
    qr_img = qr.make_image(fill_color="black", back_color="white")
    qr_img.save(qr_filepath)

    # Generate clean avatar profile photo
    photo_filename = f"{student_id}.jpg"
    photo_filepath = os.path.join(photos_dir, photo_filename)
    if not os.path.exists(photo_filepath):
        img = Image.new("RGB", (200, 200), color=(240, 245, 250))
        draw = ImageDraw.Draw(img)
        # Draw avatar placeholder circle and initials
        colors = [(59, 130, 246), (16, 185, 129), (245, 158, 11), (139, 92, 246), (236, 72, 153)]
        bg_color = colors[abs(hash(student_id)) % len(colors)]
        draw.ellipse([30, 30, 170, 170], fill=bg_color)
        initials = "".join([part[0] for part in name.split()[:2]]).upper()
        # Draw text
        draw.text((85, 80), initials, fill="white")
        draw.rectangle([0, 175, 200, 200], fill=(30, 41, 59))
        draw.text((10, 180), f"{student_id}: {name[:16]}", fill="white")
        img.save(photo_filepath)

    return f"/static/qrcodes/{qr_filename}", f"/static/photos/{photo_filename}", qr_data


def init_db():
    """Initializes tables and populates realistic rural school seed data if empty."""
    Base.metadata.create_all(bind=engine)
    db: Session = SessionLocal()
    try:
        if db.query(User).count() == 0:
            if os.getenv("APP_ENV", "development").lower() == "production":
                admin_username = os.getenv("BOOTSTRAP_ADMIN_USERNAME")
                admin_password = os.getenv("BOOTSTRAP_ADMIN_PASSWORD")
                if not admin_username or not admin_password or len(admin_password) < 12:
                    raise RuntimeError(
                        "For an empty production database set BOOTSTRAP_ADMIN_USERNAME and "
                        "BOOTSTRAP_ADMIN_PASSWORD (at least 12 characters)."
                    )
                db.add(User(
                    user_id="USR-ADMIN-001", username=admin_username,
                    password_hash=hash_password(admin_password), role="Admin"
                ))
                db.commit()
                return

            print("[INFO] Seeding development database with demo school data...")

            # 1. Users
            admin_user = User(
                user_id="USR-001",
                username="admin",
                password_hash=hash_password("admin123"),
                role="Admin"
            )
            teacher_user1 = User(
                user_id="USR-002",
                username="ananya.teacher",
                password_hash=hash_password("teacher123"),
                role="Teacher"
            )
            teacher_user2 = User(
                user_id="USR-003",
                username="rajesh.teacher",
                password_hash=hash_password("teacher123"),
                role="Teacher"
            )
            db.add_all([admin_user, teacher_user1, teacher_user2])
            db.commit()

            # 2. Classes
            classes = [
                Class(class_id="CLS-8A", class_name="Class 8", section="A", academic_year="2026-2027"),
                Class(class_id="CLS-8B", class_name="Class 8", section="B", academic_year="2026-2027"),
                Class(class_id="CLS-9A", class_name="Class 9", section="A", academic_year="2026-2027"),
                Class(class_id="CLS-10A", class_name="Class 10", section="A", academic_year="2026-2027"),
            ]
            db.add_all(classes)
            db.commit()

            # 3. Teachers & Subjects
            t1 = Teacher(
                teacher_id="TCH-101",
                name="Ananya Sharma",
                email="ananya.sharma@ruraledu.org",
                phone="+91 98765 43210",
                subject="Mathematics",
                user_id="USR-002"
            )
            t2 = Teacher(
                teacher_id="TCH-102",
                name="Rajesh Kumar",
                email="rajesh.kumar@ruraledu.org",
                phone="+91 98765 43211",
                subject="Science",
                user_id="USR-003"
            )
            db.add_all([t1, t2])
            db.commit()

            sub1 = Subject(subject_id="SUB-001", subject_name="Mathematics", teacher_id="TCH-101")
            sub2 = Subject(subject_id="SUB-002", subject_name="Science", teacher_id="TCH-102")
            sub3 = Subject(subject_id="SUB-003", subject_name="Social Studies", teacher_id="TCH-101")
            sub4 = Subject(subject_id="SUB-004", subject_name="English", teacher_id="TCH-102")
            db.add_all([sub1, sub2, sub3, sub4])
            db.commit()

            # 4. Students
            students_data = [
                ("ST101", "Ravi Kumar", "01", "CLS-8A", "A", "+91 98111 22334"),
                ("ST102", "Priya Patel", "02", "CLS-8A", "A", "+91 98111 22335"),
                ("ST103", "Amit Singh", "03", "CLS-8A", "A", "+91 98111 22336"),
                ("ST104", "Sunita Verma", "04", "CLS-8A", "A", "+91 98111 22337"),
                ("ST105", "Manoj Das", "05", "CLS-8A", "A", "+91 98111 22338"),
                ("ST106", "Kavita Joshi", "06", "CLS-8A", "A", "+91 98111 22339"),
                ("ST107", "Deepak Yadav", "07", "CLS-8A", "A", "+91 98111 22340"),
                ("ST108", "Geeta Devi", "08", "CLS-8A", "A", "+91 98111 22341"),
                ("ST109", "Suresh Meena", "09", "CLS-8A", "A", "+91 98111 22342"),
                ("ST110", "Pooja Rani", "10", "CLS-8A", "A", "+91 98111 22343"),
                ("ST111", "Rahul Mondal", "11", "CLS-8A", "A", "+91 98111 22344"),
                ("ST112", "Anjali Kumari", "12", "CLS-8A", "A", "+91 98111 22345"),
                ("ST113", "Vikram Rathore", "13", "CLS-8A", "A", "+91 98111 22346"),
                ("ST114", "Sneha Roy", "14", "CLS-8A", "A", "+91 98111 22347"),
                ("ST115", "Kiran Bai", "15", "CLS-8A", "A", "+91 98111 22348"),
            ]

            student_objs = []
            for s_id, name, roll, c_id, sec, phone in students_data:
                qr_url, photo_url, qr_data = generate_student_assets(s_id, name, c_id)
                # Compute mock face embedding for demo matching
                emb = [round(random.uniform(-0.1, 0.1), 4) for _ in range(128)]
                emb_str = ",".join(map(str, emb))
                s = Student(
                    student_id=s_id,
                    name=name,
                    roll_number=roll,
                    class_id=c_id,
                    section=sec,
                    parent_phone=phone,
                    photo=photo_url,
                    qr_code_data=qr_data,
                    face_embedding=emb_str
                )
                student_objs.append(s)
            db.add_all(student_objs)
            db.commit()

            # 5. Populate Historical Attendance for past 90 days (June 1 to August 31, 2026)
            # Ensures Ravi has June: 91%, July: 78%, August: 61% (Decreasing -> HIGH Risk)
            # Other students have realistic 85-95% attendance rates
            start_date = date(2026, 6, 1)
            end_date = date(2026, 8, 31)
            curr = start_date

            attendance_records = []
            att_counter = 1

            while curr <= end_date:
                # Skip Sundays (curr.weekday() == 6)
                if curr.weekday() != 6:
                    for s_id, name, _, c_id, _, _ in students_data:
                        # Determine status
                        if s_id == "ST101":  # Ravi
                            if curr.month == 6:
                                is_present = (random.random() < 0.91)
                            elif curr.month == 7:
                                is_present = (random.random() < 0.78)
                            else:
                                is_present = (random.random() < 0.61)
                        elif s_id == "ST105":  # Manoj (moderate risk)
                            is_present = (random.random() < 0.73)
                        else:
                            is_present = (random.random() < 0.92)

                        # Status on final day (2026-08-31) aligns with example in PDF
                        if curr == date(2026, 8, 31):
                            if s_id in ("ST101", "ST105"):
                                status = "Absent"
                            else:
                                status = "Present"
                        else:
                            status = "Present" if is_present else "Absent"

                        method = random.choice(["QR Code", "QR Code", "Face Recognition", "Manual"])
                        rec = Attendance(
                            attendance_id=f"ATT-{att_counter:06d}",
                            student_id=s_id,
                            class_id=c_id,
                            date=curr,
                            time=time(8, random.randint(45, 59), random.randint(0, 59)),
                            status=status,
                            attendance_method=method,
                            sync_status="Synced",
                            synced_at=datetime.combine(curr, time(11, 30, 0))
                        )
                        attendance_records.append(rec)
                        att_counter += 1

                curr += timedelta(days=1)

            db.bulk_save_objects(attendance_records)
            db.commit()

            # 6. Sample Initial Notification
            notif = ParentNotification(
                notification_id="NOTIF-0001",
                student_id="ST101",
                parent_phone="+91 98111 22334",
                channel="SMS",
                message="Dear Parent, Your child Ravi was marked absent from Class 8-A on 31 August 2026. - School Attendance System",
                status="Queued",
                sent_at=datetime(2026, 8, 31, 11, 35, 0)
            )
            db.add(notif)
            db.commit()

            print(f"[SUCCESS] Database seeded with {len(students_data)} students and {len(attendance_records)} attendance records.")
    finally:
        db.close()
