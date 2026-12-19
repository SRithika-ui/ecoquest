"""EcoQuest AI – Gamified Green Education Platform (Flask Backend)."""

from __future__ import annotations

import os
import uuid
from datetime import datetime, timedelta, timezone
from functools import wraps
from pathlib import Path
from typing import Any

from flask import Flask, g, jsonify, request, send_from_directory
from flask_cors import CORS
from itsdangerous import BadSignature, SignatureExpired, URLSafeTimedSerializer
from werkzeug.security import check_password_hash, generate_password_hash

from config import Config, UPLOAD_DIR
from services.firebase_store import EcoDataStore
from services.gamification import (
    BADGE_CATALOG,
    REWARD_CATALOG,
    build_college_competition,
    build_student_leaderboard,
    compute_level,
    evaluate_badges,
    get_daily_challenges,
)
from services.image_classifier import ACTIVITY_CATEGORIES, EcoImageVerifier
from services.quiz_engine import QUIZ_TOPICS, EcoQuizGenerator
from services.seed_data import seed_initial_data


def create_app(test_config: dict[str, Any] | None = None) -> Flask:
    """Create and configure the EcoQuest AI Flask application."""
    app = Flask(__name__, static_folder="static", static_url_path="/static")
    app.config.from_object(Config)
    if test_config:
        app.config.update(test_config)

    CORS(app)

    store = EcoDataStore(
        db_path=app.config.get("LOCAL_DB_PATH"),
        upload_dir=Path(app.config.get("UPLOAD_DIR", UPLOAD_DIR)),
        credentials_path=app.config.get("FIREBASE_CREDENTIALS_PATH"),
        storage_bucket=app.config.get("FIREBASE_STORAGE_BUCKET"),
    )
    seed_initial_data(store)

    verifier = EcoImageVerifier(model_path=app.config.get("CLASSIFIER_MODEL_PATH"))
    quiz_gen = EcoQuizGenerator(gemini_api_key=app.config.get("GEMINI_API_KEY"))
    serializer = URLSafeTimedSerializer(app.config["SECRET_KEY"], salt="ecoquest-auth")
    active_quizzes: dict[str, dict[str, Any]] = {}

    app.extensions["store"] = store
    app.extensions["verifier"] = verifier
    app.extensions["quiz_gen"] = quiz_gen

    def issue_token(user_id: str) -> str:
        return serializer.dumps({"uid": user_id})

    def get_current_user() -> dict[str, Any] | None:
        auth_header = request.headers.get("Authorization", "")
        if not auth_header.startswith("Bearer "):
            return None
        token = auth_header.split(" ", 1)[1].strip()
        if not token:
            return None
        try:
            payload = serializer.loads(token, max_age=app.config["TOKEN_EXPIRY_SECONDS"])
            return store.get_doc("users", payload["uid"])
        except (BadSignature, SignatureExpired, KeyError):
            return None

    def login_required(fn):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            user = get_current_user()
            if not user:
                return jsonify({"error": "Authentication required. Please log in."}), 401
            g.current_user = user
            return fn(*args, **kwargs)

        return wrapper

    def admin_required(fn):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            user = get_current_user()
            if not user:
                return jsonify({"error": "Authentication required. Please log in."}), 401
            if user.get("role", "student") != "admin":
                return jsonify({"error": "Administrator privileges required."}), 403
            g.current_user = user
            return fn(*args, **kwargs)

        return wrapper

    def serialize_user(user: dict[str, Any]) -> dict[str, Any]:
        colleges_map = {c["id"]: c for c in store.list_docs("colleges")}
        college = colleges_map.get(user.get("college_id", ""), {})
        total_points = int(user.get("points", 0))
        spent_points = int(user.get("spent_points", 0))
        lvl = compute_level(total_points)

        leaderboard = build_student_leaderboard(store.list_docs("users"), colleges_map)
        rank = next((item["rank"] for item in leaderboard if item["id"] == user["id"]), len(leaderboard))

        return {
            "id": user["id"],
            "name": user["name"],
            "email": user["email"],
            "role": user.get("role", "student"),
            "college_id": user.get("college_id"),
            "college_name": college.get("name", "Independent"),
            "college_mascot": college.get("mascot", "🌿"),
            "department": user.get("department", "Sustainability"),
            "points": total_points,
            "spent_points": spent_points,
            "available_points": max(0, total_points - spent_points),
            "level": lvl,
            "rank": rank if user.get("role", "student") != "admin" else 0,
            "streak_days": int(user.get("streak_days", 0)),
            "verified_count": int(user.get("verified_count", 0)),
            "quizzes_completed": int(user.get("quizzes_completed", 0)),
            "best_quiz_pct": int(user.get("best_quiz_pct", 0)),
            "badges": user.get("badges", []),
            "category_counts": user.get("category_counts", {}),
            "impact": user.get("impact", {}),
            "created_at": user.get("created_at"),
        }

    # ------------------------------------------------------------------
    # Frontend & Media Serving
    # ------------------------------------------------------------------

    @app.get("/")
    def index():
        return send_from_directory(app.static_folder, "index.html")

    @app.get("/uploads/<path:filename>")
    def serve_upload(filename: str):
        upload_folder = Path(app.config.get("UPLOAD_DIR", UPLOAD_DIR))
        return send_from_directory(upload_folder, filename)

    # ------------------------------------------------------------------
    # System & Reference Endpoints
    # ------------------------------------------------------------------

    @app.get("/api/system/status")
    def system_status():
        status = store.status()
        student_users = [u for u in store.list_docs("users") if u.get("role", "student") != "admin"]
        status.update(
            {
                "ai_classifier": "Python scikit-learn RandomForest + OpenCV-style HSV/Edge CV",
                "quiz_engine": "Gemini AI" if quiz_gen.gemini_api_key else "EcoQuest Parametric AI Generator",
                "registered_students": len(student_users),
                "participating_colleges": len(store.list_docs("colleges")),
                "verified_activities": len(
                    [s for s in store.list_docs("submissions") if s.get("status") == "verified"]
                ),
            }
        )
        return jsonify(status)

    @app.get("/api/colleges")
    def list_colleges():
        colleges = sorted(store.list_docs("colleges"), key=lambda c: c["name"])
        return jsonify({"colleges": colleges})

    # ------------------------------------------------------------------
    # Student Authentication
    # ------------------------------------------------------------------

    @app.post("/api/auth/register")
    def register():
        data = request.get_json(silent=True) or {}
        name = str(data.get("name", "")).strip()
        email = str(data.get("email", "")).strip().lower()
        password = str(data.get("password", ""))
        college_id = str(data.get("college_id", "")).strip()
        new_college_name = str(data.get("new_college_name", "")).strip()
        department = str(data.get("department", "General Studies")).strip() or "General Studies"

        if len(name) < 2:
            return jsonify({"error": "Please enter your full name (at least 2 characters)."}), 400
        if "@" not in email or "." not in email:
            return jsonify({"error": "Please enter a valid student email address."}), 400
        if len(password) < 6:
            return jsonify({"error": "Password must be at least 6 characters long."}), 400

        if store.find_one("users", lambda u: u.get("email", "").lower() == email):
            return jsonify({"error": "An account with this email already exists."}), 409

        if new_college_name:
            existing_col = store.find_one(
                "colleges", lambda c: c.get("name", "").lower() == new_college_name.lower()
            )
            if existing_col:
                college_id = existing_col["id"]
            else:
                college_id = f"col_{uuid.uuid4().hex[:8]}"
                store.set_doc(
                    "colleges",
                    college_id,
                    {
                        "id": college_id,
                        "name": new_college_name,
                        "city": str(data.get("college_city", "Campus")).strip() or "Campus",
                        "mascot": "🌱",
                    },
                )
        elif not college_id or not store.get_doc("colleges", college_id):
            return jsonify({"error": "Please select a valid college or enter a new one."}), 400

        user_id = f"stu_{uuid.uuid4().hex[:10]}"
        user_doc = {
            "id": user_id,
            "name": name,
            "email": email,
            "role": "student",
            "password_hash": generate_password_hash(password),
            "college_id": college_id,
            "department": department,
            "points": 50,  # Welcome EcoPoints bonus
            "spent_points": 0,
            "streak_days": 1,
            "last_activity_date": "",
            "verified_count": 0,
            "best_quiz_pct": 0,
            "quizzes_completed": 0,
            "badges": [],
            "category_counts": {},
            "impact": {
                "co2_kg": 0.0,
                "waste_kg": 0.0,
                "water_liters": 0.0,
                "trees_planted": 0,
                "commute_km": 0.0,
            },
            "created_at": datetime.now(timezone.utc).isoformat(),
        }
        store.set_doc("users", user_id, user_doc)

        token = issue_token(user_id)
        return jsonify({"token": token, "user": serialize_user(user_doc)}), 201

    @app.post("/api/auth/login")
    def login():
        data = request.get_json(silent=True) or {}
        email = str(data.get("email", "")).strip().lower()
        password = str(data.get("password", ""))

        user = store.find_one("users", lambda u: u.get("email", "").lower() == email)
        if not user or not check_password_hash(user.get("password_hash", ""), password):
            return jsonify({"error": "Invalid email or password."}), 401

        token = issue_token(user["id"])
        return jsonify({"token": token, "user": serialize_user(user)})

    @app.post("/api/auth/admin/login")
    def admin_login():
        data = request.get_json(silent=True) or {}
        email = str(data.get("email", "")).strip().lower()
        password = str(data.get("password", ""))

        user = store.find_one("users", lambda u: u.get("email", "").lower() == email)
        if not user or not check_password_hash(user.get("password_hash", ""), password):
            return jsonify({"error": "Invalid admin email or password."}), 401
        if user.get("role", "student") != "admin":
            return jsonify({"error": "Access denied. This account does not have administrator privileges."}), 403

        token = issue_token(user["id"])
        return jsonify({"token": token, "user": serialize_user(user)})

    @app.get("/api/auth/me")
    @login_required
    def me():
        user = g.current_user
        subs = store.query_docs("submissions", lambda s: s.get("user_id") == user["id"])
        subs_sorted = sorted(subs, key=lambda s: s.get("created_at", ""), reverse=True)[:10]
        return jsonify({"user": serialize_user(user), "recent_submissions": subs_sorted})

    # ------------------------------------------------------------------
    # Daily Challenges & AI Photo Verification
    # ------------------------------------------------------------------

    @app.get("/api/challenges/daily")
    def daily_challenges():
        user = get_current_user()
        today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        challenges = get_daily_challenges(today)

        completed_today: set[str] = set()
        if user:
            user_subs = store.query_docs(
                "submissions",
                lambda s: s.get("user_id") == user["id"]
                and s.get("status") == "verified"
                and str(s.get("created_at", "")).startswith(today),
            )
            completed_today = {s.get("challenge_id", "") for s in user_subs}

        for ch in challenges:
            ch["completed_today"] = ch["id"] in completed_today
            ch["category_label"] = ACTIVITY_CATEGORIES[ch["category"]]["label"]
            ch["tips"] = ACTIVITY_CATEGORIES[ch["category"]]["tips"]

        return jsonify({"date": today, "challenges": challenges})

    @app.post("/api/activities/submit")
    @login_required
    def submit_activity():
        user = g.current_user
        challenge_id = str(request.form.get("challenge_id", "")).strip()
        notes = str(request.form.get("notes", "")).strip()
        photo = request.files.get("photo")

        if not photo or not photo.filename:
            return jsonify({"error": "Please select a photo to upload as proof."}), 400

        ext = photo.filename.rsplit(".", 1)[-1].lower() if "." in photo.filename else ""
        if ext not in app.config["ALLOWED_EXTENSIONS"]:
            return jsonify({"error": "Unsupported image format. Upload PNG, JPG, JPEG, or WEBP."}), 400

        challenges = {c["id"]: c for c in get_daily_challenges()}
        challenge = challenges.get(challenge_id)
        if not challenge:
            return jsonify({"error": "Invalid challenge selected."}), 400

        image_bytes = photo.read()
        if not image_bytes:
            return jsonify({"error": "Uploaded image file is empty."}), 400

        # Duplicate check against this student's previously verified image hashes
        prior_subs = store.query_docs(
            "submissions",
            lambda s: s.get("user_id") == user["id"] and s.get("status") == "verified",
        )
        existing_hashes = {s.get("image_hash", "") for s in prior_subs if s.get("image_hash")}

        ai_result = verifier.verify_submission(
            image_bytes=image_bytes,
            expected_category=challenge["category"],
            existing_hashes=existing_hashes,
        )

        # Save proof image to Firebase Storage or local disk
        upload_info = store.upload_image(image_bytes, ext, folder=f"submissions/{user['id']}")

        now = datetime.now(timezone.utc)
        today_str = now.strftime("%Y-%m-%d")
        sub_id = f"sub_{uuid.uuid4().hex[:12]}"

        points_awarded = 0
        new_badges: list[dict[str, Any]] = []
        bonus_points_from_badges = 0

        if ai_result["verified"]:
            points_awarded = int(challenge["effective_points"])

            # Streak calculation
            last_date = user.get("last_activity_date", "")
            yesterday_str = (now - timedelta(days=1)).strftime("%Y-%m-%d")
            streak = int(user.get("streak_days", 0))
            if last_date == today_str:
                pass
            elif last_date == yesterday_str:
                streak += 1
            else:
                streak = 1

            cat_counts = dict(user.get("category_counts", {}))
            cat = challenge["category"]
            cat_counts[cat] = int(cat_counts.get(cat, 0)) + 1

            impact = dict(user.get("impact", {}))
            ch_imp = challenge["impact"]
            impact["co2_kg"] = round(float(impact.get("co2_kg", 0.0)) + ch_imp["co2_kg"], 2)
            impact["waste_kg"] = round(float(impact.get("waste_kg", 0.0)) + ch_imp["waste_kg"], 2)
            impact["water_liters"] = round(float(impact.get("water_liters", 0.0)) + ch_imp["water_liters"], 2)
            impact["trees_planted"] = int(impact.get("trees_planted", 0)) + int(ch_imp["trees_planted"])
            impact["commute_km"] = round(float(impact.get("commute_km", 0.0)) + ch_imp["commute_km"], 2)

            updated_user = {
                **user,
                "points": int(user.get("points", 0)) + points_awarded,
                "streak_days": streak,
                "last_activity_date": today_str,
                "verified_count": int(user.get("verified_count", 0)) + 1,
                "category_counts": cat_counts,
                "impact": impact,
            }

            new_badges = evaluate_badges(updated_user)
            if new_badges:
                bonus_points_from_badges = sum(b["points_bonus"] for b in new_badges)
                updated_user["points"] += bonus_points_from_badges
                updated_user["badges"] = list(updated_user.get("badges", [])) + [b["id"] for b in new_badges]

            store.update_doc(
                "users",
                user["id"],
                {
                    "points": updated_user["points"],
                    "streak_days": updated_user["streak_days"],
                    "last_activity_date": updated_user["last_activity_date"],
                    "verified_count": updated_user["verified_count"],
                    "category_counts": updated_user["category_counts"],
                    "impact": updated_user["impact"],
                    "badges": updated_user["badges"],
                },
            )
            fresh_user = store.get_doc("users", user["id"])
        else:
            fresh_user = user

        submission_doc = {
            "id": sub_id,
            "user_id": user["id"],
            "user_name": user["name"],
            "college_id": user.get("college_id"),
            "challenge_id": challenge["id"],
            "challenge_title": challenge["title"],
            "category": challenge["category"],
            "status": ai_result["status"],
            "points_awarded": points_awarded,
            "badge_bonus_points": bonus_points_from_badges,
            "confidence": ai_result["target_confidence"],
            "predicted_category": ai_result["predicted_category"],
            "predicted_label": ai_result["predicted_label"],
            "top_predictions": ai_result["top_predictions"],
            "visual_signals": ai_result["visual_signals"],
            "rejection_reason": ai_result["rejection_reason"],
            "notes": notes,
            "image_url": upload_info["url"],
            "storage_backend": upload_info["storage_backend"],
            "image_hash": ai_result["image_hash"],
            "impact": challenge["impact"] if ai_result["verified"] else {},
            "created_at": now.isoformat(),
        }
        store.set_doc("submissions", sub_id, submission_doc)

        status_code = 200 if ai_result["verified"] else 200
        return (
            jsonify(
                {
                    "verification": ai_result,
                    "submission": submission_doc,
                    "points_awarded": points_awarded,
                    "badge_bonus_points": bonus_points_from_badges,
                    "new_badges": new_badges,
                    "user": serialize_user(fresh_user),
                }
            ),
            status_code,
        )

    @app.get("/api/submissions/mine")
    @login_required
    def my_submissions():
        subs = store.query_docs("submissions", lambda s: s.get("user_id") == g.current_user["id"])
        subs_sorted = sorted(subs, key=lambda s: s.get("created_at", ""), reverse=True)
        return jsonify({"submissions": subs_sorted})

    # ------------------------------------------------------------------
    # Leaderboards & College-vs-College Competition
    # ------------------------------------------------------------------

    @app.get("/api/leaderboard/students")
    def student_leaderboard():
        college_id = request.args.get("college_id", "").strip() or None
        search = request.args.get("search", "").strip().lower()
        users = store.list_docs("users")
        colleges_map = {c["id"]: c for c in store.list_docs("colleges")}
        board = build_student_leaderboard(users, colleges_map, college_id=college_id)
        if search:
            board = [
                row
                for row in board
                if search in row["name"].lower() or search in row["college_name"].lower()
            ]
        return jsonify({"leaderboard": board})

    @app.get("/api/leaderboard/colleges")
    def college_leaderboard():
        users = store.list_docs("users")
        colleges = store.list_docs("colleges")
        submissions = store.list_docs("submissions")
        standings = build_college_competition(users, colleges, submissions)
        return jsonify({"colleges": standings})

    # ------------------------------------------------------------------
    # Environmental Impact Dashboard
    # ------------------------------------------------------------------

    @app.get("/api/impact/dashboard")
    def impact_dashboard():
        users = [u for u in store.list_docs("users") if u.get("role", "student") != "admin"]
        submissions = [s for s in store.list_docs("submissions") if s.get("status") == "verified"]
        current = get_current_user()

        totals = {
            "co2_kg": 0.0,
            "waste_kg": 0.0,
            "water_liters": 0.0,
            "trees_planted": 0,
            "commute_km": 0.0,
            "verified_actions": len(submissions),
            "active_students": len(users),
        }
        category_counts: dict[str, int] = {cat: 0 for cat in ACTIVITY_CATEGORIES}

        for u in users:
            imp = u.get("impact", {})
            totals["co2_kg"] += float(imp.get("co2_kg", 0.0))
            totals["waste_kg"] += float(imp.get("waste_kg", 0.0))
            totals["water_liters"] += float(imp.get("water_liters", 0.0))
            totals["trees_planted"] += int(imp.get("trees_planted", 0))
            totals["commute_km"] += float(imp.get("commute_km", 0.0))
            for cat, cnt in u.get("category_counts", {}).items():
                if cat in category_counts:
                    category_counts[cat] += int(cnt)

        totals["co2_kg"] = round(totals["co2_kg"], 1)
        totals["waste_kg"] = round(totals["waste_kg"], 1)
        totals["water_liters"] = round(totals["water_liters"], 1)
        totals["commute_km"] = round(totals["commute_km"], 1)

        # Build 7-day activity & CO2 trend from submission timestamps
        today = datetime.now(timezone.utc).date()
        trend = []
        for offset in range(6, -1, -1):
            day = today - timedelta(days=offset)
            day_iso = day.strftime("%Y-%m-%d")
            day_subs = [s for s in submissions if str(s.get("created_at", "")).startswith(day_iso)]
            day_co2 = round(sum(float(s.get("impact", {}).get("co2_kg", 0.0)) for s in day_subs), 1)
            trend.append(
                {
                    "date": day.strftime("%b %d"),
                    "iso_date": day_iso,
                    "actions": len(day_subs),
                    "co2_kg": day_co2,
                }
            )

        category_breakdown = [
            {
                "category": cat,
                "label": ACTIVITY_CATEGORIES[cat]["label"],
                "count": count,
            }
            for cat, count in category_counts.items()
        ]

        personal_impact = current.get("impact", {}) if current else None

        return jsonify(
            {
                "platform_totals": totals,
                "personal_impact": personal_impact,
                "category_breakdown": category_breakdown,
                "weekly_trend": trend,
                "recent_feed": sorted(submissions, key=lambda s: s.get("created_at", ""), reverse=True)[:6],
            }
        )

    # ------------------------------------------------------------------
    # Badges & Rewards
    # ------------------------------------------------------------------

    @app.get("/api/badges")
    @login_required
    def badges():
        user = g.current_user
        unlocked = set(user.get("badges", []))
        items = [{**b, "unlocked": b["id"] in unlocked} for b in BADGE_CATALOG]
        return jsonify({"badges": items, "unlocked_count": len(unlocked), "total_count": len(BADGE_CATALOG)})

    @app.get("/api/rewards")
    @login_required
    def rewards():
        user = g.current_user
        available = max(0, int(user.get("points", 0)) - int(user.get("spent_points", 0)))
        redemptions = store.query_docs("reward_redemptions", lambda r: r.get("user_id") == user["id"])
        redemptions_sorted = sorted(redemptions, key=lambda r: r.get("created_at", ""), reverse=True)
        return jsonify(
            {
                "available_points": available,
                "rewards": REWARD_CATALOG,
                "redemptions": redemptions_sorted,
            }
        )

    @app.post("/api/rewards/redeem")
    @login_required
    def redeem_reward():
        user = g.current_user
        data = request.get_json(silent=True) or {}
        reward_id = str(data.get("reward_id", "")).strip()
        reward = next((r for r in REWARD_CATALOG if r["id"] == reward_id), None)
        if not reward:
            return jsonify({"error": "Invalid reward selected."}), 404

        available = max(0, int(user.get("points", 0)) - int(user.get("spent_points", 0)))
        if available < reward["cost"]:
            return jsonify({"error": f"Need {reward['cost']} available EcoPoints (you have {available})."}), 400

        new_spent = int(user.get("spent_points", 0)) + reward["cost"]
        store.update_doc("users", user["id"], {"spent_points": new_spent})

        redemption_id = f"red_{uuid.uuid4().hex[:10]}"
        voucher_code = f"ECO-{uuid.uuid4().hex[:6].upper()}"
        redemption_doc = {
            "id": redemption_id,
            "user_id": user["id"],
            "user_name": user["name"],
            "reward_id": reward["id"],
            "reward_title": reward["title"],
            "cost": reward["cost"],
            "voucher_code": voucher_code,
            "created_at": datetime.now(timezone.utc).isoformat(),
        }
        store.set_doc("reward_redemptions", redemption_id, redemption_doc)
        fresh_user = store.get_doc("users", user["id"])
        return jsonify({"redemption": redemption_doc, "user": serialize_user(fresh_user)})

    # ------------------------------------------------------------------
    # AI-Generated Environmental Quizzes
    # ------------------------------------------------------------------

    @app.get("/api/quiz/topics")
    def quiz_topics():
        return jsonify({"topics": [{"id": k, "label": v} for k, v in QUIZ_TOPICS.items()]})

    @app.post("/api/quiz/generate")
    @login_required
    def generate_quiz():
        data = request.get_json(silent=True) or {}
        topic = str(data.get("topic", "all")).strip()
        difficulty = str(data.get("difficulty", "intermediate")).strip()
        num_questions = int(data.get("num_questions", 5))

        quiz = quiz_gen.generate_quiz(topic=topic, difficulty=difficulty, num_questions=num_questions)
        active_quizzes[quiz["quiz_id"]] = quiz
        if len(active_quizzes) > 500:
            oldest_key = next(iter(active_quizzes))
            active_quizzes.pop(oldest_key, None)

        public_questions = [
            {
                "id": q["id"],
                "topic": q["topic"],
                "question": q["question"],
                "options": q["options"],
            }
            for q in quiz["questions"]
        ]
        return jsonify(
            {
                "quiz_id": quiz["quiz_id"],
                "topic": quiz["topic"],
                "topic_label": quiz["topic_label"],
                "difficulty": quiz["difficulty"],
                "source_engine": quiz["source_engine"],
                "points_per_correct": quiz["points_per_correct"],
                "questions": public_questions,
            }
        )

    @app.post("/api/quiz/submit")
    @login_required
    def submit_quiz():
        user = g.current_user
        data = request.get_json(silent=True) or {}
        quiz_id = str(data.get("quiz_id", "")).strip()
        answers = data.get("answers", {})

        quiz = active_quizzes.pop(quiz_id, None)
        if not quiz:
            return jsonify({"error": "Quiz session expired or not found. Generate a new quiz."}), 404

        questions = quiz["questions"]
        correct_count = 0
        review = []
        for q in questions:
            selected_idx = answers.get(q["id"])
            is_correct = isinstance(selected_idx, int) and selected_idx == q["correct_index"]
            if is_correct:
                correct_count += 1
            review.append(
                {
                    "id": q["id"],
                    "question": q["question"],
                    "options": q["options"],
                    "selected_index": selected_idx,
                    "correct_index": q["correct_index"],
                    "is_correct": is_correct,
                    "explanation": q["explanation"],
                }
            )

        total = len(questions)
        score_pct = round((correct_count / max(1, total)) * 100)
        points_earned = correct_count * int(quiz["points_per_correct"])
        if score_pct == 100:
            points_earned += 25  # Perfect score bonus

        updated_user = {
            **user,
            "points": int(user.get("points", 0)) + points_earned,
            "quizzes_completed": int(user.get("quizzes_completed", 0)) + 1,
            "best_quiz_pct": max(int(user.get("best_quiz_pct", 0)), score_pct),
        }

        new_badges = evaluate_badges(updated_user)
        badge_bonus = sum(b["points_bonus"] for b in new_badges)
        if new_badges:
            updated_user["points"] += badge_bonus
            updated_user["badges"] = list(updated_user.get("badges", [])) + [b["id"] for b in new_badges]

        store.update_doc(
            "users",
            user["id"],
            {
                "points": updated_user["points"],
                "quizzes_completed": updated_user["quizzes_completed"],
                "best_quiz_pct": updated_user["best_quiz_pct"],
                "badges": updated_user["badges"],
            },
        )

        attempt_id = f"qatt_{uuid.uuid4().hex[:10]}"
        store.set_doc(
            "quiz_attempts",
            attempt_id,
            {
                "id": attempt_id,
                "user_id": user["id"],
                "quiz_id": quiz_id,
                "topic": quiz["topic"],
                "difficulty": quiz["difficulty"],
                "correct_count": correct_count,
                "total": total,
                "score_pct": score_pct,
                "points_earned": points_earned + badge_bonus,
                "created_at": datetime.now(timezone.utc).isoformat(),
            },
        )

        fresh_user = store.get_doc("users", user["id"])
        return jsonify(
            {
                "correct_count": correct_count,
                "total": total,
                "score_pct": score_pct,
                "points_earned": points_earned,
                "badge_bonus_points": badge_bonus,
                "new_badges": new_badges,
                "review": review,
                "user": serialize_user(fresh_user),
            }
        )

    # ------------------------------------------------------------------
    # Admin Control Panel Endpoints
    # ------------------------------------------------------------------

    @app.get("/api/admin/overview")
    @admin_required
    def admin_overview():
        colleges = sorted(store.list_docs("colleges"), key=lambda c: c["name"])
        colleges_map = {c["id"]: c for c in colleges}
        students = [
            serialize_user(u)
            for u in store.list_docs("users")
            if u.get("role", "student") != "admin"
        ]
        students.sort(key=lambda u: u["points"], reverse=True)
        submissions = sorted(
            store.list_docs("submissions"),
            key=lambda s: s.get("created_at", ""),
            reverse=True,
        )
        return jsonify(
            {
                "students": students,
                "colleges": colleges,
                "submissions": submissions,
                "summary": {
                    "total_students": len(students),
                    "total_colleges": len(colleges_map),
                    "total_submissions": len(submissions),
                    "verified_submissions": len([s for s in submissions if s.get("status") == "verified"]),
                    "rejected_submissions": len([s for s in submissions if s.get("status") == "rejected"]),
                },
            }
        )

    @app.post("/api/admin/students")
    @admin_required
    def admin_create_student():
        data = request.get_json(silent=True) or {}
        name = str(data.get("name", "")).strip()
        email = str(data.get("email", "")).strip().lower()
        password = str(data.get("password", ""))
        college_id = str(data.get("college_id", "")).strip()
        department = str(data.get("department", "General Studies")).strip() or "General Studies"

        if len(name) < 2:
            return jsonify({"error": "Student name must be at least 2 characters."}), 400
        if "@" not in email or "." not in email:
            return jsonify({"error": "Please enter a valid student email."}), 400
        if len(password) < 6:
            return jsonify({"error": "Temporary password must be at least 6 characters."}), 400
        if not college_id or not store.get_doc("colleges", college_id):
            return jsonify({"error": "Please select a valid college."}), 400
        if store.find_one("users", lambda u: u.get("email", "").lower() == email):
            return jsonify({"error": "A user with this email already exists."}), 409

        user_id = f"stu_{uuid.uuid4().hex[:10]}"
        user_doc = {
            "id": user_id,
            "name": name,
            "email": email,
            "role": "student",
            "password_hash": generate_password_hash(password),
            "college_id": college_id,
            "department": department,
            "points": 50,
            "spent_points": 0,
            "streak_days": 1,
            "last_activity_date": "",
            "verified_count": 0,
            "best_quiz_pct": 0,
            "quizzes_completed": 0,
            "badges": [],
            "category_counts": {},
            "impact": {
                "co2_kg": 0.0,
                "waste_kg": 0.0,
                "water_liters": 0.0,
                "trees_planted": 0,
                "commute_km": 0.0,
            },
            "created_at": datetime.now(timezone.utc).isoformat(),
        }
        store.set_doc("users", user_id, user_doc)
        return jsonify({"student": serialize_user(user_doc)}), 201

    @app.post("/api/admin/colleges")
    @admin_required
    def admin_create_college():
        data = request.get_json(silent=True) or {}
        name = str(data.get("name", "")).strip()
        city = str(data.get("city", "Campus")).strip() or "Campus"
        mascot = str(data.get("mascot", "🌿")).strip() or "🌿"
        if len(name) < 3:
            return jsonify({"error": "College name must be at least 3 characters."}), 400
        if store.find_one("colleges", lambda c: c.get("name", "").lower() == name.lower()):
            return jsonify({"error": "College already exists."}), 409

        col_id = f"col_{uuid.uuid4().hex[:8]}"
        col_doc = {"id": col_id, "name": name, "city": city, "mascot": mascot}
        store.set_doc("colleges", col_id, col_doc)
        return jsonify({"college": col_doc}), 201

    @app.post("/api/admin/submissions/<sub_id>/review")
    @admin_required
    def admin_review_submission(sub_id: str):
        data = request.get_json(silent=True) or {}
        decision = str(data.get("decision", "")).strip().lower()
        if decision not in {"verified", "rejected"}:
            return jsonify({"error": "Decision must be 'verified' or 'rejected'."}), 400

        sub = store.get_doc("submissions", sub_id)
        if not sub:
            return jsonify({"error": "Submission not found."}), 404

        if sub.get("status") == decision:
            return jsonify({"submission": sub, "message": f"Submission already {decision}."})

        target_user = store.get_doc("users", sub.get("user_id", ""))
        challenges = {c["id"]: c for c in get_daily_challenges()}
        challenge = challenges.get(sub.get("challenge_id", ""))
        pts_delta = int(challenge["effective_points"]) if challenge else 100
        ch_imp = challenge["impact"] if challenge else {"co2_kg": 2.0, "trees_planted": 0, "waste_kg": 0.0, "water_liters": 0.0, "commute_km": 0.0}

        if decision == "verified" and target_user:
            cat = sub.get("category", "tree_planting")
            cat_counts = dict(target_user.get("category_counts", {}))
            cat_counts[cat] = int(cat_counts.get(cat, 0)) + 1
            impact = dict(target_user.get("impact", {}))
            impact["co2_kg"] = round(float(impact.get("co2_kg", 0.0)) + ch_imp["co2_kg"], 2)
            impact["waste_kg"] = round(float(impact.get("waste_kg", 0.0)) + ch_imp["waste_kg"], 2)
            impact["water_liters"] = round(float(impact.get("water_liters", 0.0)) + ch_imp["water_liters"], 2)
            impact["trees_planted"] = int(impact.get("trees_planted", 0)) + int(ch_imp["trees_planted"])
            impact["commute_km"] = round(float(impact.get("commute_km", 0.0)) + ch_imp["commute_km"], 2)

            updated_user = {
                **target_user,
                "points": int(target_user.get("points", 0)) + pts_delta,
                "verified_count": int(target_user.get("verified_count", 0)) + 1,
                "category_counts": cat_counts,
                "impact": impact,
            }
            new_badges = evaluate_badges(updated_user)
            if new_badges:
                updated_user["points"] += sum(b["points_bonus"] for b in new_badges)
                updated_user["badges"] = list(updated_user.get("badges", [])) + [b["id"] for b in new_badges]

            store.update_doc(
                "users",
                target_user["id"],
                {
                    "points": updated_user["points"],
                    "verified_count": updated_user["verified_count"],
                    "category_counts": updated_user["category_counts"],
                    "impact": updated_user["impact"],
                    "badges": updated_user["badges"],
                },
            )
            sub_updates = {
                "status": "verified",
                "points_awarded": pts_delta,
                "impact": ch_imp,
                "rejection_reason": None,
                "reviewed_by_admin": g.current_user["email"],
            }
        else:
            prev_pts = int(sub.get("points_awarded", 0))
            if target_user and sub.get("status") == "verified" and prev_pts > 0:
                store.update_doc(
                    "users",
                    target_user["id"],
                    {
                        "points": max(0, int(target_user.get("points", 0)) - prev_pts),
                        "verified_count": max(0, int(target_user.get("verified_count", 0)) - 1),
                    },
                )
            sub_updates = {
                "status": "rejected",
                "points_awarded": 0,
                "rejection_reason": str(data.get("reason", "Rejected by administrator review.")).strip(),
                "reviewed_by_admin": g.current_user["email"],
            }

        updated_sub = store.update_doc("submissions", sub_id, sub_updates)
        return jsonify({"submission": updated_sub})

    return app


app = create_app()

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port, debug=False)
