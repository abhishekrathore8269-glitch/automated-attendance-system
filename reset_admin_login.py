"""
Reset the local demo administrator password without deleting school data.

Run from the project root:
    .\.venv\Scripts\python.exe reset_admin_login.py
"""
from backend.app.database.connection import SessionLocal, hash_password
from backend.app.models.models import User

USERNAME = "admin"
NEW_PASSWORD = "admin123"

db = SessionLocal()
try:
    user = db.query(User).filter(User.username == USERNAME).first()
    if user is None:
        user = User(
            user_id="USR-001",
            username=USERNAME,
            password_hash=hash_password(NEW_PASSWORD),
            role="Admin",
        )
        db.add(user)
        print("Created the demo administrator account.")
    else:
        user.password_hash = hash_password(NEW_PASSWORD)
        user.role = "Admin"
        print("Updated the existing demo administrator password.")
    db.commit()
    print("SUCCESS: username=admin, password=admin123")
    print("No student, class, teacher, or attendance records were deleted.")
except Exception:
    db.rollback()
    raise
finally:
    db.close()
