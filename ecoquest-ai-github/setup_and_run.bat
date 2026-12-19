@echo off
setlocal
cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
    echo [EcoQuest AI] Creating Python virtual environment...
    python -m venv .venv
    if errorlevel 1 (
        py -m venv .venv
    )
)

echo [EcoQuest AI] Installing dependencies from requirements.txt...
.venv\Scripts\python.exe -m pip install --upgrade pip
.venv\Scripts\python.exe -m pip install -r requirements.txt

echo [EcoQuest AI] Starting server at http://127.0.0.1:5000 ...
start "" http://127.0.0.1:5000
.venv\Scripts\python.exe app.py
