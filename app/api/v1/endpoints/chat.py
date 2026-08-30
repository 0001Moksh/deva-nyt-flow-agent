import uuid
from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse
from app.api.schemas.chat import ChatRequest, ChatResponse
from app.agent.service import execute_agent_query, stream_agent_query
from app.core.security import get_current_user
from app.config import settings

router = APIRouter()

@router.post("/chat", response_model=ChatResponse)
async def chat_endpoint(
    request: ChatRequest,
    current_user: dict = Depends(get_current_user)
):
    """
    Standard synchronous chat endpoint.
    Processes user queries, invokes tools via LangGraph, tracks multi-turn memory,
    and returns textual responses along with interactive UI widgets if generated.
    """
    admin_id = request.admin_id or current_user.get("user_id", settings.DEFAULT_ADMIN_ID)
    session_id = request.session_id or str(uuid.uuid4())
    role = current_user.get("role", "ADMIN")

    result = execute_agent_query(
        user_query=request.query,
        admin_id=admin_id,
        session_id=session_id,
        role=role,
    )

    return ChatResponse(
        success=True,
        response=result["response"],
        session_id=result["session_id"],
        domains=result.get("domains") or ["projects"],
        widget=result.get("widget"),
        trace=result.get("trace"),
    )

@router.post("/chat/stream")
async def chat_stream_endpoint(
    request: ChatRequest,
    current_user: dict = Depends(get_current_user)
):
    """
    Server-Sent Events (SSE) streaming chat endpoint.
    Emits real-time routing events, tool execution events, widget payloads,
    and streaming token chunks.
    """
    admin_id = request.admin_id or current_user.get("user_id", settings.DEFAULT_ADMIN_ID)
    session_id = request.session_id or str(uuid.uuid4())
    role = current_user.get("role", "ADMIN")

    return StreamingResponse(
        stream_agent_query(
            user_query=request.query,
            admin_id=admin_id,
            session_id=session_id,
            role=role,
        ),
        media_type="text/event-stream"
    )
