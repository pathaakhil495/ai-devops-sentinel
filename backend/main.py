"""
AI DevOps Sentinel Platform - Backend API
"""
from fastapi import FastAPI, Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy.orm import Session
from datetime import datetime, timedelta
import traceback
import logging

# Set up logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

from database import engine, get_db, Base
import models
import schemas
from security import hash_password, verify_password, create_access_token, decode_token

# Create database tables
logger.info("Creating database tables...")
try:
    Base.metadata.create_all(bind=engine)
    logger.info("✅ Database tables created successfully!")
except Exception as e:
    logger.error(f"❌ Error creating tables: {e}")

# Initialize FastAPI
app = FastAPI(
    title="AI DevOps Sentinel API",
    description="AI-powered error monitoring platform",
    version="0.1.0"
)

# Security scheme for protected endpoints
security = HTTPBearer()


# ============================================
# HELPER FUNCTIONS
# ============================================

def get_user_by_email(db: Session, email: str):
    """Get user from database by email"""
    return db.query(models.User).filter(models.User.email == email).first()


def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(security),
    db: Session = Depends(get_db)
):
    """Get current authenticated user from JWT token"""
    token = credentials.credentials
    payload = decode_token(token)
    
    if payload is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authentication credentials"
        )
    
    email = payload.get("sub")
    if email is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token payload"
        )
    
    user = get_user_by_email(db, email)
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User not found"
        )
    
    return user


# ============================================
# PUBLIC ENDPOINTS
# ============================================

@app.get("/")
def read_root():
    """Health check endpoint"""
    # Test database connection
    db_status = "unknown"
    try:
        db = next(get_db())
        db.execute("SELECT 1")
        db_status = "connected"
        db.close()
    except:
        db_status = "disconnected"
    
    return {
        "message": "🚀 AI DevOps Sentinel API",
        "status": "running",
        "database": db_status,
        "version": "0.1.0",
        "timestamp": datetime.now().isoformat()
    }


@app.post("/register", response_model=schemas.UserResponse, status_code=status.HTTP_201_CREATED)
def register_user(user: schemas.UserCreate, db: Session = Depends(get_db)):
    """
    Register a new user
    
    - **email**: Valid email address
    - **password**: Minimum 8 characters
    - **full_name**: Optional full name
    """
    try:
        logger.info(f"📝 Attempting to register user: {user.email}")
        
        # Check if user already exists
        existing_user = get_user_by_email(db, user.email)
        if existing_user:
            logger.warning(f"❌ User already exists: {user.email}")
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Email already registered"
            )
        
        # Hash password
        logger.info("🔐 Hashing password...")
        try:
            hashed_password = hash_password(user.password)
            logger.info("✅ Password hashed successfully")
        except Exception as e:
            logger.error(f"Password hashing error: {str(e)}")
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"Password hashing failed: {str(e)}"
            )
        
        # Create new user
        logger.info("👤 Creating user in database...")
        db_user = models.User(
            email=user.email,
            password_hash=hashed_password,
            full_name=user.full_name
        )
        
        db.add(db_user)
        db.commit()
        db.refresh(db_user)
        logger.info(f"✅ User created successfully with ID: {db_user.id}")
        
        return db_user
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"❌ ERROR in registration: {str(e)}")
        logger.error(traceback.format_exc())
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Registration failed: {str(e)}"
        )


@app.post("/login", response_model=schemas.Token)
def login(user_credentials: schemas.UserLogin, db: Session = Depends(get_db)):
    """
    Login with email and password
    
    Returns JWT access token
    """
    try:
        logger.info(f"🔑 Login attempt for: {user_credentials.email}")
        
        # Find user
        user = get_user_by_email(db, user_credentials.email)
        
        if not user:
            logger.warning(f"❌ User not found: {user_credentials.email}")
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid email or password"
            )
        
        # Verify password
        logger.info("🔐 Verifying password...")
        try:
            if not verify_password(user_credentials.password, user.password_hash):
                logger.warning("❌ Invalid password")
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="Invalid email or password"
                )
        except Exception as e:
            logger.error(f"Password verification error: {str(e)}")
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"Password verification failed: {str(e)}"
            )
        
        # Check if user is active
        if not user.is_active:
            logger.warning("❌ Account is inactive")
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Account is inactive"
            )
        
        # Create access token
        logger.info("🎟️ Creating access token...")
        access_token = create_access_token(
            data={"sub": user.email},
            expires_delta=timedelta(minutes=60)
        )
        
        # Update last login
        user.last_login = datetime.now()
        db.commit()
        logger.info(f"✅ Login successful for: {user.email}")
        
        return {
            "access_token": access_token,
            "token_type": "bearer"
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"❌ Login error: {str(e)}")
        logger.error(traceback.format_exc())
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Login failed: {str(e)}"
        )


# ============================================
# PROTECTED ENDPOINTS
# ============================================

@app.get("/me", response_model=schemas.UserResponse)
def get_current_user_info(current_user: models.User = Depends(get_current_user)):
    """
    Get current authenticated user information
    
    Requires valid JWT token in Authorization header
    """
    return current_user


@app.get("/users/count")
def count_users(db: Session = Depends(get_db)):
    """Count total users"""
    try:
        count = db.query(models.User).count()
        return {
            "total_users": count
        }
    except Exception as e:
        logger.error(f"❌ Error counting users: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to count users: {str(e)}"
        )


@app.get("/debug/users")
def debug_list_users(db: Session = Depends(get_db)):
    """Debug endpoint to list all users (remove in production)"""
    try:
        users = db.query(models.User).all()
        return {
            "total": len(users),
            "users": [
                {
                    "id": str(u.id),
                    "email": u.email,
                    "full_name": u.full_name,
                    "is_active": u.is_active,
                    "created_at": u.created_at.isoformat() if u.created_at else None,
                    "last_login": u.last_login.isoformat() if u.last_login else None
                }
                for u in users
            ]
        }
    except Exception as e:
        return {"error": str(e)}