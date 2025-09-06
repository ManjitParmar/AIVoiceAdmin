from sqlalchemy import Column, Integer, String, Text, Boolean, DateTime, JSON
from sqlalchemy.orm import relationship
from datetime import datetime
from app.database import Base

class ApiConfig(Base):
    __tablename__ = "api_configs"
    
    id = Column(Integer, primary_key=True, index=True)
    service_name = Column(String(100), unique=True, index=True)  # 'openai', 'twilio', etc.
    display_name = Column(String(200))  # Human readable name
    service_type = Column(String(200))  # Service type description
    
    # Authentication fields
    api_key = Column(Text)  # Encrypted API key
    api_secret = Column(Text)  # Encrypted API secret (for services that need it)
    
    # Connection settings
    base_url = Column(String(500))  # API base URL
    webhook_url = Column(String(500))  # Webhook URL for callbacks
    
    # Twilio specific fields
    twilio_account_sid = Column(String(200))  # Twilio Account SID
    twilio_auth_token = Column(Text)  # Twilio Auth Token
    twilio_phone_number = Column(String(50))  # Twilio phone number
    
    # OpenAI specific fields
    openai_organization_id = Column(String(200))  # OpenAI Organization ID
    openai_model = Column(String(100))  # Default model to use
    
    # Anthropic specific fields
    anthropic_model = Column(String(100))  # Claude model version
    anthropic_max_tokens = Column(Integer)  # Max tokens for responses
    
    # Stripe specific fields
    stripe_publishable_key = Column(String(500))  # Stripe publishable key
    stripe_webhook_secret = Column(Text)  # Stripe webhook endpoint secret
    
    # General settings
    is_active = Column(Boolean, default=True)
    rate_limit_per_minute = Column(Integer, default=60)
    timeout_seconds = Column(Integer, default=30)
    
    # Additional configuration for service-specific settings
    additional_config = Column(JSON)  # Additional service-specific config
    
    # Timestamps
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    last_used_at = Column(DateTime)
    
    def __repr__(self):
        return f"<ApiConfig(id={self.id}, service={self.service_name}, active={self.is_active})>"
    
    @property
    def is_configured(self):
        """Check if the service has minimum required configuration"""
        if self.service_name == 'twilio':
            return bool(self.twilio_account_sid and self.twilio_auth_token)
        elif self.service_name == 'openai':
            return bool(self.api_key)
        elif self.service_name == 'anthropic':
            return bool(self.api_key)
        elif self.service_name == 'stripe':
            return bool(self.api_key)  # Stripe secret key
        else:
            return bool(self.api_key and self.service_name)
    
    def to_dict(self):
        """Convert to dictionary, excluding sensitive data"""
        return {
            "id": self.id,
            "service_name": self.service_name,
            "display_name": self.display_name,
            "service_type": self.service_type,
            "base_url": self.base_url,
            "webhook_url": self.webhook_url,
            "is_active": self.is_active,
            "is_configured": self.is_configured,
            "rate_limit_per_minute": self.rate_limit_per_minute,
            "timeout_seconds": self.timeout_seconds,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
            "last_used_at": self.last_used_at,
            "additional_config": self.additional_config,
            # Service-specific fields (without sensitive data)
            "twilio_phone_number": self.twilio_phone_number,
            "openai_organization_id": self.openai_organization_id,
            "openai_model": self.openai_model,
            "anthropic_model": self.anthropic_model,
            "anthropic_max_tokens": self.anthropic_max_tokens,
            "stripe_publishable_key": self.stripe_publishable_key,
        }