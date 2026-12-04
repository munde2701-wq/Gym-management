"""Fill the database with demo data:  python seed_data.py"""
import random
from datetime import date, timedelta
import database as db

db.init_db()
if not db.list_members():
    names = ["Aarav Patil", "Sneha Kulkarni", "Rohan Deshmukh", "Priya Joshi", "Vikram Shinde",
             "Neha Pawar", "Kunal More", "Anjali Gaikwad"]
    plans = db.list_plans()
    for n in names:
        join = date.today() - timedelta(days=random.randint(5, 120))
        p = random.choice(plans)
        mid = db.add_member(n, p["id"], phone=f"98{random.randint(10000000, 99999999)}",
                            age=random.randint(18, 45), gender=random.choice(["Male", "Female"]),
                            height_cm=random.randint(155, 185), weight_kg=random.randint(50, 95),
                            goal=random.choice(["Weight Loss", "Muscle Gain", "General Fitness", "Strength"]),
                            level=random.choice(["Beginner", "Intermediate", "Advanced"]),
                            join_date=join.isoformat())
        for _ in range(random.randint(0, 12)):
            d = date.today() - timedelta(days=random.randint(0, 40))
            if d >= join:
                try:
                    db.check_in(mid, f"{d.isoformat()}T07:30")
                    db.check_out(mid, f"{d.isoformat()}T08:45")
                except ValueError:
                    pass
        for i in range(3):
            db.log_workout(mid, "Bench Press", 3, 10, 40 + i * 2.5,
                           logged_on=(date.today() - timedelta(days=14 - i * 5)).isoformat())
    print("Demo data added.")
