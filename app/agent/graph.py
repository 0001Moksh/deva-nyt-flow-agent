import json
import time
import uuid
import logging
from typing import Literal
from langchain_core.messages import AIMessage, ToolMessage
from langgraph.graph import StateGraph, START, END
from app.agent.state import AdminState, RequestContext
from app.agent.prompt import build_system_prompt
from app.agent.llm_gateway import get_base_llm
from app.agent.tools import collect_tools_for_domains, execute_tool_safely
from app.agent.widgets import create_project_form_widget, create_student_form_widget, create_meeting_form_widget, ConfirmationWidget
from app.core.exceptions import (
    ConfirmationRequiredError, AuthorizationError, ValidationError, SecurityError
)
from app.core.security import safe_str
from app.config import settings

logger = logging.getLogger("pms.admin_agent")

def agent_node(state: AdminState):
    ctx = state["context"]
    domains = state["domains"]
    step = state.get("step_count", 0) + 1

    if step > settings.MAX_AGENT_STEPS:
        return {
            "messages": [AIMessage(content="Maximum agent steps exceeded. Terminating safely.")],
            "step_count": step,
            "final_status": "MAX_STEPS",
        }

    tools = collect_tools_for_domains(domains)
    base_llm = get_base_llm()
    bound_llm = base_llm.bind_tools(tools)
    sys = build_system_prompt(ctx, domains)

    start = time.perf_counter()
    try:
        response = bound_llm.invoke([sys] + state["messages"])
        meta = getattr(response, "response_metadata", {}) or {}
        llm_trace = {
            "call_id": str(uuid.uuid4()),
            "request_id": ctx.request_id,
            "provider": meta.get("selected_provider"),
            "model": meta.get("model"),
            "latency_ms": round((time.perf_counter() - start) * 1000, 2),
            "input_tokens": meta.get("input_tokens", 0),
            "output_tokens": meta.get("output_tokens", 0),
            "total_tokens": (meta.get("input_tokens") or 0) + (meta.get("output_tokens") or 0),
            "cost_usd": meta.get("estimated_cost_usd", 0.0),
            "success": True,
            "error_type": None,
            "retry_count": 0,
        }
        traces = list(state.get("llm_traces") or [])
        traces.append(llm_trace)
        return {"messages": [response], "step_count": step, "llm_traces": traces}
    except Exception as exc:
        logger.error("Agent LLM invocation failed", extra={"error": safe_str(exc)})
        return {
            "messages": [AIMessage(content="Internal error occurred while processing your request.")],
            "step_count": step,
            "final_status": "LLM_ERROR",
        }

def should_continue(state: AdminState) -> Literal["tools", "finalize"]:
    if state.get("final_status"):
        return "finalize"
    last = state["messages"][-1]
    if hasattr(last, "tool_calls") and last.tool_calls:
        if state.get("step_count", 0) >= settings.MAX_AGENT_STEPS:
            return "finalize"
        return "tools"
    return "finalize"

def dynamic_tool_node(state: AdminState):
    ctx = state["context"]
    last = state["messages"][-1]
    tool_messages = []
    traces = list(state.get("tool_traces") or [])
    widget_out = None

    for tc in getattr(last, "tool_calls", []) or []:
        name = tc.get("name")
        args = tc.get("args") or {}
        if isinstance(args, str):
            try:
                args = json.loads(args)
            except Exception:
                args = {}
        try:
            out = execute_tool_safely(ctx, name, args)
            traces.append(out["tool_trace"])
            content = json.dumps(out["result"], default=str)
        except ConfirmationRequiredError as cre:
            content = cre.user_message
            traces.append({
                "tool_call_id": str(uuid.uuid4()), "request_id": ctx.request_id,
                "admin_id": ctx.admin_id, "tool_name": name, "latency_ms": 0,
                "success": False, "error_type": "ConfirmationRequired", "retry_count": 0
            })
            widget_out = ConfirmationWidget(
                widget_id=f"widget_{cre.confirmation_id}",
                confirmation_id=cre.confirmation_id,
                title="Destructive Action Confirmation",
                message=cre.action,
                operation="DELETE",
                target=name
            ).model_dump()
        except (AuthorizationError, ValidationError, SecurityError) as se:
            content = se.user_message
        except Exception:
            content = "Tool execution failed."

        tool_messages.append(ToolMessage(content=content, tool_call_id=tc.get("id", str(uuid.uuid4()))))

    return {"messages": tool_messages, "tool_traces": traces, "widget": widget_out}

def finalize_node(state: AdminState):
    # Detect if response warrants an interactive widget (e.g. form creation requests)
    widget = state.get("widget")
    if not widget and state.get("messages"):
        last_human = [m for m in state["messages"] if getattr(m, "type", "") == "human"]
        if last_human:
            q = last_human[-1].content.lower()
            if "create project" in q or "new project" in q or "form for project" in q:
                widget = create_project_form_widget()
            elif "create student" in q or "enroll student" in q:
                widget = create_student_form_widget()
            elif "schedule meeting" in q or "create meeting" in q:
                widget = create_meeting_form_widget()

    return {
        "final_status": state.get("final_status") or "SUCCESS",
        "widget": widget
    }

workflow = StateGraph(AdminState)
workflow.add_node("agent", agent_node)
workflow.add_node("tools", dynamic_tool_node)
workflow.add_node("finalize", finalize_node)
workflow.add_edge(START, "agent")
workflow.add_conditional_edges("agent", should_continue, {"tools": "tools", "finalize": "finalize"})
workflow.add_edge("tools", "agent")
workflow.add_edge("finalize", END)

admin_graph = workflow.compile()
