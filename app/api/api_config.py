from fastapi import APIRouter, Depends, Query, status, HTTPException
from sqlalchemy.orm import Session
from typing import Optional

from app.database import get_db
from app.core.api_config import ApiConfigController
from app.schemas.api_config import (
    ApiConfigCreate, 
    ApiConfigUpdate, 
    ApiConfigResponse, 
    ApiConfigListResponse
)
import logging

logger = logging.getLogger(__name__)
router = APIRouter()

@router.post("/", response_model=ApiConfigResponse, status_code=status.HTTP_201_CREATED)
async def create_api_config(
    config_data: ApiConfigCreate,
    db: Session = Depends(get_db)
):
    """Create a new API configuration"""
    try:
        config = ApiConfigController.create_config(db, config_data)
        return ApiConfigResponse.model_validate(config)
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Unexpected error creating API config: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to create API configuration"
        )

@router.get("/", response_model=ApiConfigListResponse)
async def get_api_configs(
    skip: int = Query(0, ge=0, description="Number of records to skip"),
    limit: int = Query(100, ge=1, le=1000, description="Number of records to return"),
    service_filter: Optional[str] = Query(None, description="Filter by service name, display name, or service type"),
    active_only: bool = Query(False, description="Return only active configurations"),
    db: Session = Depends(get_db)
):
    """Get list of API configurations with filtering and pagination"""
    try:
        configs, total = ApiConfigController.get_configs(
            db, skip=skip, limit=limit, 
            service_filter=service_filter, 
            active_only=active_only
        )
        
        return ApiConfigListResponse(
            configs=[ApiConfigResponse.model_validate(config) for config in configs],
            total=total,
            page=(skip // limit) + 1,
            per_page=limit
        )
    except Exception as e:
        logger.error(f"Error fetching API configs: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to fetch API configurations"
        )

@router.get("/{config_id}", response_model=ApiConfigResponse)
async def get_api_config(
    config_id: int,
    db: Session = Depends(get_db)
):
    """Get API configuration by ID"""
    config = ApiConfigController.get_config(db, config_id)
    return ApiConfigResponse.model_validate(config)

@router.get("/service/{service_name}", response_model=ApiConfigResponse)
async def get_api_config_by_service(
    service_name: str,
    db: Session = Depends(get_db)
):
    """Get API configuration by service name"""
    config = ApiConfigController.get_config_by_service(db, service_name)
    if not config:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Configuration for service '{service_name}' not found"
        )
    return ApiConfigResponse.model_validate(config)

@router.put("/{config_id}", response_model=ApiConfigResponse)
async def update_api_config(
    config_id: int,
    config_data: ApiConfigUpdate,
    db: Session = Depends(get_db)
):
    """Update API configuration"""
    config = ApiConfigController.update_config(db, config_id, config_data)
    return ApiConfigResponse.model_validate(config)

@router.delete("/{config_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_api_config(
    config_id: int,
    db: Session = Depends(get_db)
):
    """Delete API configuration"""
    ApiConfigController.delete_config(db, config_id)
    return 

@router.post("/{config_id}/test")
async def test_api_config(
    config_id: int,
    db: Session = Depends(get_db)
):
    """Test API configuration connectivity"""
    try:
        result = ApiConfigController.test_config(db, config_id)
        return result
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error testing API config: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to test API configuration"
        )

@router.post("/{config_id}/toggle", response_model=ApiConfigResponse)
async def toggle_api_config(
    config_id: int,
    db: Session = Depends(get_db)
):
    """Toggle API configuration active status"""
    try:
        config = ApiConfigController.get_config(db, config_id)
        update_data = ApiConfigUpdate(is_active=not config.is_active)
        updated_config = ApiConfigController.update_config(db, config_id, update_data)
        return ApiConfigResponse.model_validate(updated_config)
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error toggling API config: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to toggle API configuration"
        )

@router.get("/services/templates")
async def get_service_templates():
    """Get available service templates with default configurations"""
    templates = {
        "openai": {
            "service_type": "OpenAI API",
            "base_url": "https://api.openai.com/v1",
            "rate_limit_per_minute": 60,
            "timeout_seconds": 30,
            "openai_model": "gpt-3.5-turbo",
            "required_fields": ["api_key"],
            "optional_fields": ["openai_organization_id", "openai_model"]
        },
        "twilio": {
            "service_type": "Twilio API",
            "base_url": "https://api.twilio.com",
            "rate_limit_per_minute": 100,
            "timeout_seconds": 30,
            "required_fields": ["twilio_account_sid", "twilio_auth_token"],
            "optional_fields": ["twilio_phone_number", "webhook_url"]
        },
        "anthropic": {
            "service_type": "Anthropic Claude API",
            "base_url": "https://api.anthropic.com",
            "rate_limit_per_minute": 50,
            "timeout_seconds": 30,
            "anthropic_model": "claude-3-sonnet-20240229",
            "anthropic_max_tokens": 4096,
            "required_fields": ["api_key"],
            "optional_fields": ["anthropic_model", "anthropic_max_tokens"]
        },
        "stripe": {
            "service_type": "Stripe API",
            "base_url": "https://api.stripe.com",
            "rate_limit_per_minute": 100,
            "timeout_seconds": 30,
            "required_fields": ["api_key"],
            "optional_fields": ["stripe_publishable_key", "stripe_webhook_secret", "webhook_url"]
        },
    }
    return templates

@router.get("/{config_id}/decrypt/{field_name}")
async def get_decrypted_field(
    config_id: int,
    field_name: str,
    db: Session = Depends(get_db)
):
    """Get decrypted sensitive field (use with caution - implement proper auth)"""
    # This endpoint should have proper authentication and authorization
    # Only include this if you need to retrieve decrypted values
    
    config = ApiConfigController.get_config(db, config_id)
    
    sensitive_fields = {
        'api_key', 'api_secret', 'twilio_auth_token', 'stripe_webhook_secret'
    }
    
    if field_name not in sensitive_fields:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Field '{field_name}' is not a sensitive field"
        )
    
    if not hasattr(config, field_name):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Field '{field_name}' does not exist"
        )
    
    encrypted_value = getattr(config, field_name)
    if not encrypted_value:
        return {"field": field_name, "value": None}
    
    # Implement decryption here
    decrypted_value = encrypted_value  # Replace with actual decryption
    
    return {"field": field_name, "value": decrypted_value}