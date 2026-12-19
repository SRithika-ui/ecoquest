"""End-to-end automated test suite for EcoQuest AI."""

from __future__ import annotations

import io
import os
import sys
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from app import create_app


def _make_tree_image_bytes() -> bytes:
    """Create a synthetic realistic outdoor tree/foliage+soil PNG image."""
    rng = np.random.default_rng(7)
    arr = np.zeros((160, 160, 3), dtype=np.uint8)
    # Top sky/canopy + lush green foliage in upper/middle
    arr[:110, :, 0] = rng.integers(35, 85, size=(110, 160), dtype=np.uint8)
    arr[:110, :, 1] = rng.integers(120, 200, size=(110, 160), dtype=np.uint8)
    arr[:110, :, 2] = rng.integers(25, 75, size=(110, 160), dtype=np.uint8)
    # Sky patch at very top left
    arr[:35, :70, 0] = 95
    arr[:35, :70, 1] = 170
    arr[:35, :70, 2] = 225
    # Rich soil & bark at bottom
    arr[110:, :, 0] = rng.integers(95, 145, size=(50, 160), dtype=np.uint8)
    arr[110:, :, 1] = rng.integers(60, 95, size=(50, 160), dtype=np.uint8)
    arr[110:, :, 2] = rng.integers(30, 55, size=(50, 160), dtype=np.uint8)
    buf = io.BytesIO()
    Image.fromarray(arr, mode="RGB").save(buf, format="PNG")
    return buf.getvalue()


def _make_blank_image_bytes() -> bytes:
    """Create a flat solid-gray blank image that AI must reject."""
    arr = np.full((160, 160, 3), 128, dtype=np.uint8)
    buf = io.BytesIO()
    Image.fromarray(arr, mode="RGB").save(buf, format="PNG")
    return buf.getvalue()


@pytest.fixture()
def client(tmp_path: Path):
    app = create_app(
        {
            "TESTING": True,
            "LOCAL_DB_PATH": str(tmp_path / "test_db.json"),
            "UPLOAD_DIR": str(tmp_path / "uploads"),
            "FIREBASE_CREDENTIALS_PATH": str(tmp_path / "nonexistent_firebase.json"),
            "CLASSIFIER_MODEL_PATH": str(tmp_path / "model.joblib"),
        }
    )
    with app.test_client() as test_client:
        yield test_client


def test_system_status_and_seed_data(client):
    res = client.get("/api/system/status")
    assert res.status_code == 200
    body = res.get_json()
    assert body["participating_colleges"] >= 5
    assert body["registered_students"] >= 7

    cols = client.get("/api/colleges").get_json()["colleges"]
    assert len(cols) >= 5


def test_register_login_and_me(client):
    reg = client.post(
        "/api/auth/register",
        json={
            "name": "Priya Nair",
            "email": "priya@ecoquest.edu",
            "password": "Password123!",
            "college_id": "col_greentech",
            "department": "Sustainability",
        },
    )
    assert reg.status_code == 201
    token = reg.get_json()["token"]
    assert reg.get_json()["user"]["points"] == 50

    login = client.post(
        "/api/auth/login",
        json={"email": "priya@ecoquest.edu", "password": "Password123!"},
    )
    assert login.status_code == 200
    assert login.get_json()["user"]["name"] == "Priya Nair"

    me = client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me.status_code == 200
    assert me.get_json()["user"]["email"] == "priya@ecoquest.edu"


def test_ai_photo_verification_accept_reject_and_duplicate(client):
    reg = client.post(
        "/api/auth/register",
        json={
            "name": "Test Runner",
            "email": "runner@ecoquest.edu",
            "password": "Password123!",
            "college_id": "col_emerald",
        },
    )
    token = reg.get_json()["token"]
    headers = {"Authorization": f"Bearer {token}"}

    # 1. Blank image must be rejected and award 0 points
    blank_res = client.post(
        "/api/activities/submit",
        headers=headers,
        data={
            "challenge_id": "chal_tree_sapling",
            "notes": "Fake blank upload",
            "photo": (io.BytesIO(_make_blank_image_bytes()), "blank.png"),
        },
        content_type="multipart/form-data",
    )
    assert blank_res.status_code == 200
    blank_body = blank_res.get_json()
    assert blank_body["verification"]["verified"] is False
    assert blank_body["points_awarded"] == 0
    assert blank_body["user"]["points"] == 50

    # 2. Mismatched image (tree foliage photo submitted for water_energy_saving) must reject
    mismatch_res = client.post(
        "/api/activities/submit",
        headers=headers,
        data={
            "challenge_id": "chal_water_energy",
            "photo": (io.BytesIO(_make_tree_image_bytes()), "tree.png"),
        },
        content_type="multipart/form-data",
    )
    assert mismatch_res.status_code == 200
    assert mismatch_res.get_json()["verification"]["verified"] is False

    # 3. Matching tree foliage+soil photo submitted for tree_planting must verify and award points + First Sprout badge
    tree_bytes = _make_tree_image_bytes()
    valid_res = client.post(
        "/api/activities/submit",
        headers=headers,
        data={
            "challenge_id": "chal_tree_sapling",
            "notes": "Planted neem sapling",
            "photo": (io.BytesIO(tree_bytes), "sapling.png"),
        },
        content_type="multipart/form-data",
    )
    assert valid_res.status_code == 200
    valid_body = valid_res.get_json()
    assert valid_body["verification"]["verified"] is True
    assert valid_body["points_awarded"] >= 120
    assert "first_sprout" in valid_body["user"]["badges"]

    # 4. Resubmitting the exact same photo must be blocked as duplicate
    dup_res = client.post(
        "/api/activities/submit",
        headers=headers,
        data={
            "challenge_id": "chal_tree_sapling",
            "photo": (io.BytesIO(tree_bytes), "sapling_copy.png"),
        },
        content_type="multipart/form-data",
    )
    assert dup_res.status_code == 200
    dup_body = dup_res.get_json()
    assert dup_body["verification"]["verified"] is False
    assert "Duplicate" in dup_body["verification"]["rejection_reason"]


def test_leaderboards_impact_quiz_and_rewards(client):
    login = client.post(
        "/api/auth/login",
        json={"email": "maya@ecoquest.edu", "password": "EcoQuest123!"},
    )
    token = login.get_json()["token"]
    headers = {"Authorization": f"Bearer {token}"}

    # Leaderboards & college competition
    stu_lb = client.get("/api/leaderboard/students").get_json()["leaderboard"]
    assert len(stu_lb) >= 7
    assert stu_lb[0]["points"] >= stu_lb[1]["points"]

    col_lb = client.get("/api/leaderboard/colleges").get_json()["colleges"]
    assert len(col_lb) >= 5
    assert col_lb[0]["rank"] == 1

    # Impact dashboard
    impact = client.get("/api/impact/dashboard").get_json()
    assert impact["platform_totals"]["co2_kg"] > 0
    assert len(impact["weekly_trend"]) == 7

    # AI Quiz generation + submission
    quiz_res = client.post(
        "/api/quiz/generate",
        headers=headers,
        json={"topic": "all", "difficulty": "intermediate", "num_questions": 4},
    )
    assert quiz_res.status_code == 200
    quiz = quiz_res.get_json()
    assert len(quiz["questions"]) == 4

    answers = {q["id"]: 0 for q in quiz["questions"]}
    submit_quiz = client.post(
        "/api/quiz/submit",
        headers=headers,
        json={"quiz_id": quiz["quiz_id"], "answers": answers},
    )
    assert submit_quiz.status_code == 200
    assert len(submit_quiz.get_json()["review"]) == 4

    # Reward redemption
    redeem = client.post(
        "/api/rewards/redeem",
        headers=headers,
        json={"reward_id": "canteen_perk"},
    )
    assert redeem.status_code == 200
    assert redeem.get_json()["redemption"]["voucher_code"].startswith("ECO-")


def test_admin_login_and_management(client):
    # Student credentials must be rejected on admin login endpoint
    stu_attempt = client.post(
        "/api/auth/admin/login",
        json={"email": "maya@ecoquest.edu", "password": "EcoQuest123!"},
    )
    assert stu_attempt.status_code == 403

    # Valid admin login
    adm_login = client.post(
        "/api/auth/admin/login",
        json={"email": "admin@ecoquest.edu", "password": "AdminQuest123!"},
    )
    assert adm_login.status_code == 200
    adm_body = adm_login.get_json()
    assert adm_body["user"]["role"] == "admin"
    adm_headers = {"Authorization": f"Bearer {adm_body['token']}"}

    # Admin can view overview, create college, enroll student, and moderate submissions
    overview = client.get("/api/admin/overview", headers=adm_headers)
    assert overview.status_code == 200
    assert overview.get_json()["summary"]["total_students"] >= 7

    new_col = client.post(
        "/api/admin/colleges",
        headers=adm_headers,
        json={"name": "National Green University", "city": "Mumbai", "mascot": "🌴"},
    )
    assert new_col.status_code == 201
    col_id = new_col.get_json()["college"]["id"]

    new_stu = client.post(
        "/api/admin/students",
        headers=adm_headers,
        json={
            "name": "Kabir Joshi",
            "email": "kabir@ngreen.edu",
            "password": "Password123!",
            "college_id": col_id,
            "department": "Climate Policy",
        },
    )
    assert new_stu.status_code == 201
    assert new_stu.get_json()["student"]["college_id"] == col_id

