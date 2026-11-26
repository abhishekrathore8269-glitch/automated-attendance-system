"""
Attendance Data Feature Extractor for AI/ML Risk Analysis
Extracts monthly percentages, trend slopes, streaks, and absenteeism patterns.
"""
from datetime import datetime, date
from typing import List, Dict, Any, Tuple
import numpy as np


class AttendanceFeatureExtractor:
    @staticmethod
    def extract_monthly_rates(records: List[Dict[str, Any]]) -> Dict[str, float]:
        """
        Groups records by month (YYYY-MM) and computes attendance percentage.
        Records should have 'date' and 'status' ('Present' or 'Absent').
        """
        months_dict: Dict[str, Dict[str, int]] = {}
        for r in records:
            d_val = r["date"]
            if isinstance(d_val, str):
                d_val = datetime.strptime(d_val[:10], "%Y-%m-%d").date()
            month_key = d_val.strftime("%Y-%m")
            if month_key not in months_dict:
                months_dict[month_key] = {"total": 0, "present": 0}
            months_dict[month_key]["total"] += 1
            if r.get("status") in ("Present", "Late"):
                months_dict[month_key]["present"] += 1

        result = {}
        for m, counts in sorted(months_dict.items()):
            pct = round((counts["present"] / counts["total"]) * 100, 1) if counts["total"] > 0 else 0.0
            result[m] = pct
        return result

    @staticmethod
    def compute_student_features(records: List[Dict[str, Any]]) -> Tuple[np.ndarray, Dict[str, Any]]:
        """
        Computes 6-dimensional feature vector:
        [avg_rate, month1_rate, month2_rate, month3_rate, trend_slope, recent_absent_streak]
        """
        if not records:
            # Default fallback for new students
            return np.array([85.0, 85.0, 85.0, 85.0, 0.0, 0.0]), {
                "overall_pct": 85.0,
                "months": {},
                "trend": "Stable",
                "streak": 0
            }

        sorted_records = sorted(records, key=lambda x: str(x["date"]))
        total = len(sorted_records)
        present = sum(1 for r in sorted_records if r.get("status") in ("Present", "Late"))
        overall_pct = round((present / total) * 100, 1) if total > 0 else 0.0

        monthly = AttendanceFeatureExtractor.extract_monthly_rates(sorted_records)
        month_vals = list(monthly.values())

        if len(month_vals) >= 3:
            m1, m2, m3 = month_vals[-3], month_vals[-2], month_vals[-1]
        elif len(month_vals) == 2:
            m1, m2, m3 = month_vals[0], month_vals[0], month_vals[1]
        elif len(month_vals) == 1:
            m1, m2, m3 = month_vals[0], month_vals[0], month_vals[0]
        else:
            m1 = m2 = m3 = overall_pct

        # Trend slope calculation using simple linear regression over last 3 periods
        x = np.array([1.0, 2.0, 3.0])
        y = np.array([m1, m2, m3])
        slope = round(float(np.polyfit(x, y, 1)[0]), 2) if len(month_vals) >= 2 else 0.0

        if slope <= -5.0:
            trend_str = "Decreasing"
        elif slope >= 5.0:
            trend_str = "Improving"
        else:
            trend_str = "Stable"

        # Calculate recent absent streak
        streak = 0
        for r in reversed(sorted_records):
            if r.get("status") == "Absent":
                streak += 1
            else:
                break

        features = np.array([overall_pct, m1, m2, m3, slope, float(streak)], dtype=float)
        meta = {
            "overall_pct": overall_pct,
            "monthly_breakdown": monthly,
            "trend": trend_str,
            "slope": slope,
            "streak": streak,
            "m1": m1,
            "m2": m2,
            "m3": m3
        }
        return features, meta
