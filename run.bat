@echo off
title VoiceGuard AI - Voice Agent Safety & Compliance Monitor
cd /d "%~dp0"

set "PYTHON_EXE=C:\Users\yadav\AppData\Local\Python\pythoncore-3.14-64\python.exe"
if not exist "%PYTHON_EXE%" (
    set "PYTHON_EXE=python"
)

if not exist "frontend\dist\index.html" (
    echo [VoiceGuard AI] Building frontend bundle...
    pushd frontend
    if not exist "node_modules" (
        call npm.cmd install
    )
    call npm.cmd run build
    popd
)

set "VOICEGUARD_SEED_SAMPLES=1"
echo [VoiceGuard AI] Starting unified dashboard + API on http://127.0.0.1:8000
"%PYTHON_EXE%" -m uvicorn src.main:app --host 127.0.0.1 --port 8000
pause
