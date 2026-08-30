from fastapi import APIRouter, Depends, HTTPException, status
from app.api.schemas.chat import ConfirmRequest, ConfirmResponse
from app.agent.service import execute_confirmation
from app.core.security import get_current_user
from app.config import settings

router = APIRouter()

@router.post("/confirm", response_model=ConfirmResponse)
async def confirm_action_endpoint(
    request: ConfirmRequest,
    current_user: dict = Depends(get_current_user)
):
    """
    Execute a destructive action previously gated behind a confirmation_id.
    """
    admin_id = current_user.get("user_id", settings.DEFAULT_ADMIN_ID)
    role = current_user.get("role", "ADMIN")

    try:
        res = execute_confirmation(
            confirmation_id=request.confirmation_id,
            admin_id=admin_id,
            role=role,
        )
        return ConfirmResponse(
            success=True,
            result=res["result"],
            tool_name=res["tool_name"],
            operation=res["operation"],
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=getattr(e, "user_message", str(e))
        )
