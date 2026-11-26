"""
AI Integration Service
Exposes Risk Prediction and Face Recognition capabilities to FastAPI routes.
"""
from typing import Dict, Any, List, Optional
from sqlalchemy.orm import Session
from datetime import date
import numpy as np

from backend.app.models.models import Student, Attendance
from ml.attendance_prediction.predictor import risk_predictor
from ml.face_recognition.face_engine import face_engine


class AIService:
    @staticmethod
    def predict_student_risk(db: Session, student_id: str) -> Dict[str, Any]:
        student = db.query(Student).filter(Student.student_id == student_id).first()
        if not student:
            raise ValueError(f"Student {student_id} not found")

        records = db.query(Attendance).filter(Attendance.student_id == student_id).all()
        rec_dicts = [{"date": r.date, "status": r.status} for r in records]

        prediction = risk_predictor.predict_for_student(rec_dicts, student_name=student.name)
        prediction["student_id"] = student.student_id
        prediction["class_id"] = student.class_id
        prediction["roll_number"] = student.roll_number
        prediction["parent_phone"] = student.parent_phone
        prediction["photo"] = student.photo
        return prediction

    @staticmethod
    def get_class_risk_overview(db: Session, class_id: str) -> Dict[str, Any]:
        students = db.query(Student).filter(Student.class_id == class_id).all()
        student_predictions = []
        high_risk_count = 0
        medium_risk_count = 0
        low_risk_count = 0

        for s in students:
            pred = AIService.predict_student_risk(db, s.student_id)
            student_predictions.append(pred)
            if pred["risk_level"] == "HIGH":
                high_risk_count += 1
            elif pred["risk_level"] == "MEDIUM":
                medium_risk_count += 1
            else:
                low_risk_count += 1

        # Sort with highest risk first
        priority_map = {"HIGH": 0, "MEDIUM": 1, "LOW": 2}
        student_predictions.sort(key=lambda x: (priority_map.get(x["risk_level"], 3), x.get("slope", 0)))

        return {
            "class_id": class_id,
            "total_analyzed": len(students),
            "high_risk_count": high_risk_count,
            "medium_risk_count": medium_risk_count,
            "low_risk_count": low_risk_count,
            "students": student_predictions
        }

    @staticmethod
    def recognize_student_from_image(db: Session, class_id: str, image_b64: str) -> Dict[str, Any]:
        """
        Decodes image, extracts face embedding, and matches against registered students in the class.
        """
        img = face_engine.decode_image_base64(image_b64)
        if img is None:
            return {"matched": False, "error": "Invalid image data"}

        query_emb = face_engine.extract_face_embedding(img)
        if query_emb is None:
            return {"matched": False, "error": "No face detected in provided image"}

        students = db.query(Student).filter(Student.class_id == class_id).all()
        known_embeddings = {}
        student_map = {}

        for s in students:
            student_map[s.student_id] = s
            if s.face_embedding:
                emb = face_engine.string_to_embedding(s.face_embedding)
                if emb is not None:
                    known_embeddings[s.student_id] = emb

        if not known_embeddings:
            return {
                "matched": False,
                "confidence": 0.0,
                "message": "No face templates are enrolled for this class. Use QR attendance or complete a consent-based enrollment first."
            }

        match_res = face_engine.match_face(query_emb, known_embeddings, threshold=0.65)
        if match_res and match_res.get("matched"):
            matched_student = student_map.get(match_res["student_id"])
            match_res["student_name"] = matched_student.name if matched_student else ""
            match_res["roll_number"] = matched_student.roll_number if matched_student else ""
            return match_res

        # If below threshold, return best candidate with details
        best_id = match_res.get("best_student_id")
        best_s = student_map.get(best_id) if best_id else None
        return {
            "matched": False,
            "student_id": best_id,
            "student_name": best_s.name if best_s else None,
            "confidence": match_res.get("confidence", 0.0),
            "message": "Confidence below threshold. Please reposition camera or use QR code."
        }


ai_service = AIService()
