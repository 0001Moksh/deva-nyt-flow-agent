from typing import Dict, Any, Optional
from pydantic import BaseModel, Field

class WidgetActionRequest(BaseModel):
    widget_id: str = Field(..., description="ID of the widget being submitted")
    target_tool: str = Field(..., description="Target agent tool to execute")
    payload: Dict[str, Any] = Field(..., description="Form field values submitted by user")
    session_id: Optional[str] = Field(None, description="Active session ID")

class WidgetActionResponse(BaseModel):
    success: bool = True
    widget_id: str
    tool_name: str
    result: Any
