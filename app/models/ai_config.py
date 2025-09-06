from sqlalchemy import Column, Integer, String, Text, Boolean, ForeignKey
from sqlalchemy.orm import relationship
from app.database import Base

class AIConfig(Base):
    __tablename__ = "ai_config"
    
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), index=True)
    ai_personality = Column(Text, default="You are a helpful customer service assistant. Be friendly, professional, and concise. Ask clarifying questions when needed.")
    voice_type = Column(String(50), default="alice")  # Twilio voice options
    response_language = Column(String(10), default="en-US")
    auto_answer = Column(Boolean, default=True)
    greeting_message = Column(Text, default="Hello! I'm your AI assistant. How can I help you today?")
    max_conversation_turns = Column(Integer, default=20)
    conversation_timeout = Column(Integer, default=300)  # 5 minutes
    
    # Relationships
    user = relationship("User", backref="ai_config")
    
    def __repr__(self):
        return f"<AIConfig(id={self.id}, user_id={self.user_id}, voice='{self.voice_type}')>"
