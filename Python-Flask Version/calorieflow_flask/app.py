# ============================================================
#  CalorieFlow — Clean & Optimized Flask App
# ============================================================

from flask import Flask, render_template, request, redirect, jsonify, session, flash, url_for
from datetime import datetime, date, timedelta
import json
import os
import time
import uuid
from dotenv import load_dotenv
from werkzeug.security import generate_password_hash, check_password_hash

# ------------------------------------------------------------
#  INITIAL SETUP
# ------------------------------------------------------------
load_dotenv()

app = Flask(__name__)
app.secret_key = "your_secret_key_here_change_in_production"

# Disable caching for static files in development
app.config['SEND_FILE_MAX_AGE_DEFAULT'] = 0

# File paths
USERS_FILE = "users.json"
GLOBAL_FOOD_DB = "food_db.json"
USER_DATA_DIR = "user_data"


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


def get_user_meals_file(username):
    """Get meals file path for specific user."""
    return f'{USER_DATA_DIR}/{username}_meals.json'


def get_user_target_file(username):
    """Get target file path for specific user."""
    return f'user_data/{username}_target.json'


def get_user_settings_file(username):
    """Return path to user's settings file"""
    return f'{USER_DATA_DIR}/{username}_settings.json'


def load_user_target(username):
    """Load user's calorie target (default 2000)"""
    try:
        settings = load_json(get_user_settings_file(username), {})
        return int(settings.get('daily_target', 2000))
    except:
        return 2000


def save_user_target(username, target):
    """Save user's calorie target"""
    try:
        settings = load_json(get_user_settings_file(username), {})
        settings['daily_target'] = int(target)
        save_json(get_user_settings_file(username), settings)
        return True
    except Exception as e:
        print(f"Error saving target: {e}")
        return False


def ensure_user_folder():
    """Ensure user_data folder exists."""
    if not os.path.exists("user_data"):
        os.makedirs("user_data")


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


def add_to_global_food_db(name, calories):
    """Add new food item to global food database."""
    food_db = load_json(GLOBAL_FOOD_DB, [])
    
    # Check if already exists
    for food in food_db:
        if food.get("name", "").lower() == name.lower():
            return  # Already exists
    
    # Add new food
    food_db.append({
        "id": str(uuid.uuid4()),
        "name": name,
        "calories": calories,
        "added_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    })
    
    save_json(GLOBAL_FOOD_DB, food_db)


# ---------- Authentication Routes ----------
@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "").strip()
        confirm_password = request.form.get("confirm_password", "").strip()
        
        # Validation
        if not username or not password:
            return render_template("register.html", error="Username and password required")
        
        if len(password) < 6:
            return render_template("register.html", error="Password must be at least 6 characters")
        
        if password != confirm_password:
            return render_template("register.html", error="Passwords do not match")
        
        # Load users
        users = load_json(USERS_FILE, {})
        
        # Check if user already exists
        if username in users:
            return render_template("register.html", error="Username already exists")
        
        # Create new user
        ensure_user_folder()
        users[username] = {
            "password": generate_password_hash(password),
            "created_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        }
        
        save_json(USERS_FILE, users)
        
        # Initialize user files
        save_json(get_user_meals_file(username), [])
        save_json(get_user_target_file(username), {"daily_target": 2000})
        
        return redirect("/login?success=Account created successfully")
    
    return render_template("register.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "").strip()
        
        if not username or not password:
            return render_template("login.html", error="Username and password required")
        
        # Load users
        users = load_json(USERS_FILE, {})
        
        # Check if user exists and password is correct
        if username not in users:
            return render_template("login.html", error="Invalid username or password")
        
        if not check_password_hash(users[username]["password"], password):
            return render_template("login.html", error="Invalid username or password")
        
        # Set session
        session["username"] = username
        return redirect("/")
    
    success = request.args.get("success")
    return render_template("login.html", success=success)


@app.route("/logout")
def logout():
    session.clear()
    return redirect("/login")


# ---------- Helper function to check login ----------
def login_required(f):
    """Decorator to check if user is logged in."""
    from functools import wraps
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if "username" not in session:
            return redirect("/login")
        return f(*args, **kwargs)
    return decorated_function


# ---------- Main Routes ----------
@app.route('/', methods=['GET'])
@app.route('/index', methods=['GET'])
@login_required
def index():
    username = session.get('username')
    
    # get today's meals for the signed-in user
    meals = get_today_meals(username) if 'get_today_meals' in globals() else []
    
    # compute total calories (calories * quantity)
    total = sum(int(m.get('calories', 0)) * int(m.get('quantity', 1)) for m in meals)
    
    # load user's target from storage (not just session)
    target = load_user_target(username)
    session['target'] = target
    session.modified = True
    
    percent = 0
    if target > 0:
        percent = int(min(100, (total / target) * 100))
    over_target = total > target

    return render_template('index.html',
                           meals=meals,
                           total=total,
                           target=target,
                           percent=percent,
                           over_target=over_target)


# simple session-backed helpers (safe for small/local apps)
def get_all_foods():
    return session.get('foods', [])

def save_food(food):
    foods = session.get('foods', [])
    # avoid duplicates by name (case-insensitive)
    if not any(f.get('name','').lower() == food.get('name','').lower() for f in foods):
        foods.insert(0, {'name': food['name'], 'calories': int(food.get('calories', 0))})
        session['foods'] = foods
        session.modified = True

def get_today_meals(username):
    all_meals = load_json(get_user_meals_file(username), [])
    today_str = date.today().strftime("%Y-%m-%d")
    return [m for m in all_meals if m.get('date') == today_str]


def get_all_user_meals(username):
    """Get all meals for a user (not just today)"""
    try:
        return load_json(get_user_meals_file(username), [])
    except:
        return []

def get_meals_by_date_range(username, start_date, end_date):
    """Get meals within a date range"""
    all_meals = get_all_user_meals(username)
    result = []
    for meal in all_meals:
        meal_date = datetime.strptime(meal.get('date', ''), "%Y-%m-%d").date()
        if start_date <= meal_date <= end_date:
            result.append(meal)
    return result

def compute_daily_totals(meals):
    """Compute total calories per day from meals list"""
    daily = {}
    for meal in meals:
        d = meal.get('date', '')
        if d:
            cal = int(meal.get('calories', 0)) * int(meal.get('quantity', 1))
            daily[d] = daily.get(d, 0) + cal
    return daily


# --- add route (POST returns JSON for AJAX, GET sends only today's meals) ---
@app.route('/add', methods=['GET', 'POST'])
@login_required
def add():
    username = session.get('username')
    if request.method == 'POST':
        is_ajax = request.is_json or request.headers.get('X-Requested-With') == 'XMLHttpRequest'
        if is_ajax:
            data = request.get_json() or {}
            name = (data.get('name') or '').strip()
            try:
                calories = int(data.get('calories') or 0)
            except (ValueError, TypeError):
                calories = -1
            try:
                quantity = int(data.get('quantity') or 1)
            except (ValueError, TypeError):
                quantity = 1
        else:
            name = (request.form.get('name') or '').strip()
            try:
                calories = int(request.form.get('calories') or 0)
            except (ValueError, TypeError):
                calories = -1
            try:
                quantity = int(request.form.get('quantity') or 1)
            except (ValueError, TypeError):
                quantity = 1

        if not name:
            return (jsonify(success=False, message='Food name is required'), 400) if is_ajax else (flash('Food name required'), redirect(url_for('add')))

        if calories < 1:
            return (jsonify(success=False, message='Calories must be >= 1'), 400) if is_ajax else (flash('Calories must be >=1'), redirect(url_for('add')))

        # create meal record
        today = date.today().strftime("%Y-%m-%d")
        saved_meal = {
            "id": int(datetime.utcnow().timestamp() * 1000),
            "name": name,
            "calories": int(calories),
            "quantity": int(quantity),
            "date": today,
            "added_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        }

        # persist meal into user's meals file
        try:
            user_file = get_user_meals_file(username)
            user_meals = load_json(user_file, [])
            user_meals.insert(0, saved_meal)
            save_json(user_file, user_meals)
            # persist global food if new (leave global DB intact otherwise)
            global_foods = load_json(GLOBAL_FOOD_DB, [])
            if not any(f.get('name','').lower() == name.lower() for f in global_foods):
                global_foods.insert(0, {"name": name, "calories": int(calories)})
                save_json(GLOBAL_FOOD_DB, global_foods)
        except Exception as exc:
            if is_ajax:
                return jsonify(success=False, message='Server error saving item'), 500
            flash('Server error saving item')
            return redirect(url_for('add'))

        if is_ajax:
            # return only the saved meal (client will update today's list)
            return jsonify(success=True, message='Meal added', meal=saved_meal), 200

        flash('Meal added')
        return redirect(url_for('index'))

    # GET: render add page — pass only today's meals (not the entire global DB)
    todays_meals = get_today_meals(session.get('username'))
    return render_template('add.html', todays_meals=todays_meals)


@app.route("/settings", methods=["GET", "POST"])
@login_required
def settings():
    username = session.get('username')
    
    if request.method == 'POST':
        try:
            daily_target = int(request.form.get('daily_target', 2000))
            # validate range
            if daily_target < 500:
                daily_target = 500
            if daily_target > 5000:
                daily_target = 5000
            
            # persist target
            if save_user_target(username, daily_target):
                session['target'] = daily_target
                session.modified = True
                flash('Target updated successfully', 'success')
            else:
                flash('Error saving target', 'error')
        except ValueError:
            flash('Invalid target value', 'error')
        
        return redirect(url_for('settings'))
    
    # GET: load and display current target
    target = load_user_target(username)
    session['target'] = target
    session.modified = True
    
    return render_template('settings.html', target=target)


@app.route("/search")
@login_required
def search():
    """AJAX endpoint for food lookup from global database."""
    food_db = load_json(GLOBAL_FOOD_DB, [])
    query = request.args.get("q", "").lower()
    results = [f for f in food_db if query in f["name"].lower()]
    return jsonify(results)


@app.route("/api/get-calories")
@login_required
def get_calories():
    """AJAX endpoint to get calories for a food item."""
    food_name = request.args.get("food", "").strip().lower()
    
    if not food_name:
        return jsonify({"calories": None}), 400
    
    food_db = load_json(GLOBAL_FOOD_DB, [])
    
    for food in food_db:
        if food.get("name", "").lower() == food_name:
            return jsonify({"calories": food.get("calories")})
    
    return jsonify({"calories": None}), 404


@app.post("/meal/<meal_id>/delete")
@login_required
def delete_meal(meal_id):
    """Remove a single meal entry by ID."""
    username = session["username"]
    meals = load_json(get_user_meals_file(username), [])
    updated = [m for m in meals if str(m.get("id")) != str(meal_id)]
    save_json(get_user_meals_file(username), updated)
    return redirect("/")


@app.post("/reset_today")
@login_required
def reset_today():
    """Remove all meals recorded for today."""
    username = session["username"]
    meals = load_json(get_user_meals_file(username), [])
    today = datetime.now().strftime("%Y-%m-%d")
    updated = [m for m in meals if m.get("date") != today]
    save_json(get_user_meals_file(username), updated)
    return redirect("/")


@app.route('/stats', methods=['GET'])
@login_required
def stats():
    username = session.get('username')
    target = load_user_target(username)
    
    # determine view (day/week/month)
    view = request.args.get('view', 'week')  # default week
    today = date.today()
    
    if view == 'day':
        # single day view
        start_date = today
        end_date = today
        label = today.strftime("%A, %B %d, %Y")
    elif view == 'month':
        # current month view
        start_date = date(today.year, today.month, 1)
        if today.month == 12:
            end_date = date(today.year + 1, 1, 1) - timedelta(days=1)
        else:
            end_date = date(today.year, today.month + 1, 1) - timedelta(days=1)
        label = today.strftime("%B %Y")
    else:  # week
        # current week (Mon-Sun)
        start_date = today - timedelta(days=today.weekday())
        end_date = start_date + timedelta(days=6)
        label = f"{start_date.strftime('%b %d')} - {end_date.strftime('%b %d, %Y')}"
    
    # get meals in range
    meals = get_meals_by_date_range(username, start_date, end_date)
    daily_totals = compute_daily_totals(meals)
    
    # compute stats
    total_cal = sum(daily_totals.values())
    avg_cal = int(total_cal / len(daily_totals)) if daily_totals else 0
    achieved = sum(1 for cal in daily_totals.values() if cal <= target)
    
    # build day-by-day data for chart
    chart_data = []
    current = start_date
    while current <= end_date:
        date_str = current.strftime("%Y-%m-%d")
        cal = daily_totals.get(date_str, 0)
        chart_data.append({
            'date': date_str,
            'day': current.strftime("%a")[0],  # S,M,T,W,T,F,S
            'calories': cal,
            'target_met': cal <= target
        })
        current += timedelta(days=1)
    
    return render_template('stats.html',
                           view=view,
                           label=label,
                           total=total_cal,
                           avg=avg_cal,
                           achieved=achieved,
                           target=target,
                           chart_data=chart_data,
                           start_date=start_date,
                           end_date=end_date)

# ---------- Start server ----------
if __name__ == "__main__":
    app.run(debug=True)
