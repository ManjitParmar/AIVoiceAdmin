from pydantic import BaseModel,Field
from datetime import datetime
from typing import Optional

class CallSessionCreate(BaseModel):
    to_number: str
    candidate_experience_years: Optional[int] = Field(None, ge=0, le=50)
    candidate_job_title: Optional[str] = Field(None, min_length=2, max_length=100)

class CallSessionResponse(BaseModel):
    id: int
    call_sid: Optional[str]
    caller_number: str
    audio_url:Optional[str]
    call_status: str
    start_time: datetime
    end_time: Optional[datetime]
    total_duration: Optional[int]
    candidate_id:Optional[int]  
    class Config:
        from_attributes = True

class CallSessionDetail(BaseModel):
    """Detailed call session schema with interactions"""
    id: int
    user_id: int
    call_sid: Optional[str]
    caller_number: str
    call_status: str
    audio_url:Optional[str]
    start_time: datetime
    end_time: Optional[datetime]
    total_duration: Optional[int]
    conversation_context: Optional[str]
    created_at: datetime
    interactions_count: int
    score : Optional[float]
    candidate_id:Optional[int]  

    class Config:
        from_attributes = True