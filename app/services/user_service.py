from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError
from app.models import User, AIConfig
from app.schemas import UserCreate
from app.core.security import hash_password
from app.core.exceptions import ValidationException
import logging

logger = logging.getLogger(__name__)

class UserService:
    @staticmethod
    def create_user(db: Session, user_data: UserCreate) -> User:
        """Create a new user with default AI config"""
        try:
            # Check if username or email already exists
            existing_user = db.query(User).filter(
                (User.username == user_data.username) | (User.email == user_data.email)
            ).first()
            
            if existing_user:
                if existing_user.username == user_data.username:
                    raise ValidationException("Username already exists")
                else:
                    raise ValidationException("Email already exists")
            
            # Create new user
            hashed_pwd = hash_password(user_data.password)
            db_user = User(
                username=user_data.username,
                email=user_data.email,
                hashed_password=hashed_pwd,
                phone_number=user_data.phone_number
            )
            
            db.add(db_user)
            db.flush()  # Get the user ID without committing
            
            # Create default AI config
            ai_config = AIConfig(user_id=db_user.id)
            db.add(ai_config)
            
            db.commit()
            db.refresh(db_user)
            
            logger.info(f"Created new user: {user_data.username}")
            return db_user
            
        except IntegrityError as e:
            db.rollback()
            logger.error(f"Database integrity error creating user: {e}")
            raise ValidationException("User creation failed due to data constraints")
        except Exception as e:
            db.rollback()
            logger.error(f"Error creating user: {e}")
            raise
    
    @staticmethod
    def get_user_by_username(db: Session, username: str) -> User:
        """Get user by username"""
        return db.query(User).filter(User.username == username, User.is_active == True).first()
    
    @staticmethod
    def get_user_by_email(db: Session, email: str) -> User:
        """Get user by email"""
        return db.query(User).filter(User.email == email, User.is_active == True).first()
