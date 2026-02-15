from fastapi import FastAPI, Depends
from sqlalchemy.orm import Session
from datetime import datetime
from database import engine, get_db, Base
import models  # Import models so tables are created

app = FastAPI(
    title="AI DevOps Sentinel API",
    version="0.1.0"
)

# Create all database tables
Base.metadata.create_all(bind=engine)

@app.get("/")
def read_root():
    return {
        "message": "🚀 AI DevOps Sentinel API is running!",
        "status": "healthy",
        "database": "connected",
        "tables": "users table created",
        "timestamp": datetime.now().isoformat()
    }

@app.get("/users/count")
def count_users(db: Session = Depends(get_db)):
    """Count how many users in database"""
    count = db.query(models.User).count()
    return {
        "total_users": count,
        "message": f"You have {count} users in the database"
    }