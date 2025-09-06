#!/usr/bin/env python3
"""
Script to create an admin user
"""
import sys
import os

# Add the parent directory to the path so we can import our app
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.database import SessionLocal
from app.models import User, AIConfig
from app.core.security import hash_password
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def create_admin_user(username: str, email: str, password: str, phone: str = "+1234567890"):
    """Create an admin user"""
    db = SessionLocal()
    try:
        # Check if user already exists
        existing_user = db.query(User).filter(
            (User.username == username) | (User.email == email)
        ).first()
        
        if existing_user:
            logger.error(f"User with username '{username}' or email '{email}' already exists")
            return False
        
        # Create admin user
        hashed_pwd = hash_password(password)
        admin_user = User(
            username=username,
            email=email,
            hashed_password=hashed_pwd,
            phone_number=phone,
            is_admin=True
        )
        
        db.add(admin_user)
        db.flush()
        
        # Create AI config
        ai_config = AIConfig(user_id=admin_user.id)
        db.add(ai_config)
        
        db.commit()
        
        logger.info(f"Admin user '{username}' created successfully!")
        return True
        
    except Exception as e:
        db.rollback()
        logger.error(f"Error creating admin user: {e}")
        return False
    finally:
        db.close()

def main():
    """Main function"""
    if len(sys.argv) == 1:
        # Defaults if no args passed
        username = "admin"
        email = "admin@gmail.com"
        password = "12345678"
    elif len(sys.argv) == 4:
        username = sys.argv[1]
        email = sys.argv[2]
        password = sys.argv[3]
    else:
        print("Usage: python create_admin_user.py <username> <email> <password>")
        sys.exit(1)
    
    success = create_admin_user(username, email, password)
    if not success:
        sys.exit(1)

if __name__ == "__main__":
    main()
