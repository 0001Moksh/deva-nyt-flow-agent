from typing import List, Dict, Any
from fastapi import APIRouter, Depends, HTTPException, status
from app.agent.memory import session_memory
from app.core.security import get_current_user
from app.api.schemas.common import StandardResponse

router = APIRouter()

@router.get("/sessions", response_model=StandardResponse[List[str]])
async def list_sessions(current_user: dict = Depends(get_current_user)):
    """List all currently active agent conversation session IDs."""
    sessions = session_memory.list_active_sessions()
    return StandardResponse(success=True, data=sessions)

@router.get("/sessions/{session_id}/history", response_model=StandardResponse[List[Dict[str, Any]]])
async def get_session_history(
    session_id: str,
    current_user: dict = Depends(get_current_user)
):
    """Retrieve message history for a specific session."""
    history = session_memory.get_history(session_id)
    formatted = [
        {"role": "user" if getattr(m, "type", "") == "human" else "assistant", "content": m.content}
        for m in history
    ]
    return StandardResponse(success=True, data=formatted)

@router.delete("/sessions/{session_id}", response_model=StandardResponse[None])
async def clear_session(
    session_id: str,
    current_user: dict = Depends(get_current_user)
):
    """Clear memory for a specific session."""
    session_memory.clear(session_id)
    return StandardResponse(success=True, message=f"Session {session_id} memory cleared.")
