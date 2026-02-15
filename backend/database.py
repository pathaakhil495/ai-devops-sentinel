"""
Database Configuration
"""
from sqlalchemy import create_engine
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker
import os
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Get database URL from environment
DATABASE_URL = os.getenv("DATABASE_URL")

# Create engine with proper error handling
if not DATABASE_URL:
    raise ValueError("DATABASE_URL environment variable is not set")

# Add SSL mode for Supabase if not already present
if "sslmode" not in DATABASE_URL:
    if "?" in DATABASE_URL:
        DATABASE_URL += "&sslmode=require"
    else:
        DATABASE_URL += "?sslmode=require"

# Create engine
engine = create_engine(
    DATABASE_URL,
    pool_pre_ping=True,  # Enables connection health checks
    pool_size=5,         # Number of connections to maintain in pool
    max_overflow=10,      # Maximum overflow connections
    echo=True            # Log SQL queries (remove in production)
)

# Create session
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

# Base class for models
Base = declarative_base()

# Dependency to get database session
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()