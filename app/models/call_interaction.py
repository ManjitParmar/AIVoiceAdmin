from sqlalchemy import Column, Integer, String, Text, Float, DateTime, ForeignKey
from sqlalchemy.orm import relationship
from datetime import datetime
from app.database import Base

class CallInteraction(Base):
    __tablename__ = "call_interactions"
    
    id = Column(Integer, primary_key=True, index=True)
    call_session_id = Column(Integer, ForeignKey("call_sessions.id"), index=True)
    sequence_number = Column(Integer)  # Order of interaction in call
    user_input = Column(Text)
    ai_response = Column(Text)
    audio_url = Column(String(500))  # Twilio recording URL
    transcript_confidence = Column(Float)
    processing_time = Column(Float)  # Time taken to process
    created_at = Column(DateTime, default=datetime.utcnow)
    
    # Relationships
    call_session = relationship("CallSession", back_populates="interactions")
    
    def __repr__(self):
        return f"<CallInteraction(id={self.id}, session_id={self.call_session_id}, seq={self.sequence_number})>"
