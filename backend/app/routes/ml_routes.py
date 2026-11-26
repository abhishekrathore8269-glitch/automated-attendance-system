"""
AI / Machine Learning Routes
Provides Attendance Risk Prediction and Face Recognition diagnostics.
"""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from typing import Dict, Any, List
from pydantic import BaseModel

from backend.app.database.connection import get_db
from backend.app.services.auth_service import get_current_user
from backend.app.services.ai_service import ai_service
from ml.attendance_prediction.predictor import risk_predictor

router = APIRouter(dependencies=[Depends(get_current_user)], prefix="/api/ml", tags=["Machine Learning"])


class TrajectorySimulationRequest(BaseModel):
    student_name: str = "Test Student"
    month1_pct: float = 91.0  # June
    month2_pct: float = 78.0  # July
    month3_pct: float = 61.0  # August
    recent_streak: int = 5


@router.get("/risk-overview/{class_id}")
def get_class_risk_overview(class_id: str, db: Session = Depends(get_db)):
    """
    Evaluates all students in a class with the Scikit-learn Attendance Risk Model.
    """
    return ai_service.get_class_risk_overview(db, class_id)


@router.get("/predict-student/{student_id}")
def get_student_risk(student_id: str, db: Session = Depends(get_db)):
    """
    Returns AI risk breakdown for a single student (e.g. Ravi ST101).
    """
    try:
        return ai_service.predict_student_risk(db, student_id)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))


@router.post("/simulate-trajectory")
def simulate_trajectory(req: TrajectorySimulationRequest):
    """
    Allows teachers or evaluators to test custom attendance drops/rises with the ML model.
    """
    # Create synthetic records matching requested monthly rates
    records = []
    # Month 1
    p1 = int(req.month1_pct * 0.2)
    a1 = 20 - p1
    records += [{"date": f"2026-06-{i+1:02d}", "status": "Present"} for i in range(p1)]
    records += [{"date": f"2026-06-{p1+i+1:02d}", "status": "Absent"} for i in range(a1)]

    # Month 2
    p2 = int(req.month2_pct * 0.2)
    a2 = 20 - p2
    records += [{"date": f"2026-07-{i+1:02d}", "status": "Present"} for i in range(p2)]
    records += [{"date": f"2026-07-{p2+i+1:02d}", "status": "Absent"} for i in range(a2)]

    # Month 3
    p3 = int(req.month3_pct * 0.2)
    a3 = 20 - p3
    records += [{"date": f"2026-08-{i+1:02d}", "status": "Present"} for i in range(p3)]
    records += [{"date": f"2026-08-{p3+i+1:02d}", "status": "Absent"} for i in range(a3)]

    res = risk_predictor.predict_for_student(records, student_name=req.student_name)
    return res
