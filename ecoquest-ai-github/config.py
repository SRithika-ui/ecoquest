"""Configuration settings for EcoQuest AI."""

import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent

IS_VERCEL = os.environ.get("VERCEL") == "1"

if IS_VERCEL:
    RUNTIME_DIR = Path("/tmp/ecoquest")
else:
    RUNTIME_DIR = BASE_DIR

DATA_DIR = RUNTIME_DIR / "data"
UPLOAD_DIR = RUNTIME_DIR / "uploads"
MODEL_DIR = BASE_DIR / "models"

DATA_DIR.mkdir(parents=True, exist_ok=True)
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)


class Config:
    """Application configuration loaded from environment variables with safe defaults."""

    SECRET_KEY = os.environ.get("ECOQUEST_SECRET_KEY", "ecoquest-ai-dev-secret-key-2026")
    TOKEN_EXPIRY_SECONDS = int(os.environ.get("TOKEN_EXPIRY_SECONDS", 60 * 60 * 24 * 7))
    MAX_CONTENT_LENGTH = 10 * 1024 * 1024  # 10 MB upload limit
    ALLOWED_EXTENSIONS = {"png", "jpg", "jpeg", "webp"}

    # Firebase configuration (set these in .env or environment to use live Firebase)
    FIREBASE_CREDENTIALS_PATH = os.environ.get(
        "FIREBASE_CREDENTIALS_PATH",
        str(BASE_DIR / "firebase_credentials.json"),
    )
    FIREBASE_STORAGE_BUCKET = os.environ.get("FIREBASE_STORAGE_BUCKET", "")

    # Optional Gemini API key for enhanced generative quizzes
    GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "")

    LOCAL_DB_PATH = str(DATA_DIR / "ecoquest_db.json")
    CLASSIFIER_MODEL_PATH = str(MODEL_DIR / "eco_image_classifier.joblib")
