import uuid
from typing import Annotated, List, Dict, Any, Optional
from typing_extensions import TypedDict
from langchain_core.messages import BaseMessage
from langgraph.graph.message import add_messages

class RequestContext:
    def __init__(
        self,
        admin_id: str,
        session_id: Optional[str] = None,
        role: str = "ADMIN",
        request_id: Optional[str] = None,
    ):
        self.admin_id = admin_id
        self.session_id = session_id or str(uuid.uuid4())
        self.role = role.upper()
        self.request_id = request_id or str(uuid.uuid4())

    @classmethod
    def create(
        cls,
        admin_id: str,
        session_id: Optional[str] = None,
        role: str = "ADMIN",
        request_id: Optional[str] = None,
    ) -> "RequestContext":
        return cls(
            admin_id=admin_id,
            session_id=session_id,
            role=role,
            request_id=request_id
        )

class AdminState(TypedDict):
    messages: Annotated[List[BaseMessage], add_messages]
    context: RequestContext
    domains: list
    step_count: int
    tool_traces: list
    llm_traces: list
    final_status: str
    widget: Optional[Dict[str, Any]]
