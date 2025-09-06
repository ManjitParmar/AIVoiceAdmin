from pydantic import BaseModel, Field
from datetime import datetime
from typing import Optional, Dict, Any

class ApiConfigBase(BaseModel):
    service_name: str = Field(..., min_length=1, max_length=100)
    display_name: str = Field(..., min_length=1, max_length=200)
    service_type: str = Field(..., min_length=1, max_length=200)
    
    # Authentication fields
    api_key: Optional[str] = None
    api_secret: Optional[str] = None
    
    # Connection settings
    base_url: Optional[str] = Field(None, max_length=500)
    webhook_url: Optional[str] = Field(None, max_length=500)
    
    # General settings
    is_active: bool = True
    rate_limit_per_minute: int = Field(60, ge=1, le=10000)
    timeout_seconds: int = Field(30, ge=1, le=300)
    additional_config: Optional[Dict[str, Any]] = None
    
    # Twilio specific fields
    twilio_account_sid: Optional[str] = Field(None, max_length=200)
    twilio_auth_token: Optional[str] = None
    twilio_phone_number: Optional[str] = Field(None, max_length=50)
    
    # OpenAI specific fields
    openai_organization_id: Optional[str] = Field(None, max_length=200)
    openai_model: Optional[str] = Field(None, max_length=100)
    
    # Anthropic specific fields
    anthropic_model: Optional[str] = Field(None, max_length=100)
    anthropic_max_tokens: Optional[int] = Field(None, ge=1, le=200000)
    
    # Stripe specific fields
    stripe_publishable_key: Optional[str] = Field(None, max_length=500)
    stripe_webhook_secret: Optional[str] = None

class ApiConfigCreate(ApiConfigBase):
    """Schema for creating a new API configuration"""
    pass

class ApiConfigUpdate(BaseModel):
    """Schema for updating an existing API configuration"""
    service_name: Optional[str] = Field(None, min_length=1, max_length=100)
    display_name: Optional[str] = Field(None, min_length=1, max_length=200)
    service_type: Optional[str] = Field(None, min_length=1, max_length=200)
    
    # Authentication fields
    api_key: Optional[str] = None
    api_secret: Optional[str] = None
    
    # Connection settings
    base_url: Optional[str] = Field(None, max_length=500)
    webhook_url: Optional[str] = Field(None, max_length=500)
    
    # General settings
    is_active: Optional[bool] = None
    rate_limit_per_minute: Optional[int] = Field(None, ge=1, le=10000)
    timeout_seconds: Optional[int] = Field(None, ge=1, le=300)
    additional_config: Optional[Dict[str, Any]] = None
    
    # Twilio specific fields
    twilio_account_sid: Optional[str] = Field(None, max_length=200)
    twilio_auth_token: Optional[str] = None
    twilio_phone_number: Optional[str] = Field(None, max_length=50)
    
    # OpenAI specific fields
    openai_organization_id: Optional[str] = Field(None, max_length=200)
    openai_model: Optional[str] = Field(None, max_length=100)
    
    # Anthropic specific fields
    anthropic_model: Optional[str] = Field(None, max_length=100)
    anthropic_max_tokens: Optional[int] = Field(None, ge=1, le=200000)
    
    # Stripe specific fields
    stripe_publishable_key: Optional[str] = Field(None, max_length=500)
    stripe_webhook_secret: Optional[str] = None

class ApiConfigResponse(BaseModel):
    """Schema for API configuration response"""
    id: int
    service_name: str
    display_name: str
    service_type: str
    base_url: Optional[str]
    webhook_url: Optional[str]
    is_active: bool
    is_configured: bool
    rate_limit_per_minute: int
    timeout_seconds: int
    created_at: datetime
    updated_at: datetime
    last_used_at: Optional[datetime]
    additional_config: Optional[Dict[str, Any]]
    
    # Service-specific fields (non-sensitive only)
    twilio_phone_number: Optional[str]
    openai_organization_id: Optional[str]
    openai_model: Optional[str]
    anthropic_model: Optional[str]
    anthropic_max_tokens: Optional[int]
    stripe_publishable_key: Optional[str]
    
    class Config:
        from_attributes = True

class ApiConfigListResponse(BaseModel):
    """Schema for paginated list of API configurations"""
    configs: list[ApiConfigResponse]
    total: int
    page: int
    per_page: int