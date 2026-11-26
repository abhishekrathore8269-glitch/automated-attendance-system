"""
Automated Attendance System for Rural Schools - FastAPI Backend
Main Application Entry Point
"""
import os
import logging
import sys
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse

# Allow `python backend/app/main.py` as well as `python -m uvicorn ...`.
PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from sqlalchemy import text
from backend.app.database.connection import init_db, BASE_DIR, engine
from backend.app.routes.auth import router as auth_router
from backend.app.routes.classes import router as classes_router
from backend.app.routes.teachers import router as teachers_router
from backend.app.routes.students import router as students_router
from backend.app.routes.attendance import router as attendance_router
from backend.app.routes.sync import router as sync_router
from backend.app.routes.analytics import router as analytics_router
from backend.app.routes.notifications import router as notifications_router
from backend.app.routes.ml_routes import router as ml_router


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup: ensure tables and demo data are initialized
    init_db()
    yield


app = FastAPI(
    title="Automated Attendance System for Rural Schools",
    description="AI-enabled, offline-first attendance management platform with QR scanning, Face Recognition, and Scikit-learn Risk Prediction.",
    version="1.0.0",
    lifespan=lifespan
)

# CORS configuration for cross-origin mobile/tablet access
app.add_middleware(
    CORSMiddleware,
    allow_origins=[origin.strip() for origin in os.getenv("CORS_ORIGINS", "http://127.0.0.1:8000,http://localhost:8000").split(",") if origin.strip()],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Mount static folder for QR codes, photos, JS/CSS
STATIC_DIR = os.path.join(BASE_DIR, "frontend", "static")
os.makedirs(STATIC_DIR, exist_ok=True)
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")

# Include Routers
app.include_router(auth_router)
app.include_router(classes_router)
app.include_router(teachers_router)
app.include_router(students_router)
app.include_router(attendance_router)
app.include_router(sync_router)
app.include_router(analytics_router)
app.include_router(notifications_router)
app.include_router(ml_router)


@app.get("/")
def serve_index():
    index_file = os.path.join(BASE_DIR, "frontend", "index.html")
    if os.path.exists(index_file):
        return FileResponse(index_file)
    return {"message": "Automated Attendance System Backend is Running", "docs": "/docs"}


@app.get("/health")
def health_check():
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
        database_status = "connected"
    except Exception:
        logging.exception("Health check database probe failed")
        database_status = "unavailable"
    return {
        "status": "healthy" if database_status == "connected" else "degraded",
        "database": database_status,
        "system": "Automated Attendance System for Rural Schools",
        "version": "1.0.0",
        "offline_sync_support": "server-side demo queue",
        "ai_risk_prediction": "synthetic-data prototype",
        "face_recognition": "experimental prototype"
    }


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "backend.app.main:app",
        host=os.getenv("HOST", "127.0.0.1"),
        port=int(os.getenv("PORT", "8000")),
        reload=True
    )
