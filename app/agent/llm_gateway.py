import time
import uuid
import json
import threading
from typing import List, Tuple, Any, Dict, Optional
from langchain_core.messages import BaseMessage, AIMessage, HumanMessage, SystemMessage, ToolMessage
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.outputs import ChatResult, ChatGeneration
from pydantic import Field
import litellm
from app.config import settings
from app.core.exceptions import NonRetryableProviderError
from app.core.telemetry import PROVIDER_METRICS, _lock

class CircuitBreaker:
    def __init__(self, failure_threshold: int = 5, cooldown_sec: float = 60.0):
        self.failure_threshold = failure_threshold
        self.cooldown_sec = cooldown_sec
        self.failures = 0
        self.open_until = 0.0
        self._lock = threading.Lock()

    def record_success(self):
        with self._lock:
            self.failures = 0
            self.open_until = 0.0

    def record_failure(self):
        with self._lock:
            self.failures += 1
            if self.failures >= self.failure_threshold:
                self.open_until = time.time() + self.cooldown_sec

    def allow(self) -> bool:
        with self._lock:
            return time.time() >= self.open_until

_groq_breaker = CircuitBreaker()
_gemini_breaker = CircuitBreaker()

def _convert_messages_for_litellm(messages: List[BaseMessage]) -> List[Dict[str, Any]]:
    formatted = []
    for m in messages:
        if isinstance(m, SystemMessage):
            formatted.append({"role": "system", "content": m.content})
        elif isinstance(m, HumanMessage):
            formatted.append({"role": "user", "content": m.content})
        elif isinstance(m, ToolMessage):
            formatted.append({
                "role": "tool",
                "tool_call_id": m.tool_call_id,
                "content": str(m.content)
            })
        elif isinstance(m, AIMessage):
            msg_dict: Dict[str, Any] = {"role": "assistant", "content": m.content or ""}
            if getattr(m, "tool_calls", None):
                msg_dict["tool_calls"] = [
                    {
                        "id": tc.get("id", str(uuid.uuid4())),
                        "type": "function",
                        "function": {
                            "name": tc["name"],
                            "arguments": json.dumps(tc.get("args", {})) if isinstance(tc.get("args"), dict) else str(tc.get("args", "{}"))
                        }
                    }
                    for tc in m.tool_calls
                ]
            formatted.append(msg_dict)
    return formatted

def _convert_tools_for_litellm(tools: List[Any]) -> List[Dict[str, Any]]:
    formatted = []
    for t in tools:
        if hasattr(t, "name") and hasattr(t, "description"):
            # LangChain structured tool
            parameters = {}
            if hasattr(t, "args_schema") and t.args_schema:
                try:
                    parameters = t.args_schema.model_json_schema()
                except Exception:
                    parameters = {"type": "object", "properties": {}}
            formatted.append({
                "type": "function",
                "function": {
                    "name": t.name,
                    "description": t.description,
                    "parameters": parameters,
                }
            })
        elif isinstance(t, dict):
            formatted.append(t)
    return formatted

class LiteLLMChatModel(BaseChatModel):
    model_name: str
    api_key: Optional[str] = None
    temperature: float = 0.1
    max_tokens: int = 2000
    timeout: int = 60
    bound_tools: List[Any] = Field(default_factory=list)

    @property
    def _llm_type(self) -> str:
        return "litellm_chat_model"

    def bind_tools(self, tools: List[Any], **kwargs: Any) -> "LiteLLMChatModel":
        return LiteLLMChatModel(
            model_name=self.model_name,
            api_key=self.api_key,
            temperature=self.temperature,
            max_tokens=self.max_tokens,
            timeout=self.timeout,
            bound_tools=tools,
        )

    def _generate(self, messages: List[BaseMessage], stop: Optional[List[str]] = None, **kwargs: Any) -> ChatResult:
        litellm_messages = _convert_messages_for_litellm(messages)
        kwargs_to_pass: Dict[str, Any] = {
            "model": self.model_name,
            "messages": litellm_messages,
            "api_key": self.api_key,
            "timeout": self.timeout,
        }
        if self.bound_tools:
            kwargs_to_pass["tools"] = _convert_tools_for_litellm(self.bound_tools)

        response = litellm.completion(**kwargs_to_pass)
        choice = response.choices[0]
        msg = choice.message
        content = msg.content or ""

        tool_calls = []
        if getattr(msg, "tool_calls", None):
            for tc in msg.tool_calls:
                args_raw = tc.function.arguments
                if isinstance(args_raw, str):
                    try:
                        args = json.loads(args_raw)
                    except Exception:
                        args = {}
                else:
                    args = args_raw or {}
                tool_calls.append({
                    "name": tc.function.name,
                    "args": args,
                    "id": tc.id or str(uuid.uuid4())
                })

        usage = getattr(response, "usage", None)
        inp = getattr(usage, "prompt_tokens", 0) if usage else 0
        out = getattr(usage, "completion_tokens", 0) if usage else 0

        ai_msg = AIMessage(
            content=content,
            tool_calls=tool_calls,
            usage_metadata={"input_tokens": inp, "output_tokens": out, "total_tokens": inp + out}
        )
        return ChatResult(generations=[ChatGeneration(message=ai_msg)])

def _estimate_cost(model: str, inp: int, out: int) -> float:
    rates = settings.MODEL_PRICING.get(model, {"input": 0.05, "output": 0.20})
    return (inp / 1_000_000) * rates["input"] + (out / 1_000_000) * rates["output"]

class ProductionFallbackLLM:
    def __init__(self, models: List[Tuple[str, Any]]):
        self.models = models

    def bind_tools(self, tools: list):
        bound = []
        for name, llm in self.models:
            if llm is None:
                continue
            bound.append((name, llm.bind_tools(tools)))
        if not bound:
            raise RuntimeError("No LLM providers available")
        return ProductionFallbackLLM(bound)

    def invoke(self, messages: list, **kwargs) -> Any:
        last_error = None
        for provider_name, llm in self.models:
            if llm is None:
                continue
            breaker = _groq_breaker if provider_name.lower() == "groq" else _gemini_breaker
            if not breaker.allow():
                continue
            try:
                start = time.perf_counter()
                chat_result = llm._generate(messages, **kwargs)
                response = chat_result.generations[0].message
                elapsed = time.perf_counter() - start

                inp = 0
                out = 0
                if getattr(response, "usage_metadata", None):
                    inp = response.usage_metadata.get("input_tokens", 0)
                    out = response.usage_metadata.get("output_tokens", 0)

                model_name = getattr(llm, "model_name", "") or provider_name
                cost = _estimate_cost(model_name, inp, out)

                if not getattr(response, "response_metadata", None):
                    response.response_metadata = {}
                response.response_metadata.update({
                    "selected_provider": provider_name,
                    "response_time": elapsed,
                    "input_tokens": inp,
                    "output_tokens": out,
                    "estimated_cost_usd": cost,
                    "model": model_name,
                })

                if hasattr(response, "content") and isinstance(response.content, str):
                    cl = response.content.lower()
                    if any(p in cl for p in ("password_hash", "encrypted_app_password", "groq_key", "gemini_key")):
                        response.content = "⚠️ [SECURITY] Response blocked – sensitive credential pattern detected."

                breaker.record_success()
                with _lock:
                    PROVIDER_METRICS[provider_name]["calls"] += 1
                    PROVIDER_METRICS[provider_name]["input_tokens"] += inp
                    PROVIDER_METRICS[provider_name]["output_tokens"] += out
                    PROVIDER_METRICS[provider_name]["cost"] += cost
                return response
            except Exception as exc:
                breaker.record_failure()
                last_error = exc
                with _lock:
                    PROVIDER_METRICS[provider_name]["errors"] += 1
                if "maximum number of items is 128" in str(exc):
                    raise NonRetryableProviderError(str(exc)) from exc
                continue
        raise RuntimeError(f"All LLM providers failed. Last error: {last_error}") from last_error

def get_base_llm() -> ProductionFallbackLLM:
    providers = []
    if settings.GROQ_API_KEY:
        providers.append(("Groq", LiteLLMChatModel(
            model_name=settings.GROQ_MODEL,
            api_key=settings.GROQ_API_KEY,
            temperature=0.1,
            max_tokens=2000,
            timeout=60
        )))
    if settings.GEMINI_API_KEY:
        providers.append(("Gemini", LiteLLMChatModel(
            model_name=settings.GEMINI_MODEL,
            api_key=settings.GEMINI_API_KEY,
            temperature=0.1,
            max_tokens=2000,
            timeout=60
        )))
    if not providers:
        raise RuntimeError("No LLM API keys configured in settings.")
    return ProductionFallbackLLM(providers)
