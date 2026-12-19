#!/usr/bin/env bash
set -e
cd "$(dirname "$0")"

if [ ! -d ".venv" ]; then
  echo "[EcoQuest AI] Creating Python virtual environment..."
  python3 -m venv .venv
fi

echo "[EcoQuest AI] Installing dependencies from requirements.txt..."
.venv/bin/python -m pip install --upgrade pip
.venv/bin/python -m pip install -r requirements.txt

echo "[EcoQuest AI] Starting server at http://127.0.0.1:5000 ..."
.venv/bin/python app.py
