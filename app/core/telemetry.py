import logging
import threading
from typing import Dict, Any, List
from collections import deque

logger = logging.getLogger("pms.admin_agent")

_TRACES: deque = deque(maxlen=500)
_lock = threading.Lock()

PROVIDER_METRICS = {
    "Groq": {"calls": 0, "input_tokens": 0, "output_tokens": 0, "cost": 0.0, "errors": 0},
    "Gemini": {"calls": 0, "input_tokens": 0, "output_tokens": 0, "cost": 0.0, "errors": 0},
}

def append_trace(trace: Dict[str, Any]) -> None:
    with _lock:
        _TRACES.append(trace)

def get_recent_traces(n: int = 50) -> List[Dict[str, Any]]:
    with _lock:
        return list(_TRACES)[-n:]

def get_metrics_summary() -> Dict[str, Any]:
    with _lock:
        traces = list(_TRACES)
        total_calls = len(traces)
        total_tokens = sum(t.get("total_tokens", 0) for t in traces)
        total_cost = sum(t.get("estimated_cost_usd", 0.0) for t in traces)
        avg_latency = (
            sum(t.get("total_latency_ms", 0.0) for t in traces) / total_calls
            if total_calls > 0 else 0.0
        )
        return {
            "total_requests": total_calls,
            "total_tokens": total_tokens,
            "total_estimated_cost_usd": round(total_cost, 6),
            "avg_latency_ms": round(avg_latency, 2),
            "providers": PROVIDER_METRICS,
        }

def format_trace_for_log(trace: Dict[str, Any]) -> str:
    lines = [
        "=" * 60,
        "REQUEST TRACE",
        f"Request ID    : {trace.get('request_id')}",
        f"Session ID    : {trace.get('session_id')}",
        f"Admin ID      : {trace.get('admin_id')}",
        f"Route         : {', '.join(trace.get('domains') or [])}",
        f"Provider      : {trace.get('provider')}",
        f"Model         : {trace.get('model')}",
        f"Status        : {trace.get('final_status')}",
        f"Latency       : {trace.get('total_latency_ms')} ms",
        f"LLM Calls     : {trace.get('llm_calls')}",
        f"Tool Calls    : {trace.get('tool_calls')}",
        f"Input Tokens  : {trace.get('input_tokens')}",
        f"Output Tokens : {trace.get('output_tokens')}",
        f"Total Tokens  : {trace.get('total_tokens')}",
        f"Estimated Cost: ${trace.get('estimated_cost_usd', 0):.6f}",
        "Tools:",
    ]
    for t in trace.get("tool_traces") or []:
        mark = "✓" if t.get("success") else "✗"
        lines.append(f"  {mark} {t.get('tool_name')}  {t.get('latency_ms')} ms")
    lines.append("=" * 60)
    return "\n".join(lines)
