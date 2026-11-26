"""
AI-Based Attendance Risk Prediction Model
Uses Scikit-learn to analyze historical attendance patterns and predict chronic absenteeism / dropout risk.
"""
import os
import pickle
import numpy as np
from sklearn.ensemble import RandomForestClassifier
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from typing import Dict, Any, List

from ml.preprocessing.feature_extractor import AttendanceFeatureExtractor

MODEL_PATH = os.path.join(os.path.dirname(__file__), "..", "models", "attendance_risk_model.pkl")


class AttendanceRiskPredictor:
    def __init__(self):
        self.model = None
        self._load_or_train()

    def _generate_training_data(self):
        """
        Synthesizes a realistic dataset of student attendance trajectories:
        Features: [overall_pct, m1, m2, m3, slope, streak]
        Labels: 0 (LOW), 1 (MEDIUM), 2 (HIGH)
        """
        np.random.seed(42)
        X = []
        y = []

        # 1. LOW Risk: Consistent high attendance (>80%), stable or improving
        for _ in range(300):
            m1 = np.random.uniform(85, 98)
            m2 = np.random.uniform(82, 98)
            m3 = np.random.uniform(85, 100)
            avg = (m1 + m2 + m3) / 3
            slope = (m3 - m1) / 2
            streak = np.random.choice([0, 1], p=[0.85, 0.15])
            X.append([avg, m1, m2, m3, slope, streak])
            y.append(0)  # LOW

        # 2. MEDIUM Risk: Borderline attendance (70% - 80%) or slight decline
        for _ in range(300):
            m1 = np.random.uniform(78, 88)
            m2 = np.random.uniform(72, 82)
            m3 = np.random.uniform(70, 78)
            avg = (m1 + m2 + m3) / 3
            slope = (m3 - m1) / 2
            streak = np.random.choice([0, 1, 2], p=[0.6, 0.3, 0.1])
            X.append([avg, m1, m2, m3, slope, streak])
            y.append(1)  # MEDIUM

        # 3. HIGH Risk: Sharp decline (e.g. 91% -> 78% -> 61%), overall < 70%, or high streak
        for _ in range(300):
            m1 = np.random.uniform(80, 95)
            m2 = np.random.uniform(65, 80)
            m3 = np.random.uniform(45, 65)  # rapid drop
            avg = (m1 + m2 + m3) / 3
            slope = (m3 - m1) / 2  # large negative slope
            streak = np.random.choice([1, 2, 3, 4, 5])
            X.append([avg, m1, m2, m3, slope, streak])
            y.append(2)  # HIGH

        return np.array(X), np.array(y)

    def _load_or_train(self):
        os.makedirs(os.path.dirname(MODEL_PATH), exist_ok=True)
        if os.path.exists(MODEL_PATH):
            try:
                with open(MODEL_PATH, "rb") as f:
                    self.model = pickle.load(f)
                    return
            except Exception:
                pass

        # Train baseline RandomForest model
        X, y = self._generate_training_data()
        pipeline = Pipeline([
            ("scaler", StandardScaler()),
            ("rf", RandomForestClassifier(n_estimators=100, max_depth=6, random_state=42))
        ])
        pipeline.fit(X, y)
        self.model = pipeline
        with open(MODEL_PATH, "wb") as f:
            pickle.dump(self.model, f)

    def predict_for_student(self, records: List[Dict[str, Any]], student_name: str = "Student") -> Dict[str, Any]:
        """
        Analyzes attendance history and produces risk assessment matching specification.
        """
        features, meta = AttendanceFeatureExtractor.compute_student_features(records)
        X_test = features.reshape(1, -1)

        pred_idx = int(self.model.predict(X_test)[0])
        probs = self.model.predict_proba(X_test)[0]

        # Manual safeguard: if slope is heavily negative (<= -12) or m3 <= 65%, force HIGH risk
        if meta.get("slope", 0) <= -12.0 or meta.get("m3", 100) < 65.0:
            pred_idx = 2

        risk_levels = ["LOW", "MEDIUM", "HIGH"]
        risk_str = risk_levels[pred_idx]
        confidence = round(float(probs[pred_idx]) * 100, 1)

        # Generate recommendation
        if risk_str == "HIGH":
            recommendation = "High risk of chronic absenteeism. Recommend immediate home visit or guardian counseling."
            flag_color = "red"
        elif risk_str == "MEDIUM":
            recommendation = "Moderate risk. Monitor weekly attendance and verify reasons for recent absences."
            flag_color = "amber"
        else:
            recommendation = "Normal attendance pattern. Student is meeting regular attendance benchmarks."
            flag_color = "green"

        return {
            "student_name": student_name,
            "overall_attendance_pct": meta["overall_pct"],
            "monthly_breakdown": meta["monthly_breakdown"],
            "m1": meta.get("m1"),
            "m2": meta.get("m2"),
            "m3": meta.get("m3"),
            "trend": meta["trend"],
            "slope": meta["slope"],
            "recent_streak": meta["streak"],
            "risk_level": risk_str,
            "confidence_pct": confidence,
            "recommendation": recommendation,
            "flag_color": flag_color,
            "disclaimer": "The prediction is intended as an early-warning indicator and should not be treated as a definitive judgment about a student."
        }


# Singleton instance for quick access
risk_predictor = AttendanceRiskPredictor()
