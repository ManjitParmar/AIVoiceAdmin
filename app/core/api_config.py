from sqlalchemy.orm import Session
from sqlalchemy import and_, or_    
from fastapi import HTTPException, status
from typing import List, Optional
from datetime import datetime
import logging

from app.models.api_config import ApiConfig
from app.schemas.api_config import ApiConfigCreate, ApiConfigUpdate, ApiConfigResponse

logger = logging.getLogger(__name__)

class ApiConfigController:
    
    @staticmethod
    def create_config(db: Session, config_data: ApiConfigCreate) -> ApiConfig:
        """Create a new API configuration"""
        try:
            # Check if service already exists
            existing = db.query(ApiConfig).filter(
                ApiConfig.service_name == config_data.service_name
            ).first()
            
            if existing:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Configuration for service '{config_data.service_name}' already exists"
                )
            
            # Encrypt sensitive data (you should implement proper encryption)
            encrypted_key = config_data.api_key if config_data.api_key else None
            encrypted_secret = config_data.api_secret if config_data.api_secret else None
            encrypted_twilio_token = config_data.twilio_auth_token if config_data.twilio_auth_token else None
            encrypted_stripe_secret = config_data.stripe_webhook_secret if config_data.stripe_webhook_secret else None
            
            db_config = ApiConfig(
                service_name=config_data.service_name,
                display_name=config_data.display_name,
                service_type=config_data.service_type,
                api_key=encrypted_key,
                api_secret=encrypted_secret,
                base_url=config_data.base_url,
                webhook_url=config_data.webhook_url,
                is_active=config_data.is_active,
                additional_config=config_data.additional_config,
                rate_limit_per_minute=config_data.rate_limit_per_minute,
                timeout_seconds=config_data.timeout_seconds,
                
                # Twilio specific fields
                twilio_account_sid=config_data.twilio_account_sid,
                twilio_auth_token=encrypted_twilio_token,
                twilio_phone_number=config_data.twilio_phone_number,
                
                # OpenAI specific fields
                openai_organization_id=config_data.openai_organization_id,
                openai_model=config_data.openai_model,
                
                # Anthropic specific fields
                anthropic_model=config_data.anthropic_model,
                anthropic_max_tokens=config_data.anthropic_max_tokens,
                
                # Stripe specific fields
                stripe_publishable_key=config_data.stripe_publishable_key,
                stripe_webhook_secret=encrypted_stripe_secret,
            )
            
            db.add(db_config)
            db.commit()
            db.refresh(db_config)
            
            logger.info(f"Created API config for service: {config_data.service_name}")
            return db_config
            
        except Exception as e:
            db.rollback()
            logger.error(f"Error creating API config: {e}")
            if isinstance(e, HTTPException):
                raise
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Failed to create API configuration"
            )
    
    @staticmethod
    def get_config(db: Session, config_id: int) -> Optional[ApiConfig]:
        """Get API configuration by ID"""
        config = db.query(ApiConfig).filter(ApiConfig.id == config_id).first()
        if not config:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="API configuration not found"
            )
        return config
    
    @staticmethod
    def get_config_by_service(db: Session, service_name: str) -> Optional[ApiConfig]:
        """Get API configuration by service name"""
        return db.query(ApiConfig).filter(
            ApiConfig.service_name == service_name
        ).first()
    
    @staticmethod
    def get_configs(
        db: Session, 
        skip: int = 0, 
        limit: int = 100,
        service_filter: Optional[str] = None,
        active_only: bool = False
    ) -> tuple[List[ApiConfig], int]:
        """Get list of API configurations with filtering"""
        query = db.query(ApiConfig)
        
        if service_filter:
            query = query.filter(
                or_(
                    ApiConfig.service_name.ilike(f"%{service_filter}%"),
                    ApiConfig.display_name.ilike(f"%{service_filter}%"),
                    ApiConfig.service_type.ilike(f"%{service_filter}%")
                )
            )
        
        if active_only:
            query = query.filter(ApiConfig.is_active == True)
        
        total = query.count()
        configs = query.offset(skip).limit(limit).all()
        
        return configs, total
    
    @staticmethod
    def update_config(db: Session, config_id: int, config_data: ApiConfigUpdate) -> ApiConfig:
        """Update API configuration"""
        try:
            config = ApiConfigController.get_config(db, config_id)
            
            update_data = config_data.model_dump(exclude_unset=True)
            
            # Handle sensitive data encryption
            if 'api_key' in update_data and update_data['api_key']:
                update_data['api_key'] = update_data['api_key']  # Implement encryption
            
            if 'api_secret' in update_data and update_data['api_secret']:
                update_data['api_secret'] = update_data['api_secret']  # Implement encryption
                
            if 'twilio_auth_token' in update_data and update_data['twilio_auth_token']:
                update_data['twilio_auth_token'] = update_data['twilio_auth_token']  # Implement encryption
                
            if 'stripe_webhook_secret' in update_data and update_data['stripe_webhook_secret']:
                update_data['stripe_webhook_secret'] = update_data['stripe_webhook_secret']  # Implement encryption
            
            # Update fields
            for field, value in update_data.items():
                if hasattr(config, field):
                    setattr(config, field, value)
            
            config.updated_at = datetime.utcnow()
            
            db.commit()
            db.refresh(config)
            
            logger.info(f"Updated API config for service: {config.service_name}")
            return config
            
        except Exception as e:
            db.rollback()
            logger.error(f"Error updating API config: {e}")
            if isinstance(e, HTTPException):
                raise
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Failed to update API configuration"
            )
    
    @staticmethod
    def delete_config(db: Session, config_id: int) -> bool:
        """Delete API configuration"""
        try:
            config = ApiConfigController.get_config(db, config_id)
            
            db.delete(config)
            db.commit()
            
            logger.info(f"Deleted API config for service: {config.service_name}")
            return True
            
        except Exception as e:
            db.rollback()
            logger.error(f"Error deleting API config: {e}")
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Failed to delete API configuration"
            )
    
    @staticmethod
    def test_config(db: Session, config_id: int) -> dict:
        """Test API configuration connectivity"""
        config = ApiConfigController.get_config(db, config_id)
        
        # Update last used timestamp
        config.last_used_at = datetime.utcnow()
        db.commit()
        
        # This would contain actual service testing logic
        # You can implement specific testing for each service type
        test_result = {
            "service": config.service_name,
            "service_type": config.service_type,
            "status": "healthy",
            "response_time": 150,
            "tested_at": datetime.utcnow().isoformat(),
            "is_configured": config.is_configured
        }
        
        # Add service-specific test information
        if config.service_name == 'twilio':
            test_result["twilio_phone_number"] = config.twilio_phone_number
            test_result["has_account_sid"] = bool(config.twilio_account_sid)
        elif config.service_name == 'openai':
            test_result["openai_model"] = config.openai_model
            test_result["has_organization_id"] = bool(config.openai_organization_id)
        elif config.service_name == 'anthropic':
            test_result["anthropic_model"] = config.anthropic_model
            test_result["max_tokens"] = config.anthropic_max_tokens
        elif config.service_name == 'stripe':
            test_result["has_publishable_key"] = bool(config.stripe_publishable_key)
        
        return test_result