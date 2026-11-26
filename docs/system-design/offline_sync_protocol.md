# Offline Data Synchronization Protocol & Conflict Handling

## 1. Protocol Overview

Rural school environments suffer from frequent network dropouts and remote offline operation. This document describes the intended offline workflow for the **Automated Attendance System**. The current server-side demo queue provides transactional validation and idempotent ingestion, but it does not guarantee device-side offline capture or zero data loss when the server is unreachable.

---

## 2. Sync Lifecycle State Machine

> Implementation note: this diagram describes the target client/server lifecycle. In the current archive, SQLite is a server-side demo queue; a Flutter/PWA device queue and automatic network retry worker remain outstanding.

```mermaid
stateDiagram-v2
    [*] --> Disconnected: Teacher in Rural Classroom
    Disconnected --> OfflineRecord: Scan QR or Face
    OfflineRecord --> LocalStorage: Write to SQLite (sync_status = 'Pending')
    LocalStorage --> NetworkCheck: Periodic or Manual Poll
    NetworkCheck --> LocalStorage: No Internet
    NetworkCheck --> SyncPush: Internet Restored
    SyncPush --> ServerReconcile: POST /api/sync/push
    ServerReconcile --> ConflictCheck: Check (student_id, class_id, date)
    ConflictCheck --> UpsertDatabase: Idempotent Write
    UpsertDatabase --> ClientAck: Return SyncPushResponse
    ClientAck --> MarkSynced: Update SQLite (sync_status = 'Synced ✓')
    MarkSynced --> [*]
```

---

## 3. Data Schemas

### 3.1 Edge SQLite Schema (`offline_attendance.db`)

```sql
CREATE TABLE offline_attendance (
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
);
```

### 3.2 Sync Push Request Payload (`POST /api/sync/push`)

```json
{
  "device_id": "TEACHER-TABLET-8A",
  "records": [
    {
      "attendance_id": "OFF-B18C29FA",
      "student_id": "ST101",
      "class_id": "CLS-8A",
      "date": "2026-08-31",
      "time": "08:58:12",
      "status": "Absent",
      "attendance_method": "QR Code"
    }
  ]
}
```

---

## 4. Conflict Resolution Strategy

### Rule 1: Natural Compound Key Uniqueness
The current schema is uniquely keyed by `(student_id, class_id, date)`, so it supports one official record per class/day. The synopsis calls for attendance sessions; add a session ID and enforce uniqueness per session before using multiple sessions/subjects in a day.

### Rule 2: Idempotent Upsert (Last Write Wins)

The current service validates student/class membership and supported values, and rolls back the whole batch if any row is invalid. Conflicts are reconciled with last-write-wins semantics; production deployments should add explicit conflict review/audit history.
If a record for `(student_id, class_id, date)` already exists on the central database (e.g., if a teacher modified a student from `Absent` to `Present` while offline):
1. The server updates the status, method, and recording time.
2. The server sets `sync_status = 'Synced'` and stamps the current server timestamp `synced_at`.
3. No duplicate rows or primary key collision errors are raised.

### Rule 3: Client State Transition
Upon receipt of `SyncPushResponse` with `success = true`, the client executes:
```sql
UPDATE offline_attendance
SET sync_status = 'Synced', synced_at = :server_timestamp
WHERE attendance_id IN (:synced_ids);
```
