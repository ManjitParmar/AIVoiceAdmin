from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from app.database import get_db
from app.schemas import UserCreate, UserLogin, UserResponse,UserUpdate
from app.services import UserService
from app.core.security import verify_password, create_access_token
from app.core.exceptions import ValidationException, AuthenticationException
import logging
from app.core.security import get_current_user
from app.models import User
from app.core.security import hash_password
logger = logging.getLogger(__name__)
router = APIRouter()

@router.post("/register", response_model=dict)
async def register(user_data: UserCreate, db: Session = Depends(get_db)):
    """Register a new user"""
    try:
        user = UserService.create_user(db, user_data)
        return {
            "message": "User created successfully",
            "user_id": user.id
        }
    except ValidationException as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    except Exception as e:
        logger.error(f"Registration error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Registration failed"
        )

@router.post("/login")
async def login(user_data: UserLogin, db: Session = Depends(get_db)):
    """Authenticate user and return access token"""
    try:
        user = UserService.get_user_by_username(db, user_data.username)
        
        if not user or not verify_password(user_data.password, user.hashed_password):
            raise AuthenticationException("Invalid credentials")
        
        access_token = create_access_token(data={"sub": user.username})
        
        return {
            "access_token": access_token,
            "token_type": "bearer",
            "user_id": user.id,
            "is_admin": user.is_admin
        }
    except AuthenticationException as e:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=str(e))
    except Exception as e:
        logger.error(f"Login error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Login failed"
        )

@router.get("/me", response_model=UserResponse)
async def get_current_user_info(current_user = Depends(get_current_user)):
    """Get current user information"""
    return current_user


@router.put("/profile", response_model=dict)
async def update_user_profile(
    user_update: UserUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Update current user profile"""
    try:
        # Check if email is being updated and is unique
        if user_update.email and user_update.email != current_user.email:
            existing_user = db.query(User).filter(
                User.email == user_update.email,
                User.id != current_user.id
            ).first()
            if existing_user:
                raise ValidationException("Email already exists")
        
        # Update only provided fields
        for field, value in user_update.dict(exclude_unset=True, exclude={"password"}).items():
            if hasattr(current_user, field):
                setattr(current_user, field, value)
        
        # Handle password update separately
        if user_update.password:
            current_user.hashed_password = hash_password(user_update.password)
        
        db.commit()
        
        return {"message": "Profile updated successfully"}
        
    except ValidationException as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    except Exception as e:
        logger.error(f"Error updating user profile: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to update profile"
        )

@router.delete("/profile")
async def deactivate_user_account(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Deactivate current user account"""
    try:
        current_user.is_active = False
        db.commit()
        
        return {"message": "Account deactivated successfully"}
        
    except Exception as e:
        logger.error(f"Error deactivating user account: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to deactivate account"
        )