from fastapi import APIRouter
from .auth import router as auth_router
from .calls import router as calls_router
from .ai_config import router as ai_config_router
from .admin import router as admin_router
from .analytic import router as analytic_router
from .api_config import router as api_config_router

api_router = APIRouter()

api_router.include_router(auth_router, prefix="/auth", tags=["authentication"])
api_router.include_router(calls_router, prefix="/calls", tags=["calls"])
api_router.include_router(ai_config_router, prefix="/ai-config", tags=["ai-config"])
api_router.include_router(admin_router, prefix="/admin", tags=["admin"])
api_router.include_router(analytic_router, prefix="/analytics", tags=["user"])
api_router.include_router(api_config_router, prefix="/api-configs", tags=["admin"])

