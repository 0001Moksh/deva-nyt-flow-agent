import json
import time
from typing import Dict, Any, AsyncGenerator
from langchain_core.messages import HumanMessage, AIMessage
from app.agent.state import RequestContext, AdminState
from app.agent.graph import admin_graph
from app.agent.router import route_request
from app.agent.memory import session_memory
from app.agent.tools import execute_tool_safely
from app.core.confirmation import confirmation_mgr
from app.core.rate_limiter import request_limiter, session_limiter
from app.core.telemetry import append_trace, format_trace_for_log, logger
from app.core.security import safe_str

def execute_agent_query(
    user_query: str,
    admin_id: str,
    session_id: str,
    role: str = "ADMIN",
) -> Dict[str, Any]:
    ctx = RequestContext.create(admin_id=admin_id, session_id=session_id, role=role)
    request_limiter.check(ctx.admin_id)
    session_limiter.check(ctx.session_id)

    # Handle memory reset command
    if user_query.strip().lower() in {"/clear", "/reset", "clear", "reset"}:
        session_memory.clear(ctx.session_id)
        return {
            "response": "🧹 Session memory cleared successfully.",
            "session_id": ctx.session_id,
            "widget": None,
            "trace": None,
        }

    # Handle confirmation string command
    if user_query.lower().startswith("confirm "):
        cid = user_query.split(maxsplit=1)[1].strip()
        try:
            entry = confirmation_mgr.validate_and_consume(cid, ctx.admin_id)
            args = dict(entry["arguments"])
            args["confirm"] = True
            out = execute_tool_safely(ctx, entry["tool_name"], args)
            return {
                "response": json.dumps(out["result"], indent=2, default=str),
                "session_id": ctx.session_id,
                "widget": None,
                "trace": None,
            }
        except Exception as exc:
            return {
                "response": getattr(exc, "user_message", str(exc)),
                "session_id": ctx.session_id,
                "widget": None,
                "trace": None,
            }

    last_domains = session_memory.get_last_domains(ctx.session_id)
    decision = route_request(user_query, last_domains=last_domains)
    domains = decision.domains
    session_memory.set_last_domains(ctx.session_id, domains)

    start = time.perf_counter()
    history = session_memory.get_history(ctx.session_id)
    current_human_msg = HumanMessage(content=user_query)

    initial_state: AdminState = {
        "messages": history + [current_human_msg],
        "context": ctx,
        "domains": domains,
        "step_count": 0,
        "tool_traces": [],
        "llm_traces": [],
        "final_status": "",
        "widget": None,
    }

    try:
        result = admin_graph.invoke(initial_state)
    except Exception as exc:
        logger.error("Agent graph failed", extra={"error": safe_str(exc), "request_id": ctx.request_id})
        return {
            "response": "An internal error occurred while processing your request.",
            "session_id": ctx.session_id,
            "widget": None,
            "trace": None,
        }

    total_ms = round((time.perf_counter() - start) * 1000, 2)
    llm_traces = result.get("llm_traces") or []
    tool_traces = result.get("tool_traces") or []
    inp = sum(t.get("input_tokens") or 0 for t in llm_traces)
    out = sum(t.get("output_tokens") or 0 for t in llm_traces)
    cost = sum(t.get("cost_usd") or 0 for t in llm_traces)

    trace = {
        "request_id": ctx.request_id,
        "session_id": ctx.session_id,
        "admin_id": ctx.admin_id,
        "domains": domains,
        "provider": llm_traces[-1].get("provider") if llm_traces else None,
        "model": llm_traces[-1].get("model") if llm_traces else None,
        "final_status": result.get("final_status") or "SUCCESS",
        "total_latency_ms": total_ms,
        "llm_calls": len(llm_traces),
        "tool_calls": len(tool_traces),
        "input_tokens": inp,
        "output_tokens": out,
        "total_tokens": inp + out,
        "estimated_cost_usd": cost,
        "tool_traces": tool_traces,
        "llm_traces": llm_traces,
    }
    append_trace(trace)
    logger.info(format_trace_for_log(trace))

    agent_response_text = "No response generated."
    for msg in reversed(result["messages"]):
        if isinstance(msg, AIMessage) and msg.content and not getattr(msg, "tool_calls", None):
            agent_response_text = msg.content
            break

    # Persist turn in memory
    session_memory.record_turn(ctx.session_id, user_query, agent_response_text)

    return {
        "response": agent_response_text,
        "session_id": ctx.session_id,
        "domains": domains,
        "widget": result.get("widget"),
        "trace": trace,
    }

def execute_confirmation(confirmation_id: str, admin_id: str, role: str = "ADMIN") -> Dict[str, Any]:
    """Execute a confirmed destructive action."""
    ctx = RequestContext.create(admin_id=admin_id, role=role)
    entry = confirmation_mgr.validate_and_consume(confirmation_id, admin_id)
    args = dict(entry["arguments"])
    args["confirm"] = True
    out = execute_tool_safely(ctx, entry["tool_name"], args)
    return {
        "success": True,
        "result": out["result"],
        "tool_name": entry["tool_name"],
        "operation": entry["operation"]
    }

def execute_widget_form(
    widget_id: str,
    target_tool: str,
    payload: Dict[str, Any],
    admin_id: str,
    session_id: str,
    role: str = "ADMIN"
) -> Dict[str, Any]:
    """Execute form data submitted through an interactive frontend widget."""
    ctx = RequestContext.create(admin_id=admin_id, session_id=session_id, role=role)
    out = execute_tool_safely(ctx, target_tool, payload)
    
    # Record turn
    summary = f"Form submitted for {target_tool}: {json.dumps(payload)}"
    result_str = json.dumps(out["result"])
    session_memory.record_turn(session_id, summary, result_str)

    return {
        "success": True,
        "widget_id": widget_id,
        "tool_name": target_tool,
        "result": out["result"]
    }

async def stream_agent_query(
    user_query: str,
    admin_id: str,
    session_id: str,
    role: str = "ADMIN",
) -> AsyncGenerator[str, None]:
    """Stream response and events as Server-Sent Events (SSE)."""
    # 1. Emit routing event
    last_domains = session_memory.get_last_domains(session_id)
    decision = route_request(user_query, last_domains=last_domains)
    yield f"event: routing\ndata: {json.dumps({'domains': decision.domains, 'reason': decision.reason})}\n\n"

    # 2. Run query
    result = execute_agent_query(user_query, admin_id, session_id, role)

    # 3. Stream tool traces
    if result.get("trace") and result["trace"].get("tool_traces"):
        for tt in result["trace"]["tool_traces"]:
            yield f"event: tool_call\ndata: {json.dumps(tt)}\n\n"

    # 4. Stream widget if present
    if result.get("widget"):
        yield f"event: widget\ndata: {json.dumps(result['widget'])}\n\n"

    # 5. Stream final message token chunks
    msg = result.get("response", "")
    words = msg.split(" ")
    for i in range(0, len(words), 4):
        chunk = " ".join(words[i:i+4]) + " "
        yield f"event: token\ndata: {json.dumps({'token': chunk})}\n\n"

    # 6. Stream final completion with trace
    yield f"event: done\ndata: {json.dumps({'session_id': session_id, 'trace': result.get('trace')})}\n\n"
