"""AI features: workout planner, churn-risk detection, BMI, and a Q&A assistant.

Works fully offline with rule-based logic. If GEMINI_API_KEY is set, the workout
planner and assistant also use Gemini for richer, personalised answers.
"""
import os
from datetime import date, timedelta
import database as db

PLANS = {
    "Weight Loss": {
        "Beginner": ["Brisk walk / treadmill 25 min", "Bodyweight squats 3x15", "Push-ups (knee) 3x10",
                     "Plank 3x30s", "Cycling 15 min"],
        "Intermediate": ["HIIT 20 min", "Goblet squats 4x12", "Dumbbell rows 4x12",
                         "Mountain climbers 4x30s", "Rowing 15 min"],
        "Advanced": ["HIIT 30 min", "Barbell squats 5x8", "Deadlifts 4x6", "Burpees 5x15",
                     "Battle ropes 6x30s"],
    },
    "Muscle Gain": {
        "Beginner": ["Leg press 3x12", "Chest press machine 3x12", "Lat pulldown 3x12",
                     "Shoulder press 3x10", "Bicep curls 3x12"],
        "Intermediate": ["Bench press 4x8", "Barbell squats 4x8", "Pull-ups 4x8",
                         "Overhead press 4x8", "Romanian deadlift 3x10"],
        "Advanced": ["Bench press 5x5", "Squats 5x5", "Deadlifts 5x3", "Weighted pull-ups 4x6",
                     "Barbell rows 4x8"],
    },
    "General Fitness": {
        "Beginner": ["Warm-up jog 10 min", "Bodyweight circuit 3 rounds", "Stretching 10 min"],
        "Intermediate": ["Run 20 min", "Kettlebell circuit 4 rounds", "Core work 10 min"],
        "Advanced": ["Interval run 30 min", "Compound lifts 5x5", "Mobility 15 min"],
    },
    "Strength": {
        "Beginner": ["Goblet squat 3x8", "Dumbbell bench 3x8", "Seated row 3x10"],
        "Intermediate": ["Squat 5x5", "Bench 5x5", "Barbell row 5x5"],
        "Advanced": ["Squat 5x3", "Deadlift 5x3", "Overhead press 5x3", "Weighted dips 4x6"],
    },
}
GOALS = list(PLANS.keys())
LEVELS = ["Beginner", "Intermediate", "Advanced"]
DAYS = {"Beginner": 3, "Intermediate": 4, "Advanced": 5}


def bmi(weight_kg, height_cm):
    if not weight_kg or not height_cm:
        return None, "Unknown"
    b = weight_kg / ((height_cm / 100) ** 2)
    cat = ("Underweight" if b < 18.5 else "Normal" if b < 25 else
           "Overweight" if b < 30 else "Obese")
    return round(b, 1), cat


def _gemini(prompt):
    key = os.environ.get("GEMINI_API_KEY")
    if not key:
        return None
    try:
        import google.generativeai as genai
        genai.configure(api_key=key)
        return genai.GenerativeModel("gemini-1.5-flash").generate_content(prompt).text
    except Exception:
        return None


def generate_workout_plan(member):
    goal = member.get("goal") or "General Fitness"
    level = member.get("level") or "Beginner"
    b, cat = bmi(member.get("weight_kg"), member.get("height_cm"))
    ai = _gemini(
        f"Create a {DAYS[level]}-day weekly gym plan for a {member.get('age')}-year-old "
        f"{member.get('gender')} ({level}, goal: {goal}, BMI {b} {cat}). Concise bullets, "
        "include warm-up and cool-down, and a short safety note.")
    if ai:
        return ai
    exercises = PLANS.get(goal, PLANS["General Fitness"])[level]
    lines = [f"Plan for {member['name']} - Goal: {goal}, Level: {level}, BMI: {b} ({cat})",
             f"Train {DAYS[level]} days/week. Warm up 5-10 min before and stretch after.", ""]
    for d in range(1, DAYS[level] + 1):
        lines.append(f"Day {d}:")
        lines += [f"  - {e}" for e in exercises]
    lines.append("\nRest 48h between hard sessions, drink water, sleep 7-8 hours.")
    return "\n".join(lines)


def at_risk_members(inactive_days=14):
    """Churn prediction: expiring soon, expired, or not visiting recently."""
    out = []
    today = date.today()
    for m in db.list_members(only_active=True):
        reasons, score = [], 0
        if m["expiry_date"]:
            left = (date.fromisoformat(m["expiry_date"]) - today).days
            if left < 0:
                reasons.append("membership expired"); score += 3
            elif left <= 7:
                reasons.append(f"expires in {left} days"); score += 2
        lv = db.last_visit(m["id"])
        gap = (today - date.fromisoformat(lv)).days if lv else (today - date.fromisoformat(m["join_date"])).days
        if gap >= inactive_days:
            reasons.append(f"no visit for {gap} days"); score += 2
        if db.visits_in_last(m["id"], 30) < 4:
            reasons.append("fewer than 4 visits this month"); score += 1
        if reasons:
            out.append({"id": m["id"], "name": m["name"], "phone": m["phone"],
                        "risk": "High" if score >= 4 else "Medium" if score >= 2 else "Low",
                        "score": score, "reasons": ", ".join(reasons)})
    return sorted(out, key=lambda r: -r["score"])


def reminder_message(name, expiry):
    return (f"Hi {name}, your gym membership expires on {expiry}. Renew now to keep "
            "your streak going! See you at the gym.")


def ask_assistant(question):
    """Answer admin questions from live data (rule-based), optionally polished by Gemini."""
    q = question.lower()
    s = db.dashboard_stats()
    if "revenue" in q or "income" in q:
        ans = f"Revenue this month: Rs {s['month_revenue']:,.0f}."
    elif "expire" in q or "expiring" in q:
        e = db.expiring_members(7)
        ans = ("Expiring within 7 days: " + ", ".join(f"{m['name']} ({m['expiry_date']})" for m in e)
               ) if e else "No memberships expire in the next 7 days."
    elif "risk" in q or "churn" in q or "inactive" in q:
        r = at_risk_members()[:5]
        ans = "Top at-risk members: " + "; ".join(f"{x['name']} - {x['reasons']}" for x in r) if r else "No at-risk members."
    elif "today" in q or "attendance" in q:
        ans = f"{s['today_visits']} check-ins today."
    elif "member" in q:
        ans = (f"{s['total_members']} members total, {s['active_members']} active, "
               f"{s['expired_members']} expired.")
    else:
        ans = ("I can answer about revenue, expiring memberships, at-risk members, "
               "today's attendance, and member counts.")
    polished = _gemini(f"Rewrite this gym-admin answer in a friendly, concise way: {ans}")
    return polished or ans
