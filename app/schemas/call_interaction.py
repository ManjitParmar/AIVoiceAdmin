from pydantic import BaseModel
from datetime import datetime
from typing import Optional

class CallInteractionResponse(BaseModel):
    id: int
    sequence_number: int
    user_input: str
    ai_response: str
    processing_time: Optional[float]
    transcript_confidence: Optional[float]
    created_at: datetime
    
    class Config:
        from_attributes = True
