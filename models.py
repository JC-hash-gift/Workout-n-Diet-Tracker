from datetime import datetime, date
from sqlalchemy import Column, Integer, String, Float, DateTime, Date, ForeignKey, JSON
from sqlalchemy.orm import declarative_base, relationship

Base = declarative_base()

class User(Base):
    __tablename__ = "users"
    
    id = Column(Integer, primary_key=True)
    name = Column(String(100), nullable=False)
    email = Column(String(100), unique=True, nullable=False)
    password_hash = Column(String(255), nullable=False)
    age = Column(Integer, nullable=False)
    sex = Column(String(10), nullable=False)
    weight_kg = Column(Float, nullable=False)
    height_cm = Column(Float, nullable=False)
    activity_level = Column(String(20), nullable=False)
    goal = Column(String(20), nullable=False)
    
    bmi = Column(Float)
    bmr = Column(Float)
    tdee = Column(Float)
    daily_calorie_goal = Column(Float)
    
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    daily_logs = relationship("DailyLog", back_populates="user", cascade="all, delete-orphan")

class Food(Base):
    __tablename__ = "foods"
    
    id = Column(Integer, primary_key=True)
    name = Column(String(100), nullable=False)
    serving = Column(String(50), nullable=False)
    serving_size_g = Column(Float, default=100)
    kcal_per_100g = Column(Float, nullable=False)
    protein_per_100g = Column(Float, default=0)
    carbs_per_100g = Column(Float, default=0)
    fat_per_100g = Column(Float, default=0)
    
    created_at = Column(DateTime, default=datetime.utcnow)
    
    entries = relationship("FoodEntry", back_populates="food")

class Workout(Base):
    __tablename__ = "workouts"
    
    id = Column(Integer, primary_key=True)
    name = Column(String(100), nullable=False)
    calories_per_hour = Column(Float, nullable=False)
    category = Column(String(50), default="other")
    description = Column(String(200))
    
    created_at = Column(DateTime, default=datetime.utcnow)

class DailyLog(Base):
    __tablename__ = "daily_logs"
    
    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    date = Column(Date, nullable=False, default=date.today)
    
    total_calories = Column(Float, default=0)
    total_protein = Column(Float, default=0)
    total_carbs = Column(Float, default=0)
    total_fat = Column(Float, default=0)
    total_calories_burned = Column(Float, default=0)
    
    workouts_data = Column(JSON, default=list)
    notes = Column(String(500))
    
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    user = relationship("User", back_populates="daily_logs")
    food_entries = relationship("FoodEntry", back_populates="daily_log", cascade="all, delete-orphan")

class FoodEntry(Base):
    __tablename__ = "food_entries"
    
    id = Column(Integer, primary_key=True)
    daily_log_id = Column(Integer, ForeignKey("daily_logs.id"), nullable=False)
    food_id = Column(Integer, ForeignKey("foods.id"), nullable=False)
    
    servings = Column(Float, default=1)
    serving_size_g = Column(Float)
    calories = Column(Float, nullable=False)
    protein = Column(Float, default=0)
    carbs = Column(Float, default=0)
    fat = Column(Float, default=0)
    
    meal_type = Column(String(20), default="other")
    added_at = Column(DateTime, default=datetime.utcnow)
    
    daily_log = relationship("DailyLog", back_populates="food_entries")
    food = relationship("Food", back_populates="entries")