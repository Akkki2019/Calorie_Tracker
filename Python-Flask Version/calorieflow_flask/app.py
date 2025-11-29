# ============================================================
#  CalorieFlow — Clean & Optimized Flask App
# ============================================================

from flask import Flask, render_template, request, redirect, jsonify
import json
import os
from datetime import datetime
import time
import uuid
from dotenv import load_dotenv
import re
from huggingface_hub import InferenceClient
import config as cg

# ------------------------------------------------------------
#  INITIAL SETUP
# ------------------------------------------------------------
load_dotenv()

app = Flask(__name__)
app.config['SEND_FILE_MAX_AGE_DEFAULT'] = 0  # Disable static caching in dev

# File paths
FOOD_DB_FILE = "food_db.json"
MEALS_FILE = "meals.json"
TARGET_FILE = "target.json"

# HuggingFace setup
HF_API_KEY = cg.HF_API_KEY
hf_client = InferenceClient(
    model="Qwen/Qwen2.5-1.5B-Instruct",
    token=HF_API_KEY
)

# ------------------------------------------------------------
#  HELPER FUNCTIONS
# ------------------------------------------------------------

def load_json(file, default):
    """Load JSON safely, create if missing."""
    if not os.path.exists(file):
        save_json(file, default)
    with open(file, "r") as f:
        try:
            return json.load(f)
        except json.JSONDecodeError:
            return default


def save_json(file, data):
    """Save JSON with formatting."""
    with open(file, "w") as f:
        json.dump(data, f, indent=4)


@app.context_processor
def inject_timestamp():
    """Prevent browser caching of CSS."""
    return {"timestamp": int(time.time())}


def calculate_daily_totals(meals, days=7):
    """Return calories per day for last N days."""
    totals = {}
    for m in meals:
        date = m.get("date")
        if not date:
            continue
        calories = float(m.get("calories", 0)) * float(m.get("quantity", 1))
        totals[date] = totals.get(date, 0) + calories

    sorted_days = sorted(totals.items(), reverse=True)
    return [{"date": d, "calories": int(c)} for d, c in sorted_days][:days]


# ------------------------------------------------------------
#  HUGGINGFACE LLM CALORIE ESTIMATION
# ------------------------------------------------------------

def get_calories_from_llm(food_name):
    """
    Ask HuggingFace LLM to estimate calories per 100g.
    Returns an integer or None.
    """
    try:
        prompt = f"""
        Estimate calories per 100g for "{food_name}".
        Respond with ONLY a number. Example: 250
        """

        output = hf_client.text_generation(
            prompt,
            max_new_tokens=20,
            temperature=0.1,
            do_sample=False
        )

        text = output.strip()
        numbers = re.findall(r"\d+", text)

        if numbers:
            return int(numbers[0])

    except Exception as e:
        print("LLM ERROR:", e)

    return None


# ------------------------------------------------------------
#  ROUTES — MAIN UI
# ------------------------------------------------------------

@app.route("/")
def index():
    meals = load_json(MEALS_FILE, [])
    target = load_json(TARGET_FILE, {"daily_target": 2000})
    
    today = datetime.now().strftime("%Y-%m-%d")
    todays_meals = [m for m in meals if m.get("date") == today]

    total = sum(float(m["calories"]) * float(m["quantity"]) for m in todays_meals)
    total = max(0, int(total))

    daily_target = target["daily_target"]
    percent = min(100, int((total / daily_target) * 100)) if daily_target > 0 else 0

    return render_template(
        "index.html",
        meals=todays_meals,
        total=total,
        target=daily_target,
        percent=percent,
        over_target=(total > daily_target),
        daily_totals=calculate_daily_totals(meals)
    )


@app.route("/add", methods=["GET", "POST"])
def add():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        calories_str = request.form.get("calories", "0")
        quantity_str = request.form.get("quantity", "1")

        if not name or not calories_str:
            return redirect("/add")

        try:
            calories = int(calories_str)
            quantity = float(quantity_str)
            if calories <= 0 or quantity <= 0:
                return redirect("/add")
        except:
            return redirect("/add")

        meals = load_json(MEALS_FILE, [])
        meals.append({
            "id": str(uuid.uuid4()),
            "name": name,
            "calories": calories,
            "quantity": quantity,
            "date": datetime.now().strftime("%Y-%m-%d")
        })
        save_json(MEALS_FILE, meals)

        return redirect("/")

    food_db = load_json(FOOD_DB_FILE, [])
    return render_template("add.html", food_db=food_db)


@app.route("/settings", methods=["GET", "POST"])
def settings():
    if request.method == "POST":
        try:
            new_target = int(request.form["daily_target"])
            save_json(TARGET_FILE, {"daily_target": new_target})
        except:
            pass
        return redirect("/")

    target = load_json(TARGET_FILE, {"daily_target": 2000})
    return render_template("settings.html", target=target["daily_target"])


# ------------------------------------------------------------
#  ROUTES — ACTIONS (Delete, Reset)
# ------------------------------------------------------------

@app.post("/meal/<meal_id>/delete")
def delete_meal(meal_id):
    meals = load_json(MEALS_FILE, [])
    meals = [m for m in meals if m["id"] != meal_id]
    save_json(MEALS_FILE, meals)
    return redirect("/")


@app.post("/reset_today")
def reset_today():
    today = datetime.now().strftime("%Y-%m-%d")
    meals = load_json(MEALS_FILE, [])
    meals = [m for m in meals if m["date"] != today]
    save_json(MEALS_FILE, meals)
    return redirect("/")


# ------------------------------------------------------------
#  API ENDPOINT — LLM CALORIE PREDICTION
# ------------------------------------------------------------

@app.route("/api/estimate-calories")
def estimate_calories_api():
    food = request.args.get("food", "").strip()

    if not food:
        return jsonify({"error": "No food name provided"}), 400

    # check local DB
    food_db = load_json(FOOD_DB_FILE, [])
    for item in food_db:
        if item["name"].lower() == food.lower():
            return jsonify({"calories": item["calories"], "source": "local"})

    # fallback to LLM
    cal = get_calories_from_llm(food)
    if cal:
        return jsonify({"calories": cal, "source": "llm"})

    return jsonify({"error": "Could not estimate calories"}), 400


# ------------------------------------------------------------
#  START SERVER
# ------------------------------------------------------------

if __name__ == "__main__":
    app.run(debug=True)
