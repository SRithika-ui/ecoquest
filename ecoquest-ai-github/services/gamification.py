"""Gamification, Badges, Rewards, Leaderboards & Environmental Impact Engine."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

LEVEL_THRESHOLDS = [
    (0, "Seedling", 1),
    (150, "Sprout", 2),
    (400, "Sapling", 3),
    (800, "Forest Guardian", 4),
    (1400, "Eco Champion", 5),
    (2200, "Planetary Steward", 6),
]

BADGE_CATALOG: list[dict[str, Any]] = [
    {
        "id": "first_sprout",
        "name": "First Sprout",
        "icon": "🌱",
        "category": "Milestone",
        "description": "Complete your first AI-verified environmental activity.",
        "points_bonus": 25,
    },
    {
        "id": "tree_hugger",
        "name": "Canopy Builder",
        "icon": "🌳",
        "category": "Biodiversity",
        "description": "Complete 2 verified Tree Planting & Gardening quests.",
        "points_bonus": 50,
    },
    {
        "id": "recycling_hero",
        "name": "Zero-Waste Hero",
        "icon": "♻️",
        "category": "Circular Economy",
        "description": "Complete 2 verified Recycling or Composting quests.",
        "points_bonus": 50,
    },
    {
        "id": "clean_commuter",
        "name": "Clean Commuter",
        "icon": "🚲",
        "category": "Mobility",
        "description": "Log 2 verified Green Commute & Cycling activities.",
        "points_bonus": 45,
    },
    {
        "id": "aqua_guardian",
        "name": "Water & Energy Saver",
        "icon": "💧",
        "category": "Conservation",
        "description": "Verify 2 Water or Energy Conservation activities.",
        "points_bonus": 45,
    },
    {
        "id": "quiz_whiz",
        "name": "Eco Scholar",
        "icon": "🧠",
        "category": "Knowledge",
        "description": "Score 80% or higher on an AI-generated Environmental Quiz.",
        "points_bonus": 40,
    },
    {
        "id": "streak_3",
        "name": "3-Day Green Streak",
        "icon": "🔥",
        "category": "Consistency",
        "description": "Maintain a 3-day environmental action streak.",
        "points_bonus": 60,
    },
    {
        "id": "impact_pioneer",
        "name": "Carbon Cutter",
        "icon": "🌍",
        "category": "Impact",
        "description": "Offset at least 15 kg of CO2 across verified activities.",
        "points_bonus": 75,
    },
    {
        "id": "campus_captain",
        "name": "Campus Captain",
        "icon": "🏆",
        "category": "Leadership",
        "description": "Reach 500 EcoPoints to lead your college squad.",
        "points_bonus": 80,
    },
    {
        "id": "eco_legend",
        "name": "Planetary Legend",
        "icon": "✨",
        "category": "Mastery",
        "description": "Reach 1,500 EcoPoints and inspire campus-wide change.",
        "points_bonus": 150,
    },
]

REWARD_CATALOG: list[dict[str, Any]] = [
    {
        "id": "real_sapling",
        "title": "Sponsor a Real Campus Sapling",
        "cost": 200,
        "icon": "🌲",
        "partner": "EcoQuest Green Fund",
        "description": "Plants 1 native sapling on a partner college campus with your name tag.",
    },
    {
        "id": "reusable_kit",
        "title": "Stainless Bottle & Tote Voucher",
        "cost": 350,
        "icon": "🎒",
        "partner": "Campus Sustainability Store",
        "description": "Redeemable voucher for an eco-friendly zero-waste starter kit.",
    },
    {
        "id": "canteen_perk",
        "title": "Green Canteen 20% Cup Discount",
        "cost": 120,
        "icon": "☕",
        "partner": "Student Union Cafe",
        "description": "5-use discount pass when bringing your own reusable mug or bowl.",
    },
    {
        "id": "eco_certificate",
        "title": "Verified Sustainability Certificate",
        "cost": 150,
        "icon": "📜",
        "partner": "EcoQuest Academic Board",
        "description": "Unlock an official digital Sustainability Impact Certificate for your portfolio.",
    },
]

DAILY_CHALLENGE_POOL: list[dict[str, Any]] = [
    {
        "id": "chal_tree_sapling",
        "title": "Plant or Nurture a Sapling",
        "category": "tree_planting",
        "difficulty": "Medium",
        "points": 120,
        "description": "Plant a sapling, pot a native herb, or water & care for a campus tree.",
        "photo_prompt": "Snap a clear photo of the green plant, leaves, and soil bed.",
        "impact": {"co2_kg": 4.5, "trees_planted": 1, "waste_kg": 0.0, "water_liters": 0.0, "commute_km": 0.0},
        "sdg": "SDG 15: Life on Land",
    },
    {
        "id": "chal_plastic_sort",
        "title": "Zero-Waste Segregation Sprint",
        "category": "recycling_waste",
        "difficulty": "Easy",
        "points": 85,
        "description": "Collect and sort plastic bottles, paper, or cans into dedicated recycling bins.",
        "photo_prompt": "Upload a photo showing sorted recyclables or color-coded bins.",
        "impact": {"co2_kg": 2.4, "trees_planted": 0, "waste_kg": 1.8, "water_liters": 0.0, "commute_km": 0.0},
        "sdg": "SDG 12: Responsible Consumption",
    },
    {
        "id": "chal_campus_cleanup",
        "title": "15-Minute Campus & Park Cleanup",
        "category": "campus_cleanup",
        "difficulty": "Medium",
        "points": 110,
        "description": "Pick up litter along a campus walkway, courtyard, or neighborhood park.",
        "photo_prompt": "Capture the outdoor cleanup area with collected waste bag.",
        "impact": {"co2_kg": 2.0, "trees_planted": 0, "waste_kg": 2.5, "water_liters": 0.0, "commute_km": 0.0},
        "sdg": "SDG 11: Sustainable Cities",
    },
    {
        "id": "chal_green_commute",
        "title": "Bike, Walk, or Transit to Campus",
        "category": "sustainable_transport",
        "difficulty": "Easy",
        "points": 95,
        "description": "Replace a solo car/motorbike trip with cycling, walking, or public transit.",
        "photo_prompt": "Photo of your bicycle, campus bike rack, walking path, or transit pass.",
        "impact": {"co2_kg": 3.2, "trees_planted": 0, "waste_kg": 0.0, "water_liters": 0.0, "commute_km": 6.0},
        "sdg": "SDG 13: Climate Action",
    },
    {
        "id": "chal_water_energy",
        "title": "Refill & Energy Conservation Check",
        "category": "water_energy_saving",
        "difficulty": "Easy",
        "points": 80,
        "description": "Use a refillable water bottle all day or audit solar/daylight energy use in your room.",
        "photo_prompt": "Capture your reusable bottle at a water station, solar panel, or daylight-lit study spot.",
        "impact": {"co2_kg": 1.6, "trees_planted": 0, "waste_kg": 0.3, "water_liters": 18.0, "commute_km": 0.0},
        "sdg": "SDG 6 & 7: Clean Water & Energy",
    },
    {
        "id": "chal_compost_bin",
        "title": "Organic Food Scrap Composting",
        "category": "composting_organic",
        "difficulty": "Hard",
        "points": 130,
        "description": "Separate fruit/vegetable scraps or dry leaves into an active compost pit or garden mulch.",
        "photo_prompt": "Photo of your organic scraps, compost bin, or mulched garden soil.",
        "impact": {"co2_kg": 3.6, "trees_planted": 0, "waste_kg": 2.2, "water_liters": 0.0, "commute_km": 0.0},
        "sdg": "SDG 12: Circular Organics",
    },
]


def get_daily_challenges(reference_date: str | None = None) -> list[dict[str, Any]]:
    """Return today's active environmental challenges with daily bonus multiplier tag."""
    today_str = reference_date or datetime.now(timezone.utc).strftime("%Y-%m-%d")
    day_seed = sum(ord(ch) for ch in today_str)
    featured_idx = day_seed % len(DAILY_CHALLENGE_POOL)

    challenges = []
    for idx, ch in enumerate(DAILY_CHALLENGE_POOL):
        item = dict(ch)
        is_featured = idx == featured_idx or idx == (featured_idx + 2) % len(DAILY_CHALLENGE_POOL)
        item["is_featured_daily"] = is_featured
        item["bonus_multiplier"] = 1.25 if is_featured else 1.0
        item["effective_points"] = int(round(item["points"] * item["bonus_multiplier"]))
        item["date"] = today_str
        challenges.append(item)
    return challenges


def compute_level(points: int) -> dict[str, Any]:
    """Compute student level, title, and XP progress toward next level."""
    current = LEVEL_THRESHOLDS[0]
    next_level = None
    for idx, entry in enumerate(LEVEL_THRESHOLDS):
        if points >= entry[0]:
            current = entry
            next_level = LEVEL_THRESHOLDS[idx + 1] if idx + 1 < len(LEVEL_THRESHOLDS) else None

    min_pts, title, level_num = current
    if next_level:
        span = max(1, next_level[0] - min_pts)
        progress_pct = min(100, round(((points - min_pts) / span) * 100))
        pts_to_next = max(0, next_level[0] - points)
        next_title = next_level[1]
    else:
        progress_pct = 100
        pts_to_next = 0
        next_title = "Max Level Reached"

    return {
        "level": level_num,
        "title": title,
        "points": points,
        "progress_pct": progress_pct,
        "pts_to_next": pts_to_next,
        "next_title": next_title,
    }


def evaluate_badges(user: dict[str, Any]) -> list[dict[str, Any]]:
    """Evaluate newly earned badges for a user based on their cumulative stats."""
    unlocked = set(user.get("badges", []))
    cat_counts = user.get("category_counts", {})
    impact = user.get("impact", {})

    conditions = {
        "first_sprout": user.get("verified_count", 0) >= 1,
        "tree_hugger": cat_counts.get("tree_planting", 0) >= 2,
        "recycling_hero": (cat_counts.get("recycling_waste", 0) + cat_counts.get("composting_organic", 0)) >= 2,
        "clean_commuter": cat_counts.get("sustainable_transport", 0) >= 2,
        "aqua_guardian": cat_counts.get("water_energy_saving", 0) >= 2,
        "quiz_whiz": user.get("best_quiz_pct", 0) >= 80,
        "streak_3": user.get("streak_days", 0) >= 3,
        "impact_pioneer": impact.get("co2_kg", 0.0) >= 15.0,
        "campus_captain": user.get("points", 0) >= 500,
        "eco_legend": user.get("points", 0) >= 1500,
    }

    newly_unlocked = []
    for badge in BADGE_CATALOG:
        bid = badge["id"]
        if bid not in unlocked and conditions.get(bid, False):
            newly_unlocked.append(badge)
    return newly_unlocked


def build_student_leaderboard(users: list[dict[str, Any]], colleges_map: dict[str, dict[str, Any]], college_id: str | None = None) -> list[dict[str, Any]]:
    """Return sorted live student leaderboard."""
    filtered = [
        u for u in users
        if u.get("role", "student") != "admin" and (not college_id or u.get("college_id") == college_id)
    ]
    ranked = sorted(
        filtered,
        key=lambda u: (u.get("points", 0), u.get("verified_count", 0), u.get("impact", {}).get("co2_kg", 0.0)),
        reverse=True,
    )
    results = []
    for idx, user in enumerate(ranked, start=1):
        lvl = compute_level(int(user.get("points", 0)))
        col = colleges_map.get(user.get("college_id", ""), {})
        results.append(
            {
                "rank": idx,
                "id": user["id"],
                "name": user["name"],
                "college_id": user.get("college_id"),
                "college_name": col.get("name", "Independent"),
                "department": user.get("department", "Sustainability"),
                "points": int(user.get("points", 0)),
                "level": lvl["level"],
                "level_title": lvl["title"],
                "streak_days": int(user.get("streak_days", 0)),
                "verified_count": int(user.get("verified_count", 0)),
                "badges_count": len(user.get("badges", [])),
                "co2_kg": round(float(user.get("impact", {}).get("co2_kg", 0.0)), 1),
            }
        )
    return results


def build_college_competition(users: list[dict[str, Any]], colleges: list[dict[str, Any]], submissions: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Aggregate live college-versus-college competition standings."""
    college_stats: dict[str, dict[str, Any]] = {}
    for col in colleges:
        college_stats[col["id"]] = {
            "id": col["id"],
            "name": col["name"],
            "city": col.get("city", "Campus"),
            "mascot": col.get("mascot", "🌿"),
            "total_points": 0,
            "student_count": 0,
            "verified_activities": 0,
            "co2_kg": 0.0,
            "waste_kg": 0.0,
            "trees_planted": 0,
            "water_liters": 0.0,
            "top_student": None,
            "top_student_points": -1,
            "category_breakdown": {},
        }

    for u in users:
        if u.get("role", "student") == "admin":
            continue
        cid = u.get("college_id")
        if cid not in college_stats:
            continue
        st = college_stats[cid]
        pts = int(u.get("points", 0))
        st["total_points"] += pts
        st["student_count"] += 1
        st["verified_activities"] += int(u.get("verified_count", 0))
        imp = u.get("impact", {})
        st["co2_kg"] += float(imp.get("co2_kg", 0.0))
        st["waste_kg"] += float(imp.get("waste_kg", 0.0))
        st["trees_planted"] += int(imp.get("trees_planted", 0))
        st["water_liters"] += float(imp.get("water_liters", 0.0))
        if pts > st["top_student_points"]:
            st["top_student_points"] = pts
            st["top_student"] = u["name"]

    for sub in submissions:
        if sub.get("status") != "verified":
            continue
        cid = sub.get("college_id")
        if cid in college_stats:
            cat = sub.get("category", "other")
            bd = college_stats[cid]["category_breakdown"]
            bd[cat] = bd.get(cat, 0) + 1

    ranked = sorted(
        college_stats.values(),
        key=lambda c: (c["total_points"], c["co2_kg"], c["verified_activities"]),
        reverse=True,
    )

    leader_pts = max(1, ranked[0]["total_points"]) if ranked else 1
    for idx, item in enumerate(ranked, start=1):
        item["rank"] = idx
        item["avg_points_per_student"] = round(item["total_points"] / max(1, item["student_count"]), 1)
        item["co2_kg"] = round(item["co2_kg"], 1)
        item["waste_kg"] = round(item["waste_kg"], 1)
        item["water_liters"] = round(item["water_liters"], 1)
        item["power_pct"] = round((item["total_points"] / leader_pts) * 100, 1)
        bd = item["category_breakdown"]
        item["strongest_category"] = max(bd, key=bd.get) if bd else "tree_planting"
        item.pop("top_student_points", None)

    return ranked
