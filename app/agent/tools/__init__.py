import time
import uuid
from typing import Dict, Any, List, Tuple
from app.agent.state import RequestContext
from app.core.security import safe_str, redact
from app.core.confirmation import confirmation_mgr
from app.core.exceptions import (
    SecurityError, AuthorizationError, ValidationError, ConfirmationRequiredError
)
from app.config import settings

# Import domain tools
from app.agent.tools.projects import PROJECT_TOOLS
from app.agent.tools.students import STUDENT_TOOLS
from app.agent.tools.supervisors import SUPERVISOR_TOOLS
from app.agent.tools.teams import TEAM_TOOLS
from app.agent.tools.submissions import SUBMISSION_TOOLS
from app.agent.tools.meetings import MEETING_TOOLS
from app.agent.tools.forms import FORM_TOOLS
from app.agent.tools.tasks import TASK_TOOLS
from app.agent.tools.notifications import NOTIFICATION_TOOLS
from app.agent.tools.system import SYSTEM_TOOLS

ALL_ADMIN_TOOLS = (
    PROJECT_TOOLS +
    STUDENT_TOOLS +
    SUPERVISOR_TOOLS +
    TEAM_TOOLS +
    SUBMISSION_TOOLS +
    MEETING_TOOLS +
    FORM_TOOLS +
    TASK_TOOLS +
    NOTIFICATION_TOOLS +
    SYSTEM_TOOLS
)

DOMAIN_MAPPING = {
    "projects": PROJECT_TOOLS,
    "students": STUDENT_TOOLS,
    "supervisors": SUPERVISOR_TOOLS,
    "teams": TEAM_TOOLS,
    "submissions": SUBMISSION_TOOLS,
    "meetings": MEETING_TOOLS,
    "forms": FORM_TOOLS,
    "tasks": TASK_TOOLS,
    "notifications": NOTIFICATION_TOOLS,
    "system": SYSTEM_TOOLS,
    "admin": PROJECT_TOOLS + SYSTEM_TOOLS,
    "leaderboard": PROJECT_TOOLS,
}

def _infer_risk_and_op(tool_name: str) -> Tuple[str, str, bool]:
    n = tool_name.lower()
    if n.startswith("delete_") or "delete" in n or "drop" in n:
        return "CRITICAL", "DELETE", True
    if n.startswith(("create_", "assign_", "approve_", "reject_")):
        return "MEDIUM", "CREATE", False
    if n.startswith(("update_", "reschedule_", "mark_")):
        return "HIGH", "UPDATE", False
    if "sql" in n or "password" in n:
        return "CRITICAL", "SYSTEM", True
    return "LOW", "READ", False

TOOL_REGISTRY: Dict[str, Dict[str, Any]] = {}
for domain, tools in DOMAIN_MAPPING.items():
    for t in tools:
        if t.name not in TOOL_REGISTRY:
            risk, op, needs_conf = _infer_risk_and_op(t.name)
            TOOL_REGISTRY[t.name] = {
                "tool": t,
                "domain": domain,
                "risk": risk,
                "operation": op,
                "requires_confirmation": needs_conf,
            }

def collect_tools_for_domains(domains: List[str]) -> list:
    """Collect unique tools for the active request domains, bounded to SAFE_TOOL_LIMIT."""
    selected = []
    seen = set()
    for d in domains:
        for t in DOMAIN_MAPPING.get(d, []):
            if t.name not in seen:
                seen.add(t.name)
                selected.append(t)
    return selected[:settings.SAFE_GEMINI_TOOL_LIMIT]

def authorize_tool(ctx: RequestContext, tool_name: str, operation: str) -> None:
    if ctx.role == "ADMIN":
        return
    if ctx.role == "SUPERVISOR":
        if operation in ("DELETE", "SYSTEM"):
            raise AuthorizationError(f"Role 'SUPERVISOR' cannot execute '{operation}' operations.")
        return
    if ctx.role == "STUDENT":
        if operation in ("DELETE", "CREATE", "UPDATE", "SYSTEM"):
            raise AuthorizationError(f"Role 'STUDENT' is restricted to read-only access.")
        return
    raise AuthorizationError(f"Unknown role '{ctx.role}' unauthorized for tool '{tool_name}'.")

def execute_tool_safely(ctx: RequestContext, tool_name: str, arguments: dict) -> dict:
    meta = TOOL_REGISTRY.get(tool_name)
    if not meta:
        raise ValidationError(f"Unknown tool '{tool_name}'.")

    op = meta["operation"]
    authorize_tool(ctx, tool_name, op)

    # Check confirmation requirement
    if meta["requires_confirmation"] and not arguments.get("confirm", False):
        cid = confirmation_mgr.create(
            admin_id=ctx.admin_id,
            operation=op,
            target=str(arguments),
            tool_name=tool_name,
            arguments=arguments,
        )
        raise ConfirmationRequiredError(
            confirmation_id=cid,
            action=f"Execute {op} operation '{tool_name}' with arguments {safe_str(arguments)}",
            message=f"Destructive action requires confirmation. Confirm ID: {cid}"
        )

    t_obj = meta["tool"]
    start = time.perf_counter()
    tool_call_id = str(uuid.uuid4())
    success = False
    err_type = None
    res = None

    try:
        res = t_obj.invoke(arguments)
        success = True
    except Exception as exc:
        err_type = type(exc).__name__
        res = {"success": False, "error": str(exc)}
    finally:
        latency = round((time.perf_counter() - start) * 1000, 2)
        tool_trace = {
            "tool_call_id": tool_call_id,
            "request_id": ctx.request_id,
            "admin_id": ctx.admin_id,
            "tool_name": tool_name,
            "latency_ms": latency,
            "success": success,
            "error_type": err_type,
            "retry_count": 0,
        }

    return {
        "result": redact(res),
        "tool_trace": tool_trace,
    }
