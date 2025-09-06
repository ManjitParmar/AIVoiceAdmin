from pydantic import BaseModel
from typing import Dict, Any, List
from typing import Optional
from datetime import datetime

class CallAnalytics(BaseModel):
    """Call analytics schema"""
    total_calls: int
    successful_calls: int
    failed_calls: int
    average_duration: Optional[float]
    total_duration: int
    calls_by_status: Dict[str, int]
    calls_by_day: List[Dict[str, Any]]
    
class UserAnalytics(BaseModel):
    """User analytics schema"""
    total_users: int
    active_users: int
    new_users_this_month: int
    users_with_calls: int
    
class SystemAnalytics(BaseModel):
    """System analytics schema"""
    call_analytics: CallAnalytics
    user_analytics: UserAnalytics
    uptime: str
    last_updated: datetime