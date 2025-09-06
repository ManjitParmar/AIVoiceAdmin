import os
from typing import Optional
from dotenv import load_dotenv

load_dotenv()

class Settings():
    # Database
    mysql_user: str = os.getenv("MYSQL_USER", "root")
    mysql_password: str = os.getenv("MYSQL_PASSWORD", "")
    mysql_host: str = os.getenv("MYSQL_HOST", "localhost")
    mysql_port: str = os.getenv("MYSQL_PORT", "3306")
    mysql_database: str = os.getenv("MYSQL_DATABASE")
    
    # Security
    secret_key: str = os.getenv("SECRET_KEY", "your-secret-key-change-this-in-production")
    algorithm: str = "HS256"
    access_token_expire_days: int = 7
    
    # Speech and AI settings
    SPEECH_CONFIDENCE_THRESHOLD = 0.5
    MAX_RESPONSE_WORDS = 20
    AI_RESPONSE_TIMEOUT = 6  # seconds
    MAX_CONVERSATION_TURNS = 8
    
    # External APIs - OpenAI
    openai_api_key: Optional[str] = os.getenv("OPENAI_API_KEY")
    openai_organization_id: Optional[str] = os.getenv("OPENAI_ORGANIZATION_ID")
    openai_default_model: str = os.getenv("OPENAI_DEFAULT_MODEL", "gpt-3.5-turbo")
    
    # External APIs - Twilio
    twilio_account_sid: Optional[str] = os.getenv("TWILIO_ACCOUNT_SID")
    twilio_auth_token: Optional[str] = os.getenv("TWILIO_AUTH_TOKEN")
    twilio_phone_number: Optional[str] = os.getenv("TWILIO_PHONE_NUMBER")
    
    # External APIs - Anthropic
    anthropic_api_key: Optional[str] = os.getenv("ANTHROPIC_API_KEY")
    anthropic_default_model: str = os.getenv("ANTHROPIC_DEFAULT_MODEL", "claude-3-sonnet-20240229")
    anthropic_max_tokens: int = int(os.getenv("ANTHROPIC_MAX_TOKENS", "4096"))
    
    # External APIs - Stripe
    stripe_secret_key: Optional[str] = os.getenv("STRIPE_SECRET_KEY")
    stripe_publishable_key: Optional[str] = os.getenv("STRIPE_PUBLISHABLE_KEY")
    stripe_webhook_secret: Optional[str] = os.getenv("STRIPE_WEBHOOK_SECRET")
    
    # Webhook and callback URLs
    webhook_base_url: str = os.getenv("WEBHOOK_BASE_URL", "")
    
    # App settings
    app_name: str = "AI Voice Assistant API"
    app_version: str = "2.0.0"
    debug: bool = os.getenv("DEBUG", "False").lower() == "true"
    
    # Pagination
    default_page_size: int = 20
    max_page_size: int = 100
    
    # Encryption settings
    encryption_key: str = os.getenv("ENCRYPTION_KEY", "")  # For encrypting API keys
    
    @property
    def database_url(self) -> str:
        return f"mysql+pymysql://{self.mysql_user}:{self.mysql_password}@{self.mysql_host}:{self.mysql_port}/{self.mysql_database}"
    
    def get_service_config(self, service_name: str) -> dict:
        """Get service-specific configuration from environment variables"""
        configs = {
            "openai": {
                "api_key": self.openai_api_key,
                "organization_id": self.openai_organization_id,
                "default_model": self.openai_default_model,
                "base_url": "https://api.openai.com/v1"
            },
            "twilio": {
                "account_sid": self.twilio_account_sid,
                "auth_token": self.twilio_auth_token,
                "phone_number": self.twilio_phone_number,
                "base_url": "https://api.twilio.com"
            },
            "anthropic": {
                "api_key": self.anthropic_api_key,
                "default_model": self.anthropic_default_model,
                "max_tokens": self.anthropic_max_tokens,
                "base_url": "https://api.anthropic.com"
            },
            "stripe": {
                "secret_key": self.stripe_secret_key,
                "publishable_key": self.stripe_publishable_key,
                "webhook_secret": self.stripe_webhook_secret,
                "base_url": "https://api.stripe.com"
            }
        }
        return configs.get(service_name, {})
    
    def is_service_configured(self, service_name: str) -> bool:
        """Check if a service is properly configured via environment variables"""
        service_config = self.get_service_config(service_name)
        
        if service_name == "openai":
            return bool(service_config.get("api_key"))
        elif service_name == "twilio":
            return bool(service_config.get("account_sid") and service_config.get("auth_token"))
        elif service_name == "anthropic":
            return bool(service_config.get("api_key"))
        elif service_name == "stripe":
            return bool(service_config.get("secret_key"))
        
        return False
    
    class Config:
        env_file = ".env"

settings = Settings()