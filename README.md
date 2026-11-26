# Automated Attendance System for Rural Schools

An academic reference implementation of an offline-oriented attendance platform. The implementation follows the supplied synopsis where practical: FastAPI, central MySQL (Docker), SQLite local queue, QR attendance, reports, ML risk indicators and an optional experimental face-matching module.

> **Deployment status:** This is a runnable project/demo, not a certified production school-management product. Before real student data is used, complete the security, privacy, mobile-offline, biometric, operational and regulatory work listed in `docs/PRODUCTION_READINESS.md`. In particular, the browser's offline toggle is a demonstration; durable device-side offline capture requires the Flutter/IndexedDB client described in the synopsis.

## Features

- FastAPI REST API and responsive browser dashboard.
- Teacher/admin sign-in with bearer-token authentication on application API routers.
- PBKDF2-HMAC-SHA256 password hashes with random salts; successful logins upgrade legacy SHA-256 demo hashes.
- Student/class/teacher management and QR asset generation.
- Attendance recording, roster updates, QR scanning and duplicate protection.
- SQLite pending queue and central synchronization with transactional validation.
- Attendance reports, analytics and early-warning risk indicators.
- Optional OpenCV face-matching prototype. It fails closed when no face is detected; it is not a production biometric identification system.
- Notification outbox records. Actual SMS/push/voice delivery requires a configured provider integration; the demo does not claim that a message was delivered.

## Requirements

- Python 3.11 recommended.
- Windows, macOS or Linux.
- MySQL 8.0+ only for the Docker deployment. Local development uses SQLite by default.

## Local development (Windows PowerShell)

```powershell
# From the extracted project root
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r backend\requirements.txt
python -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000 --reload
```

If PowerShell blocks activation, use Command Prompt:

```bat
.venv\Scripts\activate.bat
```

Open:

- Dashboard: http://127.0.0.1:8000/
- API docs: http://127.0.0.1:8000/docs
- Health: http://127.0.0.1:8000/health

The supplied demo archive includes a pre-initialized `attendance_central.db` with sample users, classes, teachers, 15 students and historical attendance records, plus an `offline_attendance.db` with its schema and cached student roster. If either database is deleted, the backend recreates it on startup (the central database is re-seeded when empty). Development-only credentials:

| Role | Username | Password |
|---|---|---|
| Admin | `admin` | `admin123` |
| Teacher | `ananya.teacher` | `teacher123` |
| Teacher | `rajesh.teacher` | `teacher123` |

Change these immediately if the demo database is reused. These credentials must never be used in a real deployment. The first successful login upgrades a legacy demo password hash to PBKDF2.

## Docker deployment (MySQL)

1. Copy `.env.example` to `.env`.
2. Replace every placeholder. Use long, unique, URL-safe passwords and a random JWT secret. Set a bootstrap admin username/password (minimum 12 characters).
3. Run:

```bash
docker compose up --build -d
```

4. Open http://localhost:8000/ and sign in with the bootstrap admin credentials from `.env`.
5. Inspect logs with `docker compose logs -f backend` and stop with `docker compose down`.

The MySQL data and edge SQLite queue are stored in named Docker volumes. Back them up before upgrades. Do not commit `.env` to source control.

## Tests and static checks

```bash
python -m compileall -q backend ml tests
python -m pytest tests -v
node --check frontend/static/js/app.js   # if Node.js is installed
```

The automated suite covers password hashing/migration, token authentication, protected API access, student validation, attendance deduplication, ML feature behavior and transactional sync rejection.

## Main project structure

```text
backend/app/       FastAPI app, SQLAlchemy models, schemas, routes and services
frontend/          Browser dashboard and static QR/photo assets
ml/                Attendance-risk prototype and optional OpenCV module
database/          SQL reference schema and seed data
docs/              Architecture, sync protocol and production-readiness notes
tests/             Pytest unit/integration tests
```

## Synopsis alignment

The supplied synopsis specifies a Flutter teacher app, React dashboard, FastAPI, MySQL central database, SQLite edge storage, QR/optional face recognition, reporting, AI/ML risk analysis and guardian notifications. This archive currently provides a browser dashboard rather than a Flutter application, a SQLAlchemy backend that supports SQLite locally and MySQL in Docker, and a server-side SQLite demonstration queue. Read `docs/PRODUCTION_READINESS.md` for the gaps that must be closed before claiming full synopsis completion.
