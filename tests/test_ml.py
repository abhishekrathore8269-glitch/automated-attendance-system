"""
Unit Tests for AI Attendance Risk Prediction & Trend Extraction
"""
import pytest
from ml.attendance_prediction.predictor import risk_predictor
from ml.preprocessing.feature_extractor import AttendanceFeatureExtractor


def test_feature_extractor():
    sample_records = [
        {"date": "2026-06-01", "status": "Present"},
        {"date": "2026-06-02", "status": "Present"},
        {"date": "2026-07-01", "status": "Present"},
        {"date": "2026-07-02", "status": "Absent"},
        {"date": "2026-08-01", "status": "Absent"},
        {"date": "2026-08-02", "status": "Absent"}
    ]
    features, meta = AttendanceFeatureExtractor.compute_student_features(sample_records)
    assert len(features) == 6
    assert meta["overall_pct"] == 50.0
    assert meta["streak"] == 3
    assert "Decreasing" in meta["trend"] or meta["slope"] < 0


def test_ravi_high_risk_prediction():
    """
    Validates page 7 specification test case:
    Student: Ravi
    June -> 91%
    July -> 78%
    August -> 61%
    Trend -> Decreasing
    Risk Level -> HIGH
    """
    records = []
    # June: 91% (e.g. 25 days, 23 present, 2 absent)
    # Using modulo 28 ensures days are strictly valid in all months
    records += [{"date": f"2026-06-{(i % 28) + 1:02d}", "status": "Present"} for i in range(91)]
    records += [{"date": f"2026-06-{(i % 28) + 1:02d}", "status": "Absent"} for i in range(9)]
    # July: 78%
    records += [{"date": f"2026-07-{(i % 28) + 1:02d}", "status": "Present"} for i in range(78)]
    records += [{"date": f"2026-07-{(i % 28) + 1:02d}", "status": "Absent"} for i in range(22)]
    # August: 61%
    records += [{"date": f"2026-08-{(i % 28) + 1:02d}", "status": "Present"} for i in range(61)]
    records += [{"date": f"2026-08-{(i % 28) + 1:02d}", "status": "Absent"} for i in range(39)]

    pred = risk_predictor.predict_for_student(records, student_name="Ravi")
    assert pred["risk_level"] == "HIGH"
    assert pred["trend"] == "Decreasing"
    assert "chronic absenteeism" in pred["recommendation"].lower()
    assert pred["student_name"] == "Ravi"


def test_healthy_student_low_risk():
    records = []
    for month in ["06", "07", "08"]:
        records += [{"date": f"2026-{month}-{(i % 28) + 1:02d}", "status": "Present"} for i in range(95)]
        records += [{"date": f"2026-{month}-{(i % 28) + 1:02d}", "status": "Absent"} for i in range(5)]

    pred = risk_predictor.predict_for_student(records, student_name="Priya")
    assert pred["risk_level"] == "LOW"
    assert pred["student_name"] == "Priya"
