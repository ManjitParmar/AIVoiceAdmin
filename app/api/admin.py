from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from typing import List
from app.database import get_db
from app.models import User, CallSession, AIConfig
from app.schemas import UserResponse, CallSessionResponse, PaginatedResponse, UserUpdate
from app.core.security import get_current_admin_user
from app.core.pagination import paginate
import logging
from datetime import datetime
from app.api.calls import active_conversations, handle_call_end
from app.services import TwilioService, UserService
from app.schemas import UserCreate
from sqlalchemy import func

logger = logging.getLogger(__name__)
router = APIRouter()

@router.get("/users", response_model=PaginatedResponse[UserResponse])
async def get_all_users(
    page: int = 1,
    size: int = 20,
    current_admin: User = Depends(get_current_admin_user),
    db: Session = Depends(get_db)
):
    """Get all users (admin only)"""
    try:
        query = db.query(User).order_by(User.created_at.desc())
        return paginate(query, page, size)
        
    except Exception as e:
        logger.error(f"Error fetching users: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to fetch users"
        )

@router.get("/call-sessions", response_model=PaginatedResponse[CallSessionResponse])
async def get_all_call_sessions(
    page: int = 1,
    size: int = 20,
    current_admin: User = Depends(get_current_admin_user),
    db: Session = Depends(get_db)
):
    """Get all call sessions (admin only)"""
    try:
        query = db.query(CallSession).order_by(CallSession.start_time.desc())
        return paginate(query, page, size)
        
    except Exception as e:
        logger.error(f"Error fetching call sessions: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to fetch call sessions"
        )

@router.post("/create-demo-data")
async def create_demo_data(
    current_admin: User = Depends(get_current_admin_user),
    db: Session = Depends(get_db)
):
    """Create demo data for testing (admin only)"""
    try:
        # Check if demo user already exists
        demo_user = db.query(User).filter(User.username == "demo").first()
        if demo_user:
            return {
                "message": "Demo data already exists",
                "username": "demo",
                "password": "demo123"
            }
        
        # Create demo user
        demo_data = UserCreate(
            username="demo",
            email="demo@example.com",
            password="demo123",
            phone_number="+1234567890"
        )
        
        demo_user = UserService.create_user(db, demo_data)
        
        # Update AI config for demo user
        ai_config = db.query(AIConfig).filter(AIConfig.user_id == demo_user.id).first()
        if ai_config:
            ai_config.ai_personality = "You are a professional customer service assistant for a tech company. Be helpful, friendly, and solution-oriented. Keep responses concise but informative."
            db.commit()
        
        return {
            "message": "Demo data created successfully",
            "username": "demo",
            "password": "demo123"
        }
        
    except Exception as e:
        logger.error(f"Error creating demo data: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to create demo data"
        )

@router.patch("/users/{user_id}/activate")
async def activate_user(
    user_id: int,
    current_admin: User = Depends(get_current_admin_user),
    db: Session = Depends(get_db)
):
    """Activate a user account (admin only)"""
    try:
        user = db.query(User).filter(User.id == user_id).first()
        if not user:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="User not found"
            )
        
        user.is_active = True
        db.commit()
        
        return {
            "message": f"User {user.username} activated successfully",
            "user_id": user_id,
            "is_active": True
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error activating user: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to activate user"
        )

@router.patch("/users/{user_id}/deactivate")
async def deactivate_user(
    user_id: int,
    current_admin: User = Depends(get_current_admin_user),
    db: Session = Depends(get_db)
):
    """Deactivate a user account (admin only)"""
    try:
        user = db.query(User).filter(User.id == user_id).first()
        if not user:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="User not found"
            )
        
        if user.is_admin:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Cannot deactivate admin users"
            )
        
        user.is_active = False
        db.commit()
        
        return {
            "message": f"User {user.username} deactivated successfully",
            "user_id": user_id,
            "is_active": False
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error deactivating user: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to deactivate user"
        )

@router.get("/ai-configs", response_model=PaginatedResponse[dict])
async def get_all_ai_configs(
    page: int = 1,
    size: int = 20,
    current_admin: User = Depends(get_current_admin_user),
    db: Session = Depends(get_db)
):
    """Get all AI configurations (admin only)"""
    try:
        query = db.query(AIConfig).join(User).order_by(User.username)
        result = paginate(query, page, size)
        
        # Enhance with user information
        enhanced_items = []
        for config in result.items:
            user = db.query(User).filter(User.id == config.user_id).first()
            enhanced_items.append({
                "id": config.id,
                "user_id": config.user_id,
                "username": user.username if user else "Unknown",
                "ai_personality": config.ai_personality,
                "voice_type": config.voice_type,
                "response_language": config.response_language,
                "greeting_message": config.greeting_message,
                "max_conversation_turns": config.max_conversation_turns,
                "created_at": config.created_at,
                "updated_at": config.updated_at
            })
        
        result.items = enhanced_items
        return result
        
    except Exception as e:
        logger.error(f"Error fetching AI configs: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to fetch AI configurations"
        )

@router.get("/active-calls", response_model=PaginatedResponse[dict])
async def get_active_calls(
    current_admin: User = Depends(get_current_admin_user),
    db: Session = Depends(get_db)
):
    try:
        active_calls = []
        for call_sid, conversation in active_conversations.items():
            session = db.query(CallSession).filter(CallSession.id == conversation['session_id']).first()
            if session:
                user = db.query(User).filter(User.id == session.user_id).first()
                active_calls.append({
                    "call_sid": call_sid,
                    "session_id": session.id,
                    "user_id": session.user_id,
                    "username": user.username if user else "Unknown",
                    "caller_number": session.caller_number,
                    "start_time": conversation['start_time'].isoformat(),
                    "turn_count": conversation['turn_count'],
                    "duration_minutes": (datetime.utcnow() - conversation['start_time']).total_seconds() / 60,
                    "status": session.call_status
                })
        
        # Return valid PaginatedResponse
        return PaginatedResponse[dict](
            items=active_calls,
            total=len(active_calls),
            page=1,
            size=len(active_calls),
            pages=1,
            has_next=False,
            has_prev=False
        )
        
    except Exception as e:
        logger.error(f"Error fetching active calls: {e}")
        print(e)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to fetch active calls"
        )

@router.post("/terminate-call/{call_sid}")
async def terminate_call(
    call_sid: str,
    current_admin: User = Depends(get_current_admin_user),
    db: Session = Depends(get_db)
):
    """Terminate an active call (admin only)"""
    try:
        twilio_service = TwilioService()
        
        # Terminate call via Twilio
        success = twilio_service.terminate_call(call_sid)
        
        if success:
            # Clean up local conversation
            await handle_call_end(call_sid, "admin_terminated", db)
            
            return {
                "message": "Call terminated successfully",
                "call_sid": call_sid,
                "terminated_by": "admin"
            }
        else:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Failed to terminate call"
            )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error terminating call: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to terminate call"
        )

@router.get("/statistics")
async def get_system_statistics(
    current_admin: User = Depends(get_current_admin_user),
    db: Session = Depends(get_db)
):
    """Get system statistics (admin only)"""
    try:
        # User statistics
        total_users = db.query(User).count()
        active_users = db.query(User).filter(User.is_active == True).count()
        admin_users = db.query(User).filter(User.is_admin == True).count()
        
        # Call statistics
        total_calls = db.query(CallSession).count()
        today = datetime.utcnow().date()
        calls_today = db.query(CallSession).filter(
            func.date(CallSession.start_time) == today
        ).count()
        
        # Active calls
        active_calls_count = len(active_conversations)
        
        # Average call duration
        avg_duration = db.query(func.avg(CallSession.total_duration)).filter(
            CallSession.total_duration.isnot(None)
        ).scalar() or 0
        
        return {
            "users": {
                "total": total_users,
                "active": active_users,
                "inactive": total_users - active_users,
                "admins": admin_users
            },
            "calls": {
                "total": total_calls,
                "today": calls_today,
                "active": active_calls_count,
                "avg_duration_seconds": round(avg_duration, 2)
            },
            "system": {
                "uptime": "Available via health check",
                "timestamp": datetime.utcnow().isoformat()
            }
        }
        
    except Exception as e:
        logger.error(f"Error fetching statistics: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to fetch system statistics"
        )
