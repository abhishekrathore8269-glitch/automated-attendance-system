
@echo off
title Automated Attendance System

cd /d "%~dp0"

echo ========================================
echo   AUTOMATED ATTENDANCE SYSTEM
echo ========================================

echo Starting virtual environment...

call .venv\Scripts\activate.bat

echo Starting FastAPI server...

start "" http://127.0.0.1:8000

python -m uvicorn backend.app.main:app --reload

pause
