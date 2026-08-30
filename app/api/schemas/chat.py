from typing import Optional, List, Dict, Any
from pydantic import BaseModel, Field

class ChatRequest(BaseModel):
    query: str = Field(..., description="User query / prompt", min_length=1)
    session_id: Optional[str] = Field(None, description="Persistent session ID for multi-turn memory")
    admin_id: Optional[str] = Field(None, description="Admin identifier override")

class ChatResponse(BaseModel):
    success: bool = True
    response: str
    session_id: str
    domains: List[str]
    widget: Optional[Dict[str, Any]] = None
    trace: Optional[Dict[str, Any]] = None

class ConfirmRequest(BaseModel):
    confirmation_id: str = Field(..., description="The confirmation_id returned by a destructive action")

class ConfirmResponse(BaseModel):
    success: bool = True
    result: Any
    tool_name: str
    operation: str
