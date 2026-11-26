import numpy as np
from ml.face_recognition.face_engine import FaceRecognitionEngine


def test_face_detector_does_not_invent_a_face_for_blank_frame():
    engine = FaceRecognitionEngine()
    blank_frame = np.zeros((160, 160, 3), dtype=np.uint8)
    assert engine.detect_faces(blank_frame) == []
    assert engine.extract_face_embedding(blank_frame) is None


def test_face_match_does_not_select_first_student_without_enrolled_template(monkeypatch):
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker
    from sqlalchemy.pool import StaticPool
    from backend.app.models.models import Base, Class, Student
    from backend.app.services.ai_service import ai_service
    from ml.face_recognition.face_engine import face_engine

    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(bind=engine)
    db = sessionmaker(bind=engine)()
    try:
        db.add(Class(class_id="C1", class_name="Class 1", section="A", academic_year="2026-2027"))
        db.add(Student(student_id="S1", name="Student One", roll_number="1", class_id="C1", section="A", parent_phone="000"))
        db.commit()
        monkeypatch.setattr(face_engine, "decode_image_base64", lambda _: np.zeros((64, 64, 3), dtype=np.uint8))
        monkeypatch.setattr(face_engine, "extract_face_embedding", lambda _: np.ones(128, dtype=float))
        result = ai_service.recognize_student_from_image(db, "C1", "dummy")
        assert result["matched"] is False
        assert result["confidence"] == 0.0
    finally:
        db.close()
        engine.dispose()
