# EcoQuest AI – Gamified Green Education Platform

EcoQuest AI is a full-stack web application that motivates college students to participate in real-world sustainability activities using Python computer-vision photo verification, gamification, college-vs-college competition, environmental impact analytics, and AI-generated quizzes.

## Implemented Features
1. **Student Registration & Login** — Secure password hashing (`werkzeug`), signed token authentication (`itsdangerous`), college selection or custom college creation, plus 1-click demo login (`maya@ecoquest.edu` / `EcoQuest123!`).
2. **Student Dashboard** — Level & XP progress bar, green streak counter, personal CO₂ saved, global rank, featured challenges, recent submissions, and unlocked badges.
3. **Daily Environmental Challenges** — Rotated daily challenge set with 1.25× daily featured bonus multipliers across 6 sustainability categories.
4. **Photo Proof Upload** — Drag-and-drop image upload persisted to Firebase Storage (or local `uploads/` storage).
5. **Python AI Image Verification** — `Pillow` + `NumPy` + `scikit-learn` (`RandomForestClassifier`) extracts 24 HSV/spatial/edge/texture features, verifies whether the photo matches the selected activity, rejects blank/unrelated photos, and detects duplicate submissions via 64-bit `dHash`.
6. **Automatic Points & Streaks** — Verified submissions award EcoPoints, daily bonus multipliers, and update multi-day streaks.
7. **Achievement Badges & Rewards** — 10 unlockable badges plus an Eco Rewards marketplace where points redeem into voucher codes.
8. **Live Student Leaderboard** — Real-time searchable and college-filterable student rankings.
9. **College-vs-College Competition** — Aggregated campus standings, total & average points per student, and CO₂ offset per college.
10. **Environmental Impact Dashboard** — Platform and personal totals (CO₂, waste diverted, water conserved, trees planted, clean commute km) with SVG trend and category breakdown charts.
11. **AI-Generated Environmental Quizzes** — Parametric sustainability scenario synthesizer (plus optional Gemini API integration) with instant grading and scientific explanations.

## Quick Start

```powershell
.\.venv\Scripts\python.exe app.py
```

Open `http://127.0.0.1:5000` in your browser.

## Connecting Live Firebase Firestore & Storage
By default, EcoQuest AI runs with a Firestore-compatible local persistent store (`data/ecoquest_db.json` and `uploads/`) so it works immediately with zero external setup. To switch to live Firebase:
1. Download your Firebase Service Account JSON key from **Firebase Console → Project Settings → Service Accounts** and save it as `firebase_credentials.json` in this directory (or set `FIREBASE_CREDENTIALS_PATH`).
2. Set `FIREBASE_STORAGE_BUCKET=your-project-id.appspot.com`.
3. Restart `app.py` — the top-bar status pill will automatically display **Firebase Live**.
