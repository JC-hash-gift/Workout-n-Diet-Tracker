import os
from datetime import datetime, date, timedelta
from flask import Flask, request, jsonify, render_template, session, redirect, url_for
from sqlalchemy import create_engine, and_, desc
from sqlalchemy.orm import sessionmaker
from werkzeug.security import generate_password_hash, check_password_hash
from functools import wraps
import json

from models import Base, User, Food, Workout, DailyLog, FoodEntry

app = Flask(__name__)
app.secret_key = 'your-secret-key-here-change-in-production-123456789'

# Database setup
BASE_DIR = os.path.abspath(os.path.dirname(__file__))
DB_PATH = os.path.join(BASE_DIR, "data", "tracker.db")

# Ensure directories exist
os.makedirs(os.path.join(BASE_DIR, "data"), exist_ok=True)

engine = create_engine(f"sqlite:///{DB_PATH}", echo=True)
Base.metadata.create_all(engine)
Session = sessionmaker(bind=engine)

# Decorators
def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            return jsonify({"error": "Authentication required"}), 401
        return f(*args, **kwargs)
    return decorated_function

# Helper Functions
def calculate_bmi(weight, height):
    """Calculate BMI from weight(kg) and height(cm)"""
    h = height / 100
    return round(weight / (h * h), 2)

def calculate_bmr(age, sex, weight, height):
    """Calculate BMR using Mifflin-St Jeor Equation"""
    if sex.lower() == "male":
        return round(10 * weight + 6.25 * height - 5 * age + 5, 2)
    else:
        return round(10 * weight + 6.25 * height - 5 * age - 161, 2)

def calculate_tdee(bmr, activity_level):
    """Calculate Total Daily Energy Expenditure"""
    activity_multipliers = {
        "sedentary": 1.2,
        "light": 1.375,
        "moderate": 1.55,
        "active": 1.725,
        "very_active": 1.9
    }
    return round(bmr * activity_multipliers.get(activity_level, 1.2), 2)

def get_calorie_goal(tdee, goal):
    """Calculate daily calorie target based on goal"""
    if goal == "lose":
        return round(tdee - 500, 2)
    elif goal == "gain":
        return round(tdee + 500, 2)
    else:
        return round(tdee, 2)

# Routes
@app.route("/")
def home():
    """Home page"""
    if 'user_id' in session:
        return redirect(url_for('dashboard'))
    return render_template("index.html")

@app.route("/dashboard")
@login_required
def dashboard():
    """Main dashboard"""
    return render_template("dashboard.html")

@app.route("/api/register", methods=["POST"])
def register():
    """Register a new user"""
    session_db = Session()
    try:
        data = request.json
        
        # Check if user already exists
        existing_user = session_db.query(User).filter_by(email=data["email"]).first()
        if existing_user:
            return jsonify({"error": "Email already registered"}), 400
        
        # Calculate health metrics
        bmi = calculate_bmi(data["weight_kg"], data["height_cm"])
        bmr = calculate_bmr(data["age"], data["sex"], data["weight_kg"], data["height_cm"])
        tdee = calculate_tdee(bmr, data["activity_level"])
        calorie_goal = get_calorie_goal(tdee, data["goal"])
        
        # Create new user
        user = User(
            name=data["name"],
            email=data["email"],
            password_hash=generate_password_hash(data["password"]),
            age=data["age"],
            sex=data["sex"],
            weight_kg=data["weight_kg"],
            height_cm=data["height_cm"],
            activity_level=data["activity_level"],
            goal=data["goal"],
            bmi=bmi,
            bmr=bmr,
            tdee=tdee,
            daily_calorie_goal=calorie_goal
        )
        
        session_db.add(user)
        session_db.commit()
        
        return jsonify({
            "message": "User registered successfully",
            "user_id": user.id,
            "bmi": bmi,
            "bmr": bmr,
            "tdee": tdee,
            "calorie_goal": calorie_goal
        }), 201
        
    except Exception as e:
        session_db.rollback()
        return jsonify({"error": str(e)}), 500
    finally:
        session_db.close()

@app.route("/api/login", methods=["POST"])
def login():
    """Login user"""
    session_db = Session()
    try:
        data = request.json
        user = session_db.query(User).filter_by(email=data["email"]).first()
        
        if user and check_password_hash(user.password_hash, data["password"]):
            session['user_id'] = user.id
            session['user_name'] = user.name
            return jsonify({
                "message": "Login successful",
                "user_id": user.id,
                "name": user.name
            }), 200
        else:
            return jsonify({"error": "Invalid email or password"}), 401
            
    except Exception as e:
        return jsonify({"error": str(e)}), 500
    finally:
        session_db.close()

@app.route("/api/logout", methods=["POST"])
def logout():
    """Logout user"""
    session.clear()
    return jsonify({"message": "Logged out successfully"}), 200

@app.route("/api/user/profile", methods=["GET"])
@login_required
def get_user_profile():
    """Get user profile"""
    session_db = Session()
    try:
        user = session_db.query(User).filter_by(id=session['user_id']).first()
        if not user:
            return jsonify({"error": "User not found"}), 404
        
        return jsonify({
            "id": user.id,
            "name": user.name,
            "email": user.email,
            "age": user.age,
            "sex": user.sex,
            "weight_kg": user.weight_kg,
            "height_cm": user.height_cm,
            "activity_level": user.activity_level,
            "goal": user.goal,
            "bmi": user.bmi,
            "bmr": user.bmr,
            "tdee": user.tdee,
            "daily_calorie_goal": user.daily_calorie_goal
        }), 200
    finally:
        session_db.close()

@app.route("/api/user/profile", methods=["PUT"])
@login_required
def update_user_profile():
    """Update user profile"""
    session_db = Session()
    try:
        user = session_db.query(User).filter_by(id=session['user_id']).first()
        if not user:
            return jsonify({"error": "User not found"}), 404
        
        data = request.json
        
        if "weight_kg" in data:
            user.weight_kg = data["weight_kg"]
        if "activity_level" in data:
            user.activity_level = data["activity_level"]
        if "goal" in data:
            user.goal = data["goal"]
        
        # Recalculate metrics
        user.bmi = calculate_bmi(user.weight_kg, user.height_cm)
        user.bmr = calculate_bmr(user.age, user.sex, user.weight_kg, user.height_cm)
        user.tdee = calculate_tdee(user.bmr, user.activity_level)
        user.daily_calorie_goal = get_calorie_goal(user.tdee, user.goal)
        
        session_db.commit()
        
        return jsonify({
            "message": "Profile updated successfully",
            "bmi": user.bmi,
            "bmr": user.bmr,
            "tdee": user.tdee,
            "daily_calorie_goal": user.daily_calorie_goal
        }), 200
        
    except Exception as e:
        session_db.rollback()
        return jsonify({"error": str(e)}), 500
    finally:
        session_db.close()

@app.route("/api/foods", methods=["GET"])
@login_required
def get_foods():
    """Get all foods"""
    session_db = Session()
    try:
        foods = session_db.query(Food).order_by(Food.name).all()
        
        return jsonify([{
            "id": f.id,
            "name": f.name,
            "serving": f.serving,
            "serving_size_g": f.serving_size_g,
            "kcal_per_100g": f.kcal_per_100g,
            "protein_per_100g": f.protein_per_100g,
            "carbs_per_100g": f.carbs_per_100g,
            "fat_per_100g": f.fat_per_100g
        } for f in foods]), 200
        
    finally:
        session_db.close()

@app.route("/api/workouts", methods=["GET"])
@login_required
def get_workouts():
    """Get all workouts"""
    session_db = Session()
    try:
        workouts = session_db.query(Workout).order_by(Workout.name).all()
        
        return jsonify([{
            "id": w.id,
            "name": w.name,
            "calories_per_hour": w.calories_per_hour,
            "category": w.category,
            "description": w.description
        } for w in workouts]), 200
        
    finally:
        session_db.close()

@app.route("/api/daily/food", methods=["POST"])
@login_required
def add_food_entry():
    """Add food to today's log"""
    session_db = Session()
    try:
        today = date.today()
        data = request.json
        
        # Get or create daily log
        daily_log = session_db.query(DailyLog).filter_by(
            user_id=session['user_id'],
            date=today
        ).first()
        
        if not daily_log:
            daily_log = DailyLog(
                user_id=session['user_id'],
                date=today
            )
            session_db.add(daily_log)
            session_db.flush()
        
        # Get food item
        food = session_db.query(Food).filter_by(id=data["food_id"]).first()
        if not food:
            return jsonify({"error": "Food not found"}), 404
        
        # Calculate calories
        serving_multiplier = data["servings"] * (data.get("serving_size_g", food.serving_size_g) / 100)
        calories = round(food.kcal_per_100g * serving_multiplier, 2)
        protein = round(food.protein_per_100g * serving_multiplier, 2)
        carbs = round(food.carbs_per_100g * serving_multiplier, 2)
        fat = round(food.fat_per_100g * serving_multiplier, 2)
        
        # Create food entry
        food_entry = FoodEntry(
            daily_log_id=daily_log.id,
            food_id=data["food_id"],
            servings=data["servings"],
            serving_size_g=data.get("serving_size_g", food.serving_size_g),
            calories=calories,
            protein=protein,
            carbs=carbs,
            fat=fat,
            meal_type=data.get("meal_type", "other")
        )
        
        session_db.add(food_entry)
        
        # Update daily totals
        daily_log.total_calories = (daily_log.total_calories or 0) + calories
        daily_log.total_protein = (daily_log.total_protein or 0) + protein
        daily_log.total_carbs = (daily_log.total_carbs or 0) + carbs
        daily_log.total_fat = (daily_log.total_fat or 0) + fat
        
        session_db.commit()
        
        return jsonify({
            "message": "Food added successfully",
            "entry_id": food_entry.id,
            "calories": calories
        }), 201
        
    except Exception as e:
        session_db.rollback()
        return jsonify({"error": str(e)}), 500
    finally:
        session_db.close()

@app.route("/api/daily/workout", methods=["POST"])
@login_required
def add_workout_entry():
    """Add workout to today's log"""
    session_db = Session()
    try:
        today = date.today()
        data = request.json
        
        # Get or create daily log
        daily_log = session_db.query(DailyLog).filter_by(
            user_id=session['user_id'],
            date=today
        ).first()
        
        if not daily_log:
            daily_log = DailyLog(
                user_id=session['user_id'],
                date=today
            )
            session_db.add(daily_log)
            session_db.flush()
        
        # Get workout
        workout = session_db.query(Workout).filter_by(id=data["workout_id"]).first()
        if not workout:
            return jsonify({"error": "Workout not found"}), 404
        
        # Calculate calories burned
        calories_burned = round((workout.calories_per_hour / 60) * data["duration_minutes"], 2)
        
        # Add to daily log
        if daily_log.workouts_data is None:
            daily_log.workouts_data = []
        
        workout_entry = {
            "workout_id": data["workout_id"],
            "workout_name": workout.name,
            "duration_minutes": data["duration_minutes"],
            "calories_burned": calories_burned,
            "added_at": datetime.now().isoformat()
        }
        
        daily_log.workouts_data.append(workout_entry)
        daily_log.total_calories_burned = (daily_log.total_calories_burned or 0) + calories_burned
        session_db.commit()
        
        return jsonify({
            "message": "Workout added successfully",
            "calories_burned": calories_burned
        }), 201
        
    except Exception as e:
        session_db.rollback()
        return jsonify({"error": str(e)}), 500
    finally:
        session_db.close()

@app.route("/api/daily/summary", methods=["GET"])
@login_required
def get_daily_summary():
    """Get today's summary"""
    session_db = Session()
    try:
        today = date.today()
        user = session_db.query(User).filter_by(id=session['user_id']).first()
        
        daily_log = session_db.query(DailyLog).filter_by(
            user_id=session['user_id'],
            date=today
        ).first()
        
        if not daily_log:
            daily_log = DailyLog(
                user_id=session['user_id'],
                date=today
            )
            session_db.add(daily_log)
            session_db.commit()
        
        # Get food entries with details
        food_entries = []
        for entry in daily_log.food_entries:
            food = session_db.query(Food).filter_by(id=entry.food_id).first()
            food_entries.append({
                "id": entry.id,
                "food_name": food.name if food else "Unknown",
                "servings": entry.servings,
                "calories": entry.calories,
                "protein": entry.protein,
                "carbs": entry.carbs,
                "fat": entry.fat,
                "meal_type": entry.meal_type
            })
        
        return jsonify({
            "date": today.isoformat(),
            "calorie_goal": user.daily_calorie_goal,
            "total_calories": daily_log.total_calories or 0,
            "calories_remaining": max(0, (user.daily_calorie_goal or 2000) - (daily_log.total_calories or 0)),
            "total_protein": daily_log.total_protein or 0,
            "total_carbs": daily_log.total_carbs or 0,
            "total_fat": daily_log.total_fat or 0,
            "calories_burned": daily_log.total_calories_burned or 0,
            "net_calories": (daily_log.total_calories or 0) - (daily_log.total_calories_burned or 0),
            "food_entries": food_entries,
            "workouts": daily_log.workouts_data or []
        }), 200
        
    finally:
        session_db.close()

@app.route("/api/history", methods=["GET"])
@login_required
def get_history():
    """Get historical data"""
    session_db = Session()
    try:
        days = request.args.get('days', 7, type=int)
        start_date = date.today() - timedelta(days=days)
        
        logs = session_db.query(DailyLog).filter(
            and_(
                DailyLog.user_id == session['user_id'],
                DailyLog.date >= start_date
            )
        ).order_by(DailyLog.date).all()
        
        history = []
        for log in logs:
            history.append({
                "date": log.date.isoformat(),
                "calories_consumed": log.total_calories or 0,
                "calories_burned": log.total_calories_burned or 0,
                "protein": log.total_protein or 0,
                "carbs": log.total_carbs or 0,
                "fat": log.total_fat or 0
            })
        
        return jsonify(history), 200
        
    finally:
        session_db.close()

# Initialize default data
def init_default_data():
    """Add default foods and workouts"""
    session_db = Session()
    try:
        # Check if foods exist
        if session_db.query(Food).count() == 0:
            default_foods = [
                Food(name="Chicken Breast", serving="100g", serving_size_g=100, kcal_per_100g=165, protein_per_100g=31, carbs_per_100g=0, fat_per_100g=3.6),
                Food(name="Brown Rice", serving="100g", serving_size_g=100, kcal_per_100g=111, protein_per_100g=2.6, carbs_per_100g=23, fat_per_100g=0.9),
                Food(name="Broccoli", serving="100g", serving_size_g=100, kcal_per_100g=34, protein_per_100g=2.8, carbs_per_100g=7, fat_per_100g=0.4),
                Food(name="Salmon", serving="100g", serving_size_g=100, kcal_per_100g=208, protein_per_100g=20, carbs_per_100g=0, fat_per_100g=13),
                Food(name="Eggs", serving="1 large", serving_size_g=50, kcal_per_100g=155, protein_per_100g=13, carbs_per_100g=1.1, fat_per_100g=11),
                Food(name="Oatmeal", serving="100g", serving_size_g=100, kcal_per_100g=68, protein_per_100g=2.4, carbs_per_100g=12, fat_per_100g=1.4),
                Food(name="Apple", serving="1 medium", serving_size_g=182, kcal_per_100g=52, protein_per_100g=0.3, carbs_per_100g=14, fat_per_100g=0.2),
                Food(name="Banana", serving="1 medium", serving_size_g=118, kcal_per_100g=89, protein_per_100g=1.1, carbs_per_100g=23, fat_per_100g=0.3),
                Food(name="Greek Yogurt", serving="150g", serving_size_g=150, kcal_per_100g=59, protein_per_100g=10, carbs_per_100g=3.6, fat_per_100g=0.4),
                Food(name="Almonds", serving="28g", serving_size_g=28, kcal_per_100g=579, protein_per_100g=21, carbs_per_100g=22, fat_per_100g=50),
            ]
            session_db.add_all(default_foods)
        
        # Check if workouts exist
        if session_db.query(Workout).count() == 0:
            default_workouts = [
                Workout(name="Running", calories_per_hour=600, category="cardio", description="Moderate pace running"),
                Workout(name="Cycling", calories_per_hour=500, category="cardio", description="Moderate cycling"),
                Workout(name="Swimming", calories_per_hour=550, category="cardio", description="Moderate swimming"),
                Workout(name="Weight Training", calories_per_hour=400, category="strength", description="General weight lifting"),
                Workout(name="Yoga", calories_per_hour=250, category="flexibility", description="Hatha yoga"),
                Workout(name="HIIT", calories_per_hour=700, category="cardio", description="High intensity interval training"),
                Workout(name="Walking", calories_per_hour=250, category="cardio", description="Brisk walking"),
                Workout(name="Elliptical", calories_per_hour=450, category="cardio", description="Elliptical trainer"),
                Workout(name="Rowing", calories_per_hour=500, category="cardio", description="Rowing machine"),
                Workout(name="Jump Rope", calories_per_hour=700, category="cardio", description="Jumping rope"),
            ]
            session_db.add_all(default_workouts)
        
        session_db.commit()
        
    except Exception as e:
        print(f"Error initializing data: {e}")
        session_db.rollback()
    finally:
        session_db.close()

# Call initialization
with app.app_context():
    init_default_data()

if __name__ == "__main__":
    app.run(debug=True, host='127.0.0.1', port=5000)