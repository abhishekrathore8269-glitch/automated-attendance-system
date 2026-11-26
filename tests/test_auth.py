"""
Unit & Integration Tests for User Authentication
"""
import pytest
from backend.app.database.connection import hash_password, verify_password, SessionLocal, init_db
from backend.app.services.auth_service import authenticate_user, create_access_token
from backend.app.models.models import User


@pytest.fixture(scope="module")
def setup_db():
    init_db()
    yield


def test_password_hashing(setup_db):
    pwd = "secretpassword"
    h = hash_password(pwd)
    assert h is not None
    assert h.startswith("pbkdf2_sha256$")
    assert verify_password(pwd, h)
    assert not verify_password("other", h)
    assert hash_password(pwd) != h  # random salt per password


def test_user_authentication(setup_db):
    db = SessionLocal()
    try:
        user = authenticate_user(db, "admin", "admin123")
        assert user is not None
        assert user.username == "admin"
        assert user.role == "Admin"
        assert user.password_hash.startswith("pbkdf2_sha256$")

        # Incorrect password
        fail_user = authenticate_user(db, "admin", "wrongpass")
        assert fail_user is None
    finally:
        db.close()


def test_jwt_token_generation(setup_db):
    token = create_access_token(data={"sub": "admin", "role": "Admin"})
    assert token is not None
    assert isinstance(token, str)
    assert len(token) > 20


def test_authentication_requires_a_token():
    from fastapi import HTTPException
    from backend.app.services.auth_service import get_current_user
    with pytest.raises(HTTPException) as error:
        get_current_user(token=None, db=None)
    assert error.value.status_code == 401


def test_legacy_password_hash_is_supported_for_migration():
    import hashlib
    from backend.app.database.connection import verify_password
    legacy = hashlib.sha256(b"legacy-password").hexdigest()
    assert verify_password("legacy-password", legacy)
    assert not verify_password("wrong-password", legacy)


def test_protected_api_requires_bearer_token():
    from fastapi.testclient import TestClient
    from backend.app.main import app
    with TestClient(app) as client:
        denied = client.get("/api/students")
        assert denied.status_code == 401
        login = client.post("/api/auth/login", json={"username": "admin", "password": "admin123"})
        assert login.status_code == 200
        token = login.json()["access_token"]
        allowed = client.get("/api/students", headers={"Authorization": f"Bearer {token}"})
        assert allowed.status_code == 200


def test_public_registration_cannot_assign_admin_role():
    from pydantic import ValidationError
    from backend.app.schemas.schemas import UserRegister
    with pytest.raises(ValidationError):
        UserRegister(username="newadmin", password="a-secure-password", role="Admin")
