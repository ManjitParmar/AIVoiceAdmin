# app/api/health.py
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from sqlalchemy import text
from app.database import get_db
from app.services import TwilioService, AIVoiceAssistant
from app.config import settings
import logging

logger = logging.getLogger(__name__)
router = APIRouter()

@router.get("/health")
async def health_check():
    """Basic health check endpoint"""
    return {"status": "healthy", "service": "AI Voice Assistant API"}

@router.get("/health/detailed")
async def detailed_health_check(db: Session = Depends(get_db)):
    """Detailed health check with service dependencies"""
    health_status = {
        "status": "healthy",
        "services": {},
        "timestamp": None
    }
    
    # Check database connection
    try:
        db.execute(text("SELECT 1"))
        health_status["services"]["database"] = {"status": "healthy"}
    except Exception as e:
        logger.error(f"Database health check failed: {e}")
        health_status["services"]["database"] = {"status": "unhealthy", "error": str(e)}
        health_status["status"] = "unhealthy"
    
    # Check Twilio service
    try:
        twilio_service = TwilioService()
        health_status["services"]["twilio"] = {
            "status": "healthy" if twilio_service.is_available else "unavailable",
            "configured": twilio_service.is_available
        }
    except Exception as e:
        logger.error(f"Twilio health check failed: {e}")
        health_status["services"]["twilio"] = {"status": "unhealthy", "error": str(e)}
    
    # Check AI service
    try:
        ai_service = AIVoiceAssistant()
        health_status["services"]["ai"] = {
            "status": "healthy" if ai_service.is_available else "unavailable",
            "configured": ai_service.is_available
        }
    except Exception as e:
        logger.error(f"AI service health check failed: {e}")
        health_status["services"]["ai"] = {"status": "unhealthy", "error": str(e)}
    
    from datetime import datetime
    health_status["timestamp"] = datetime.utcnow().isoformat()
    
    return health_status

@router.get("/version")
async def get_version():
    """Get API version information"""
    return {
        "version": "1.0.0",
        "api_version": "v1",
        "name": "AI Voice Assistant API"
    }