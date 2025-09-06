from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from typing import List
from app.database import get_db
from app.models import AIConfig, User
from app.schemas import AIConfigUpdate, AIConfigResponse, AIConfigCreate, PaginatedResponse
from app.core.security import get_current_user, get_current_admin_user
from app.core.pagination import paginate
import logging

logger = logging.getLogger(__name__)
router = APIRouter()

@router.put("/{id}", response_model=dict)
async def update_ai_config(
    id: int,
    config_update: AIConfigUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Update AI configuration for the current user"""
    try:
        config = db.query(AIConfig).filter(AIConfig.id == id).first()
        if not config:
            config = AIConfig(user_id=current_user.id)
            db.add(config)
        
        # Update only provided fields
        for field, value in config_update.dict(exclude_unset=True).items():
            setattr(config, field, value)
        
        db.commit()
        
        return {"message": "AI configuration updated successfully"}
        
    except Exception as e:
        logger.error(f"Error updating AI config: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to update AI configuration"
        )

@router.post("/", response_model=dict)
async def create_ai_config(
    config_data: AIConfigCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    print(config_data)
    """Create new AI configuration"""
    try:
        # Check if config already exists
        config = AIConfig(
            user_id=current_user.id,
            **config_data.dict()
        )
        print(config,"-=--=")
        db.add(config)
        db.commit()
        db.refresh(config)
        
        return {
            "message": "AI configuration created successfully",
            "config_id": config.id
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error creating AI config: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to create AI configuration"
        )

@router.get("/list", response_model=PaginatedResponse[AIConfigResponse])
async def list_ai_configs(
    page: int = 1,
    size: int = 20,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """List AI configurations (user sees own, admin sees all)"""
    try:
        query = db.query(AIConfig)
        
        if not current_user.is_admin:
            query = query.filter(AIConfig.user_id == current_user.id)
        
        
        return paginate(query, page, size)
        
    except Exception as e:
        logger.error(f"Error listing AI configs: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to list AI configurations"
        )

@router.get("/{config_id}", response_model=AIConfigResponse)
async def get_ai_config_by_id(
    config_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Get specific AI configuration by ID"""
    try:
        config = db.query(AIConfig).filter(AIConfig.id == config_id).first()
        
        if not config:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="AI configuration not found"
            )
        
        # Check permissions
        if not current_user.is_admin and config.user_id != current_user.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access denied"
            )
        
        return config
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error fetching AI config: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to fetch AI configuration"
        )

@router.get("/user/ai", response_model=AIConfigResponse)
async def get_ai_config_by_user_id(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Get the first AI configuration for the current user"""
    try:
        config = (
            db.query(AIConfig)
            .filter(AIConfig.user_id == current_user.id)
            .order_by(AIConfig.id.asc())  # optional: ensures consistent first row
            .first()
        )

        if not config:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="AI configuration not found"
            )

        # Admins can access any config, but here it's filtered by current user anyway
        return config 

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error fetching AI config for user {current_user.id}: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to fetch AI configuration"
        )

@router.delete("/{config_id}")
async def delete_ai_config(
    config_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Delete AI configuration"""
    try:
        config = db.query(AIConfig).filter(AIConfig.id == config_id).first()
        
        if not config:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="AI configuration not found"
            )
        
        # Check permissions
        if not current_user.is_admin and config.user_id != current_user.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access denied"
            )
        
        db.delete(config)
        db.commit()
        
        return {
            "message": "AI configuration deleted successfully",
            "config_id": config_id
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error deleting AI config: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to delete AI configuration"
        )
