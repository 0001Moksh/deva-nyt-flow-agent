import uuid
from fastapi import APIRouter, Depends, HTTPException, status
from app.api.schemas.widgets import WidgetActionRequest, WidgetActionResponse
from app.agent.service import execute_widget_form
from app.core.security import get_current_user
from app.config import settings

router = APIRouter()

@router.post("/widget-action", response_model=WidgetActionResponse)
async def submit_widget_action_endpoint(
    request: WidgetActionRequest,
    current_user: dict = Depends(get_current_user)
):
    """
    Handle submissions from frontend interactive widgets and forms directly.
    """
    admin_id = current_user.get("user_id", settings.DEFAULT_ADMIN_ID)
    session_id = request.session_id or str(uuid.uuid4())
    role = current_user.get("role", "ADMIN")

    try:
        res = execute_widget_form(
            widget_id=request.widget_id,
            target_tool=request.target_tool,
            payload=request.payload,
            admin_id=admin_id,
            session_id=session_id,
            role=role
        )
        return WidgetActionResponse(
            success=True,
            widget_id=res["widget_id"],
            tool_name=res["tool_name"],
            result=res["result"],
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=getattr(e, "user_message", str(e))
        )
