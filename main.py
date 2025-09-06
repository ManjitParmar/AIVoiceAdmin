import logging
import uvicorn
from datetime import datetime
import pytz
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.config import settings
from app.database import create_tables
from app.api import api_router

# Configure Indian timezone
IST = pytz.timezone('Asia/Kolkata')

# Configure logging with Indian timezone
class ISTFormatter(logging.Formatter):
    def converter(self, timestamp):
        dt = datetime.fromtimestamp(timestamp, tz=IST)
        return dt.timetuple()

# Set up logging with IST
formatter = ISTFormatter("%(asctime)s - %(name)s - %(levelname)s - %(message)s")
handler = logging.StreamHandler()
handler.setFormatter(formatter)

logging.basicConfig(
    level=logging.INFO if not settings.debug else logging.DEBUG,
    handlers=[handler],
    force=True
)

logger = logging.getLogger(__name__)

# Create FastAPI app
app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    debug=settings.debug
)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Configure this properly for production
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include API routes
app.include_router(api_router, prefix="/api/v1")

def get_ist_time():
    """Get current time in Indian Standard Time"""
    return datetime.now(IST)

def get_ist_timestamp():
    """Get current timestamp in IST format"""
    return get_ist_time().isoformat()

@app.on_event("startup")
async def startup_event():
    """Initialize database and services on startup"""
    try:
        create_tables()
        logger.info(f"Application startup completed successfully at {get_ist_timestamp()}")
    except Exception as e:
        logger.error(f"Startup error at {get_ist_timestamp()}: {e}")
        raise

@app.exception_handler(HTTPException)
async def http_exception_handler(request, exc):
    """Global HTTP exception handler"""
    logger.error(f"HTTP Exception at {get_ist_timestamp()}: {exc.detail}")
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "detail": exc.detail, 
            "status_code": exc.status_code,
            "timestamp": get_ist_timestamp()
        }
    )

@app.exception_handler(Exception)
async def general_exception_handler(request, exc):
    """Global exception handler for unhandled exceptions"""
    logger.error(f"Unhandled exception at {get_ist_timestamp()}: {exc}")
    return JSONResponse(
        status_code=500,
        content={
            "detail": "Internal server error", 
            "status_code": 500,
            "timestamp": get_ist_timestamp()
        }
    )

@app.get("/")
async def root():
    """Root endpoint with service status"""
    # Check service availability
    from app.services import AIVoiceAssistant, TwilioService
    
    ai_service = AIVoiceAssistant()
    twilio_service = TwilioService()
    
    return {
        "message": f"Enhanced {settings.app_name}",
        "status": "running",
        "version": settings.app_version,
        "server_time": get_ist_timestamp(),
        "timezone": "Asia/Kolkata (IST)",
        "features": {
            "openai": ai_service.is_available,
            "twilio": twilio_service.is_available,
            "real_time_conversations": True,
            "pagination": True,
            "error_handling": True
        },
        "endpoints": {
            "auth": "/api/v1/auth",
            "calls": "/api/v1/calls",
            "ai_config": "/api/v1/ai-config",
            "admin": "/api/v1/admin"
        }
    }

@app.get("/health")
async def health_check():
    """Health check endpoint"""
    return {
        "status": "healthy", 
        "timestamp": get_ist_timestamp(),
        "timezone": "Asia/Kolkata (IST)",
        "server_uptime": get_ist_time().strftime("%Y-%m-%d %H:%M:%S %Z")
    }

@app.get("/time")
async def get_current_time():
    """Get current server time in various formats"""
    now = get_ist_time()
    return {
        "current_time": {
            "iso_format": now.isoformat(),
            "formatted": now.strftime("%Y-%m-%d %H:%M:%S %Z"),
            "date": now.strftime("%Y-%m-%d"),
            "time": now.strftime("%H:%M:%S"),
            "timezone": "Asia/Kolkata (IST)",
            "utc_offset": "+05:30"
        }
    }

if __name__ == "__main__":
    logger.info(f"Starting server at {get_ist_timestamp()}")
    uvicorn.run(
        "main:app",
        host="0.0.0.0",
        port=8082,
        reload=settings.debug,
        log_level="info"
    )