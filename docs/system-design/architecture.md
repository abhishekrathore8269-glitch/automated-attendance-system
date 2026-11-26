# System Architecture: Automated Attendance System for Rural Schools

## 1. Executive Overview

The **Automated Attendance System for Rural Schools** is an AI-enabled, offline-first digital attendance platform designed specifically for educational institutions operating in environments with intermittent, unreliable, or absent internet connectivity.

The system replaces error-prone, time-consuming manual paper registers with automated **QR Code Scanning** and **Computer Vision Face Recognition**, with a FastAPI backend and SQLAlchemy central database (SQLite for local development and MySQL in Docker). The current archive includes a server-side SQLite demonstration queue; a true device-side offline client remains a required implementation task.

---

## 2. High-Level Architecture Diagram

```mermaid
flowchart TD
    subgraph ClientLayer ["Teacher Edge Device / Client"]
        T["Teacher Login & UI"] --> AE["Attendance Engine"]
        AE --> QR["QR Code Scanner"]
        AE --> FR["OpenCV Face Recognition"]
        QR --> VAL["Session & Duplicate Validator"]
        FR --> VAL
        VAL --> LDB[("Local SQLite Database\n(offline_attendance.db)")]
    end

    subgraph NetworkLayer ["Connectivity Gate"]
        LDB --> NET{"Internet\nAvailable?"}
        NET -- "NO (Offline)" --> OFF["Store in Local Queue\n(sync_status = 'Pending')"]
        NET -- "YES (Connected)" --> SYNC["Auto Sync Worker\n(Push Queue)"]
    end

    subgraph BackendLayer ["Central Cloud / Server"]
        SYNC --> API["FastAPI Backend Server\n(/api/sync/push)"]
        API --> CR["Conflict Resolution Engine\n(Idempotent Upsert)"]
        CR --> CDB[("Central Database\n(MySQL / SQLite)")]
        CDB --> REP["Attendance Reports & Analytics"]
        CDB --> AI["Scikit-Learn ML Risk Engine\n(Dropout Early Warning)"]
        CDB --> NOTIF["Parent Notification Service\n(SMS / Push Alerts)"]
    end
```

---

## 3. Component Breakdown

### 3.1 Teacher Edge Device (Client Application)
- **Role-Based Authentication**: Secure JWT-based authentication storing credentials locally.
- **Attendance Engine**:
  - **QR Code Scanning**: Each student possesses a unique QR badge (signed/revocable QR credentials are a production hardening requirement) containing student ID, enrollment details, and session metadata.
  - **Face Recognition**: Experimental OpenCV image descriptors. This is not a production-grade biometric recognition system and must not be enabled for real student decisions without consent, validation and privacy review.
- **Local SQLite Database (`offline_attendance.db`)**: The server-side demo queue captures pending records in SQLite. It does not keep a browser or teacher device operational if the server is unreachable.

### 3.2 Offline-First Sync Gateway
- Operates transparently without requiring teacher intervention.
- Periodically pings the central `/health` and `/api/sync/status` endpoints.
- When an active network interface is detected, flushes the pending queue and updates the local sync status to `Synced ✓`.

### 3.3 Central FastAPI Backend
- RESTful microservice built with Python 3 and SQLAlchemy ORM.
- Exposes modular endpoints for authentication, class rosters, attendance verification, parent messaging, and analytics.

### 3.4 AI Attendance Risk Prediction Engine
- Uses a **Scikit-learn RandomForest prototype trained on synthetic demonstration data**; it is not validated for real-world student risk decisions.
- Extracts a 6-dimensional feature vector per student:
  $$\mathbf{x} = [\text{overall\_pct}, \text{month}_1, \text{month}_2, \text{month}_3, \text{trend\_slope}, \text{streak}]$$
- Classifies risk levels into `LOW`, `MEDIUM`, and `HIGH` to empower teachers with early-warning dropout signals before students fall critically behind.

### 3.5 Automated Parent Notification Dispatcher
- Detects student absences upon attendance session completion.
- Creates notification outbox records. A real SMS/push/voice provider integration and delivery confirmation are not included.
