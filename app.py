from flask import Flask, render_template, request, redirect, url_for, session
import os
import random

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "supersecretkey")
# Needed for Hugging Face Spaces embedded view (third-party iframe)
app.config.update(
    SESSION_COOKIE_SAMESITE="None",
    SESSION_COOKIE_SECURE=True,
)

# ---------------- FOOD DATABASE ----------------
BASE_FOODS = [
    {"name": "Oats with Milk", "cal": 250, "cost": 30, "meal": "breakfast", "veg": True},
    {"name": "Poha", "cal": 220, "cost": 25, "meal": "breakfast", "veg": True},
    {"name": "Upma", "cal": 230, "cost": 25, "meal": "breakfast", "veg": True},
    {"name": "Idli Sambar", "cal": 200, "cost": 35, "meal": "breakfast", "veg": True},
    {"name": "Egg Omelette", "cal": 200, "cost": 20, "meal": "breakfast", "veg": False},
    {"name": "Boiled Eggs", "cal": 160, "cost": 15, "meal": "breakfast", "veg": False},
    {"name": "Dal Tadka & Rice", "cal": 450, "cost": 60, "meal": "lunch", "veg": True},
    {"name": "Rajma Chawal", "cal": 480, "cost": 70, "meal": "lunch", "veg": True},
    {"name": "Egg Curry & Rice", "cal": 550, "cost": 80, "meal": "lunch", "veg": False},
    {"name": "Roasted Chana", "cal": 150, "cost": 20, "meal": "snack", "veg": True},
    {"name": "Mixed Veg Salad", "cal": 120, "cost": 40, "meal": "snack", "veg": True},
    {"name": "Paneer Tikka", "cal": 250, "cost": 60, "meal": "snack", "veg": True},
    {"name": "Chicken Sandwich", "cal": 300, "cost": 70, "meal": "snack", "veg": False},
    {"name": "Paneer Butter Masala & Roti", "cal": 600, "cost": 110, "meal": "dinner", "veg": True},
    {"name": "Chicken Biryani", "cal": 650, "cost": 120, "meal": "dinner", "veg": False},
    {"name": "Fish Curry & Rice", "cal": 580, "cost": 130, "meal": "dinner", "veg": False},
]


def build_large_food_db():
    foods = list(BASE_FOODS)
    for i in range(1, 25):
        for base in BASE_FOODS:
            foods.append({
                "name": base["name"],  # clean name, no #n suffix
                "cal": int(base["cal"] * random.uniform(0.85, 1.15)),
                "cost": round(base["cost"] * random.uniform(0.85, 1.2), 1),
                "meal": base["meal"],
                "veg": base["veg"],
            })
    return foods


FOODS = build_large_food_db()


# ---------- CALCULATE CALORIES ----------
def calc_daily_calories(weight, height, age, gender, activity, goal_type, pace):
    if gender == "male":
        bmr = 10 * weight + 6.25 * height - 5 * age + 5
    else:
        bmr = 10 * weight + 6.25 * height - 5 * age - 161

    activity_map = {
        "sedentary": 1.2,
        "light": 1.375,
        "moderate": 1.55,
        "active": 1.725,
        "athlete": 1.9
    }
    tdee = bmr * activity_map.get(activity, 1.375)

    diff = pace * 7700 / 7  # per day deficit/surplus
    if goal_type == "lose":
        tdee -= diff
    elif goal_type == "gain":
        tdee += diff

    return int(max(1200, min(tdee, 4000)))


# ---------- GENERATE 1 DAY PLAN ----------
def generate_day_plan(day_num, cal_target, veg_only):
    meals = ["breakfast", "lunch", "snack", "dinner"]
    ratio = [0.25, 0.35, 0.15, 0.25]

    day = {"day": day_num, "meals": {}, "total_cal": 0, "total_cost": 0}

    for meal, r in zip(meals, ratio):
        options = [f for f in FOODS if f["meal"] == meal and (f["veg"] or not veg_only)]

        random.shuffle(options) # Shuffle the options to ensure variety and no duplicates

        meal_items = []
        cal_sum, cost_sum = 0, 0.0

        # Build list of items until target for that meal
        if options:
            for item in options:
                if cal_sum >= cal_target * r or len(meal_items) >= 8:
                    break
                meal_items.append(item)
                cal_sum += item["cal"]
                cost_sum += item["cost"]

        day["meals"][meal] = {
            "items": meal_items,              # list of dicts with name, cal, cost, ...
            "total_cal": cal_sum,             # int
            "total_cost": round(cost_sum, 1)  # float
        }

        day["total_cal"] += cal_sum
        day["total_cost"] += cost_sum

    # round total_cost at the end
    day["total_cost"] = round(day["total_cost"], 1)
    return day


# ---------- ROUTES ----------
@app.route("/")
def root():
    if 'username' in session:
        return redirect(url_for('home'))
    return render_template('login.html')

@app.route("/login", methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        # Here you can add real authentication
        session['username'] = request.form['username']
        return redirect(url_for('home'))
    return render_template("login.html")

@app.route("/home")
def home():
    if 'username' not in session:
        return redirect(url_for('login'))
    return render_template("index.html")

@app.route("/logout")
def logout():
    session.pop('username', None)
    return redirect(url_for('login'))


@app.route("/plan", methods=["POST"])
def plan():
    if 'username' not in session:
        return redirect(url_for('login'))
        
    form = request.form
    veg_only = (form.get("diet_type") == "veg")

    daily_calories = calc_daily_calories(
        float(form.get("weight", 70)),
        float(form.get("height", 170)),
        int(form.get("age", 25)),
        form.get("gender", "male"),
        form.get("activity", "light"),
        form.get("goal_type", "lose"),
        float(form.get("pace", 0.5))
    )

    days = min(30, max(7, int(form.get("days", 7))))
    plans = [generate_day_plan(i, daily_calories, veg_only) for i in range(1, days + 1)]

    # Meals are already randomized per category in generate_day_plan.
    # Do not shuffle meal slots, or breakfast/lunch/snack/dinner will get mismatched.

    calories_per_day = [p["total_cal"] for p in plans]
    cost_per_day = [p["total_cost"] for p in plans]

    summary = form.to_dict()
    summary["daily_calories"] = daily_calories
    summary["avg_cost"] = round(sum(cost_per_day) / days, 1)

    # make sure these keys exist so template doesn't crash if missing in form
    summary.setdefault("name", "User")
    summary.setdefault("goal_weight", summary.get("weight", ""))
    summary.setdefault("budget", summary.get("budget", ""))
    summary.setdefault("diet_type", summary.get("diet_type", "veg"))
    summary.setdefault("goal_type", "lose")

    return render_template(
        "plan.html",
        summary=summary,
        plans=plans,
        calories_per_day=calories_per_day,
        cost_per_day=cost_per_day
    )


if __name__ == "__main__":
    app.run(debug=True)

