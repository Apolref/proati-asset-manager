@echo off
title PROATI Asset Manager
cd /d "%~dp0\.."

if not exist ".venv\Scripts\python.exe" (
    echo [PROATI] Criando ambiente virtual Python na primeira execucao...
    python -m venv .venv
    .venv\Scripts\pip install --upgrade pip
    .venv\Scripts\pip install -e .
)

echo [PROATI] Iniciando servidor local em http://127.0.0.1:8000 ...
start "" http://127.0.0.1:8000
.venv\Scripts\uvicorn proati.main:app --host 0.0.0.0 --port 8000
pause
