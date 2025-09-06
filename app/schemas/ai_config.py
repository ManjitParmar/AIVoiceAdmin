from pydantic import BaseModel
from typing import Optional

class AIConfigUpdate(BaseModel):
    ai_personality: Optional[str] = None
    voice_type: Optional[str] = None
    response_language: Optional[str] = None
    auto_answer: Optional[bool] = None
    greeting_message: Optional[str] = None
    max_conversation_turns: Optional[int] = None
    conversation_timeout: Optional[int] = None

class AIConfigResponse(BaseModel):
    id: int
    user_id: int
    ai_personality: str
    voice_type: str
    response_language: str
    auto_answer: bool
    greeting_message: str
    max_conversation_turns: int
    conversation_timeout: int
    
    class Config:
        from_attributes = True


class AIConfigCreate(BaseModel):
    ai_personality: str
    voice_type: str
    response_language: str
    auto_answer: bool = False
    greeting_message: Optional[str] = None
    max_conversation_turns: Optional[int] = None
    conversation_timeout: Optional[int] = None

    class Config:
        orm_mode = True