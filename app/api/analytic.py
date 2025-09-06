# app/api/analytics.py
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from sqlalchemy import func, desc, and_
from typing import Optional
from datetime import datetime, timedelta
import logging

from app.database import get_db
from app.models import User, CallSession, CallInteraction
from app.schemas import SystemAnalytics, CallAnalytics, UserAnalytics
from app.core.security import get_current_user, get_current_admin_user

logger = logging.getLogger(__name__)
router = APIRouter()

@router.get("/user-stats")
async def get_user_stats(
    days: int = 30,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Get analytics for current user"""
    try:
        end_date = datetime.utcnow()
        start_date = end_date - timedelta(days=days)
        
        # User's call statistics
        total_calls = db.query(CallSession).filter(
            CallSession.user_id == current_user.id
        ).count()
        
        recent_calls = db.query(CallSession).filter(
            and_(
                CallSession.user_id == current_user.id,
                CallSession.start_time >= start_date
            )
        ).count()
        
        successful_calls = db.query(CallSession).filter(
            and_(
                CallSession.user_id == current_user.id,
                CallSession.call_status == "completed"
            )
        ).count()
        
        # Average call duration
        avg_duration = db.query(func.avg(CallSession.total_duration)).filter(
            and_(
                CallSession.user_id == current_user.id,
                CallSession.total_duration.isnot(None)
            )
        ).scalar() or 0
        
        # Total interactions
        total_interactions = db.query(CallInteraction).join(CallSession).filter(
            CallSession.user_id == current_user.id
        ).count()
        
        return {
            "total_calls": total_calls,
            "recent_calls": recent_calls,
            "successful_calls": successful_calls,
            "success_rate": (successful_calls / total_calls * 100) if total_calls > 0 else 0,
            "average_duration": round(avg_duration, 2),
            "total_interactions": total_interactions,
            "period_days": days
        }
        
    except Exception as e:
        logger.error(f"Error fetching user stats: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to fetch user statistics"
        )

@router.get("/system-stats", response_model=SystemAnalytics)
async def get_system_stats(
    days: int = 30,
    current_admin: User = Depends(get_current_admin_user),
    db: Session = Depends(get_db)
):
    """Get system-wide analytics (admin only)"""
    try:
        end_date = datetime.utcnow()
        start_date = end_date - timedelta(days=days)
        
        # Call Analytics
        total_calls = db.query(CallSession).count()
        successful_calls = db.query(CallSession).filter(
            CallSession.call_status == "completed"
        ).count()
        failed_calls = db.query(CallSession).filter(
            CallSession.call_status.in_(["failed", "busy", "no-answer"])
        ).count()
        
        avg_duration = db.query(func.avg(CallSession.total_duration)).filter(
            CallSession.total_duration.isnot(None)
        ).scalar() or 0
        
        total_duration = db.query(func.sum(CallSession.total_duration)).filter(
            CallSession.total_duration.isnot(None)
        ).scalar() or 0
        
        # Calls by status
        calls_by_status = dict(
            db.query(CallSession.call_status, func.count(CallSession.id))
            .group_by(CallSession.call_status)
            .all()
        )
        
        # Daily calls for the period
        calls_by_day = []
        for i in range(days):
            day = start_date + timedelta(days=i)
            day_start = day.replace(hour=0, minute=0, second=0, microsecond=0)
            day_end = day_start + timedelta(days=1)
            
            daily_count = db.query(CallSession).filter(
                and_(
                    CallSession.start_time >= day_start,
                    CallSession.start_time < day_end
                )
            ).count()
            
            calls_by_day.append({
                "date": day.strftime("%Y-%m-%d"),
                "count": daily_count
            })
        
        call_analytics = CallAnalytics(
            total_calls=total_calls,
            successful_calls=successful_calls,
            failed_calls=failed_calls,
            average_duration=avg_duration,
            total_duration=total_duration,
            calls_by_status=calls_by_status,
            calls_by_day=calls_by_day
        )
        
        # User Analytics
        total_users = db.query(User).count()
        active_users = db.query(User).filter(User.is_active == True).count()
        
        month_start = datetime.utcnow().replace(day=1, hour=0, minute=0, second=0, microsecond=0)
        new_users_this_month = db.query(User).filter(
            User.created_at >= month_start
        ).count()
        
        users_with_calls = db.query(func.count(func.distinct(CallSession.user_id))).scalar() or 0
        
        user_analytics = UserAnalytics(
            total_users=total_users,
            active_users=active_users,
            new_users_this_month=new_users_this_month,
            users_with_calls=users_with_calls
        )
        
        return SystemAnalytics(
            call_analytics=call_analytics,
            user_analytics=user_analytics,
            uptime="System running", # You could implement actual uptime tracking
            last_updated=datetime.utcnow()
        )
        
    except Exception as e:
        logger.error(f"Error fetching system stats: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to fetch system statistics"
        )

@router.get("/call-trends")
async def get_call_trends(
    days: int = 7,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Get call trends for current user"""
    try:
        end_date = datetime.utcnow()
        start_date = end_date - timedelta(days=days)
        
        # Hourly distribution
        hourly_calls = []
        for hour in range(24):
            count = db.query(CallSession).filter(
                and_(
                    CallSession.user_id == current_user.id,
                    func.extract('hour', CallSession.start_time) == hour,
                    CallSession.start_time >= start_date
                )
            ).count()
            
            hourly_calls.append({
                "hour": f"{hour:02d}:00",
                "count": count
            })
        
        # Most active days
        daily_calls = []
        for i in range(days):
            day = start_date + timedelta(days=i)
            day_start = day.replace(hour=0, minute=0, second=0, microsecond=0)
            day_end = day_start + timedelta(days=1)
            
            daily_count = db.query(CallSession).filter(
                and_(
                    CallSession.user_id == current_user.id,
                    CallSession.start_time >= day_start,
                    CallSession.start_time < day_end
                )
            ).count()
            
            daily_calls.append({
                "date": day.strftime("%Y-%m-%d"),
                "day_name": day.strftime("%A"),
                "count": daily_count
            })
        
        return {
            "hourly_distribution": hourly_calls,
            "daily_distribution": daily_calls,
            "period_days": days
        }
        
    except Exception as e:
        logger.error(f"Error fetching call trends: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to fetch call trends"
        )