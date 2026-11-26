import pytest
from fastapi import HTTPException
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from backend.app.models.models import Base, Class, Student
from backend.app.routes import students as student_routes
from backend.app.schemas.schemas import StudentCreate


@pytest.fixture
def student_db():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool
    )
    Base.metadata.create_all(bind=engine)
    db = sessionmaker(bind=engine)()
    db.add(Class(
        class_id="TEST-CLASS",
        class_name="Test Class",
        section="A",
        academic_year="2026-2027"
    ))
    db.commit()
    yield db
    db.close()
    engine.dispose()


def test_create_student_persists_roster_entry(student_db, monkeypatch):
    monkeypatch.setattr(
        student_routes,
        "generate_student_assets",
        lambda student_id, name, class_id: (
            f"/static/qrcodes/{student_id}_qr.png",
            f"/static/photos/{student_id}.jpg",
            f'{{"student_id":"{student_id}","name":"{name}","class_id":"{class_id}"}}'
        )
    )

    student = student_routes.create_student(StudentCreate(
        name="Test Student",
        roll_number="01",
        class_id="TEST-CLASS",
        section="A",
        parent_phone="555-0100"
    ), student_db)

    saved_student = student_db.query(Student).filter_by(student_id=student.student_id).one()
    assert saved_student.name == "Test Student"
    assert saved_student.photo == f"/static/photos/{student.student_id}.jpg"
    assert saved_student.qr_code_data is not None


def test_create_student_rejects_unknown_class(student_db):
    with pytest.raises(HTTPException) as error:
        student_routes.create_student(StudentCreate(
            name="Test Student",
            roll_number="01",
            class_id="UNKNOWN",
            section="A",
            parent_phone="555-0100"
        ), student_db)

    assert error.value.status_code == 404


def test_create_student_rejects_duplicate_roll_number(student_db, monkeypatch):
    monkeypatch.setattr(
        student_routes,
        "generate_student_assets",
        lambda student_id, name, class_id: ("/qr.png", "/photo.jpg", "{}")
    )
    data = StudentCreate(
        name="Test Student",
        roll_number="01",
        class_id="TEST-CLASS",
        section="A",
        parent_phone="555-0100"
    )
    student_routes.create_student(data, student_db)

    with pytest.raises(HTTPException) as error:
        student_routes.create_student(data, student_db)

    assert error.value.status_code == 400