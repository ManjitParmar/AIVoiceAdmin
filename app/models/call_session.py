from sqlalchemy import Column, Integer, String, DateTime, ForeignKey ,Float
from sqlalchemy.orm import relationship
from datetime import datetime
from app.database import Base

class CallSession(Base):
    __tablename__ = "call_sessions"
    
    id = Column(Integer, primary_key=True, index=True)
    call_sid = Column(String(100), unique=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), index=True)
    caller_number = Column(String(20))
    call_status = Column(String(50))  # initiated, in_progress, completed, failed
    start_time = Column(DateTime, default=datetime.utcnow)
    audio_url = Column(String(500))  # Twilio recording URL
    end_time = Column(DateTime)
    total_duration = Column(Integer)  # in seconds
    conversation_context = Column(String(5000))  # JSON string of conversation history
    score = Column(Float)
    candidate_id = Column(Integer)  

    # Relationships
    user = relationship("User", backref="call_sessions")
    interactions = relationship("CallInteraction", back_populates="call_session", cascade="all, delete-orphan")
    
    def __repr__(self):
        return f"<CallSession(id={self.id}, call_sid='{self.call_sid}', status='{self.call_status}')>"
