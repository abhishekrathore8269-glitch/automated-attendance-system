"""
Authentication Routes
"""
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError
import uuid

from backend.app.database.connection import get_db, hash_password
from backend.app.models.models import User, Teacher
from backend.app.schemas.schemas import UserLogin, UserRegister, TokenResponse, UserResponse
from backend.app.services.auth_service import authenticate_user, create_access_token, get_current_user

router = APIRouter(prefix="/api/auth", tags=["Authentication"])


@router.post("/login", response_model=TokenResponse)
def login(credentials: UserLogin, db: Session = Depends(get_db)):
    user = authenticate_user(db, credentials.username, credentials.password)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect username or password"
        )

    teacher = db.query(Teacher).filter(Teacher.user_id == user.user_id).first()
    token = create_access_token(data={"sub": user.username, "role": user.role})

    user_info = {
        "user_id": user.user_id,
        "username": user.username,
        "role": user.role,
        "teacher_id": teacher.teacher_id if teacher else None,
        "name": teacher.name if teacher else user.username,
        "subject": teacher.subject if teacher else None
    }
    return TokenResponse(access_token=token, token_type="bearer", user=user_info)


@router.get("/me")
def get_me(current_user: dict = Depends(get_current_user)):
    return current_user


@router.post("/register")
def register(user_data: UserRegister, db: Session = Depends(get_db)):
    existing = db.query(User).filter(User.username == user_data.username).first()
    if existing:
        raise HTTPException(status_code=400, detail="Username already exists")

    new_user = User(
        user_id=f"USR-{uuid.uuid4().hex[:6].upper()}",
        username=user_data.username,
        password_hash=hash_password(user_data.password),
        role=user_data.role
    )
    db.add(new_user)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="Username already exists")
    db.refresh(new_user)
    return {"message": "User registered successfully", "user_id": new_user.user_id}
