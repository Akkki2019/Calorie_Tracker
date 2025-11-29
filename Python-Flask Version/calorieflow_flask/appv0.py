from flask import Flask, render_template, request, redirect, jsonify
import json
import os
from datetime import datetime
import time
import uuid
import requests
import re
from dotenv import load_dotenv
import os
load_dotenv()

HF_API_KEY = os.getenv("HF_API_KEY")

from huggingface_hub import InferenceClient

hf_client = InferenceClient(
    model="Qwen/Qwen2.5-1.5B-Instruct",
    token=HF_API_KEY
)


app = Flask(__name__)

# Disable caching for static files in development
app.config['SEND_FILE_MAX_AGE_DEFAULT'] = 0

FOOD_DB_FILE = "food_db.json"
MEALS_FILE = "meals.json"
TARGET_FILE = "target.json"

# HuggingFace API Configuration
HF_API_TOKEN = os.getenv("HF_API_TOKEN", "your_token_here")
HF_MODEL_URL = "https://api-inference.huggingface.co/models/mistral-community/Mistral-7B-Instruct-v0.1"

#  --------Loading LLM Function ---------
def get_calories_from_llm(food_name):
    """Query HuggingFace LLM using the InferenceClient."""
    try:
        prompt = f'Estimate calories for the food item: "{food_name}". Respond with ONLY a number. Example: 250'

        result = hf_client.text_generation(
            prompt,
            max_new_tokens=15,
            temperature=0.1,
            do_sample=False
        )

        # result from huggingface_hub InferenceClient can be dict/list; handle common shapes
        raw = ""
        if isinstance(result, dict):
            raw = result.get("generated_text", "") or result.get("text", "")
        elif isinstance(result, list) and len(result) and isinstance(result[0], dict):
            raw = result[0].get("generated_text", "") or result[0].get("text", "")
        else:
            raw = str(result)

        raw = raw.strip()

        # Extract first number found
        import re
        m = re.search(r'\d+', raw)
        if m:
            return int(m.group(0))
        return None

    except Exception as e:
        print("HF LLM ERROR:", e)
        return None


# ---------- Load or init JSON files ----------
def load_json(file, default):
    if not os.path.exists(file):
        with open(file, "w") as f:
            json.dump(default, f)
    with open(file, "r") as f:
        return json.load(f)


def save_json(file, data):
    with open(file, "w") as f:
        json.dump(data, f, indent=4)

@app.route("/api/estimate-calories")
def estimate_calories_api():
    """AJAX endpoint to get estimated calories from LLM (with local DB fallback)."""
    food_name = request.args.get("food", "").strip()
    if not food_name:
        return jsonify({"error": "No food name provided"}), 400

    # Local DB lookup
    food_db = load_json(FOOD_DB_FILE, [])
    for food in food_db:
        if food.get("name", "").lower() == food_name.lower():
            return jsonify({"calories": food.get("calories"), "source": "local"})

    # LLM fallback
    calories = get_calories_from_llm(food_name)
    if calories is not None:
        return jsonify({"calories": calories, "source": "llm"})
    return jsonify({"error": "Could not estimate calories"}), 400




# Add timestamp to all templates for cache busting
@app.context_processor
def inject_timestamp():
    return {'timestamp': int(time.time())}


def calculate_daily_totals(meals, days=7):
    """Return latest N day totals sorted descending by date."""
    totals = {}
    for meal in meals:
        date = meal.get("date")
        if not date:
            continue
        calories = float(meal.get("calories", 0))
        quantity = float(meal.get("quantity", 1))
        totals[date] = totals.get(date, 0) + (calories * quantity)
    items = [
        {"date": date, "calories": int(total)}
        for date, total in sorted(totals.items(), reverse=True)
    ]
    return items[:days]


# ---------- Routes ----------
@app.route("/")
def index():
    # Reload data on each request to ensure freshness
    meals = load_json(MEALS_FILE, [])
    target = load_json(TARGET_FILE, {"daily_target": 2000})
    
    # Get today's meals
    today = datetime.now().strftime("%Y-%m-%d")
    todays_meals = [m for m in meals if m.get("date") == today]

    # Calculate total calories (calories per unit * quantity for each meal)
    total = sum(float(m.get("calories", 0)) * float(m.get("quantity", 1)) for m in todays_meals)
    total = max(0, int(total))  # Ensure total is never negative and convert to integer
    percent = min(100, max(0, int((total / target["daily_target"]) * 100))) if target["daily_target"] > 0 else 0

    return render_template("index.html",
                           meals=todays_meals,
                           total=total,
                           target=target["daily_target"],
                           percent=percent,
                           over_target=bool(target["daily_target"] > 0 and total > target["daily_target"]),
                           daily_totals=calculate_daily_totals(meals))


@app.route("/add", methods=["GET", "POST"])
def add():
    if request.method == "POST":
        # Use .get() with defaults to safely access form data
        name = request.form.get("name", "").strip()
        calories_str = request.form.get("calories", "0")
        quantity_str = request.form.get("quantity", "1")
        
        # Validate that required fields are present
        if not name or not calories_str:
            return redirect("/add")
        
        try:
            calories = int(calories_str)
            quantity = float(quantity_str)
            
            # Validate that calories and quantity are within acceptable ranges
            if calories <= 0:
                return redirect("/add")
            if quantity < 1:
                return redirect("/add")
                
        except (ValueError, TypeError):
            return redirect("/add")

        # Load current meals
        meals = load_json(MEALS_FILE, [])
        
        # Add new meal
        meals.append({
            "id": str(uuid.uuid4()),
            "name": name,
            "calories": calories,
            "quantity": quantity,
            "date": datetime.now().strftime("%Y-%m-%d")
        })

        # Save updated meals
        save_json(MEALS_FILE, meals)
        return redirect("/")

    # Load food database for display
    food_db = load_json(FOOD_DB_FILE, [])
    return render_template("add.html", food_db=food_db)


@app.route("/settings", methods=["GET", "POST"])
def settings():
    if request.method == "POST":
        daily_target_str = request.form.get("daily_target", "2000")
        try:
            new_target = int(daily_target_str)
            target = {"daily_target": new_target}
            save_json(TARGET_FILE, target)
        except (ValueError, TypeError):
            pass  # Keep existing target if invalid input
        return redirect("/")

    # Load current target
    target = load_json(TARGET_FILE, {"daily_target": 2000})
    return render_template("settings.html", target=target["daily_target"])


@app.route("/search")
def search():
    """ AJAX endpoint for food lookup """
    food_db = load_json(FOOD_DB_FILE, [])
    query = request.args.get("q", "").lower()
    results = [f for f in food_db if query in f["name"].lower()]
    return jsonify(results)


@app.post("/meal/<meal_id>/delete")
def delete_meal(meal_id):
    """Remove a single meal entry by ID."""
    meals = load_json(MEALS_FILE, [])
    updated = [m for m in meals if str(m.get("id")) != str(meal_id)]
    save_json(MEALS_FILE, updated)
    return redirect("/")


@app.post("/reset_today")
def reset_today():
    """Remove all meals recorded for today."""
    meals = load_json(MEALS_FILE, [])
    today = datetime.now().strftime("%Y-%m-%d")
    updated = [m for m in meals if m.get("date") != today]
    save_json(MEALS_FILE, updated)
    return redirect("/")


def get_calories_from_llm(food_name):
    """Query HuggingFace LLM using the InferenceClient."""
    try:
        prompt = f'Estimate calories for the food item: "{food_name}". Respond with ONLY a number. Example: 250'

        result = hf_client.text_generation(
            prompt,
            max_new_tokens=15,
            temperature=0.1,
            do_sample=False
        )

        # result from huggingface_hub InferenceClient can be dict/list; handle common shapes
        raw = ""
        if isinstance(result, dict):
            raw = result.get("generated_text", "") or result.get("text", "")
        elif isinstance(result, list) and len(result) and isinstance(result[0], dict):
            raw = result[0].get("generated_text", "") or result[0].get("text", "")
        else:
            raw = str(result)

        raw = raw.strip()

        # Extract first number found
        import re
        m = re.search(r'\d+', raw)
        if m:
            return int(m.group(0))
        return None

    except Exception as e:
        print("HF LLM ERROR:", e)
        return None



@app.route("/api/estimate-calories")
def estimate_calories():
    """AJAX endpoint to get estimated calories from LLM (with local DB fallback)."""
    food_name = request.args.get("food", "").strip()
    if not food_name:
        return jsonify({"error": "No food name provided"}), 400

    # Local DB lookup
    food_db = load_json(FOOD_DB_FILE, [])
    for food in food_db:
        if food.get("name", "").lower() == food_name.lower():
            return jsonify({"calories": food.get("calories"), "source": "local"})

    # LLM fallback
    calories = get_calories_from_llm(food_name)
    if calories is not None:
        return jsonify({"calories": calories, "source": "llm"})
    return jsonify({"error": "Could not estimate calories"}), 400


# ---------- Start server ----------
if __name__ == "__main__":
    app.run(debug=True)
