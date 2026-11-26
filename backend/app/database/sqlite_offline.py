"""
Edge / Client SQLite Offline Database Manager
Provides a server-side SQLite demonstration queue. Device-side offline capture is a separate client requirement.
"""
import sqlite3
import os
import uuid
from datetime import datetime, date, time
from typing import List, Dict, Any, Optional

BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
OFFLINE_DB_PATH = os.getenv("OFFLINE_DB_PATH", os.path.join(BASE_DIR, "offline_attendance.db"))


class OfflineDatabaseManager:
    def __init__(self, db_path: str = OFFLINE_DB_PATH):
        self.db_path = db_path
        os.makedirs(os.path.dirname(os.path.abspath(self.db_path)), exist_ok=True)
        self._init_offline_schema()

    def _get_connection(self):
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_offline_schema(self):
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
            CREATE TABLE IF NOT EXISTS offline_attendance (
                attendance_id TEXT PRIMARY KEY,
                student_id TEXT NOT NULL,
                class_id TEXT NOT NULL,
                date TEXT NOT NULL,
                time TEXT NOT NULL,
                status TEXT NOT NULL,
                attendance_method TEXT NOT NULL,
                sync_status TEXT NOT NULL DEFAULT 'Pending',
                synced_at TEXT,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(student_id, class_id, date)
            )
            """)
            cursor.execute("""
            CREATE TABLE IF NOT EXISTS offline_cached_students (
                student_id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                roll_number TEXT NOT NULL,
                class_id TEXT NOT NULL,
                section TEXT NOT NULL,
                parent_phone TEXT NOT NULL,
                photo TEXT,
                qr_code_data TEXT
            )
            """)
            conn.commit()

    def record_offline_attendance(
        self,
        student_id: str,
        class_id: str,
        date_str: str,
        time_str: str,
        status: str = "Present",
        method: str = "QR Code"
    ) -> Dict[str, Any]:
        """
        Records attendance locally in edge SQLite DB with status 'Pending'.
        Prevents duplicate attendance within the same session.
        """
        if status not in {"Present", "Absent", "Late"}:
            raise ValueError("Status must be Present, Absent, or Late")
        if method not in {"Manual", "QR Code", "Face Recognition"}:
            raise ValueError("Unsupported attendance method")
        date.fromisoformat(date_str)
        time.fromisoformat(time_str)
        if not student_id or not class_id:
            raise ValueError("Student ID and class ID are required")
        att_id = f"OFF-{uuid.uuid4().hex[:8].upper()}"
        with self._get_connection() as conn:
            cursor = conn.cursor()
            # Upsert / duplicate handling
            cursor.execute("""
            INSERT INTO offline_attendance (attendance_id, student_id, class_id, date, time, status, attendance_method, sync_status)
            VALUES (?, ?, ?, ?, ?, ?, ?, 'Pending')
            ON CONFLICT(student_id, class_id, date) DO UPDATE SET
                time = excluded.time,
                status = excluded.status,
                attendance_method = excluded.attendance_method,
                sync_status = 'Pending'
            """, (att_id, student_id, class_id, date_str, time_str, status, method))
            conn.commit()

            cursor.execute("SELECT * FROM offline_attendance WHERE student_id = ? AND class_id = ? AND date = ?", (student_id, class_id, date_str))
            row = cursor.fetchone()
            return dict(row)

    def get_pending_records(self) -> List[Dict[str, Any]]:
        """Returns all locally stored records waiting for synchronization."""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM offline_attendance WHERE sync_status = 'Pending' ORDER BY created_at ASC")
            return [dict(row) for row in cursor.fetchall()]

    def mark_records_synced(self, attendance_ids: List[str], synced_at_str: Optional[str] = None):
        """Updates sync status from 'Pending' to 'Synced'."""
        if not attendance_ids:
            return
        if not synced_at_str:
            synced_at_str = datetime.now().astimezone().strftime("%Y-%m-%d %H:%M:%S")

        with self._get_connection() as conn:
            cursor = conn.cursor()
            placeholders = ",".join("?" for _ in attendance_ids)
            cursor.execute(f"""
            UPDATE offline_attendance
            SET sync_status = 'Synced', synced_at = ?
            WHERE attendance_id IN ({placeholders})
            """, [synced_at_str] + attendance_ids)
            conn.commit()

    def get_offline_summary(self, class_id: str, date_str: str) -> Dict[str, Any]:
        """Returns local attendance statistics for teachers viewing offline dashboard."""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
            SELECT status, count(*) as cnt 
            FROM offline_attendance 
            WHERE class_id = ? AND date = ? 
            GROUP BY status
            """, (class_id, date_str))
            rows = cursor.fetchall()
            stats = {r["status"]: r["cnt"] for r in rows}
            total = sum(stats.values())
            present = stats.get("Present", 0)
            absent = stats.get("Absent", 0)
            pct = round((present / total) * 100, 1) if total > 0 else 0.0
            return {
                "class_id": class_id,
                "date": date_str,
                "total_recorded": total,
                "present": present,
                "absent": absent,
                "percentage": pct
            }


offline_db = OfflineDatabaseManager()
