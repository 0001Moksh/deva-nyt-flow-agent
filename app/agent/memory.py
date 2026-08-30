import threading
from typing import Dict, List, Optional
from collections import defaultdict
from langchain_core.messages import BaseMessage, HumanMessage, AIMessage
from app.config import settings

class SessionMemoryManager:
    def __init__(self, max_history: int = settings.MAX_SESSION_HISTORY_MESSAGES):
        self.max_history = max_history
        self._histories: Dict[str, List[BaseMessage]] = defaultdict(list)
        self._last_domains: Dict[str, List[str]] = {}
        self._lock = threading.Lock()

    def get_history(self, session_id: str) -> List[BaseMessage]:
        with self._lock:
            return list(self._histories[session_id][-self.max_history:])

    def get_last_domains(self, session_id: str) -> Optional[List[str]]:
        with self._lock:
            return self._last_domains.get(session_id)

    def set_last_domains(self, session_id: str, domains: List[str]) -> None:
        with self._lock:
            self._last_domains[session_id] = domains

    def record_turn(self, session_id: str, user_query: str, agent_response: str) -> None:
        with self._lock:
            self._histories[session_id].append(HumanMessage(content=user_query))
            self._histories[session_id].append(AIMessage(content=agent_response))
            if len(self._histories[session_id]) > self.max_history * 2:
                self._histories[session_id] = self._histories[session_id][-self.max_history:]

    def clear(self, session_id: Optional[str] = None) -> None:
        with self._lock:
            if session_id:
                self._histories.pop(session_id, None)
                self._last_domains.pop(session_id, None)
            else:
                self._histories.clear()
                self._last_domains.clear()

    def list_active_sessions(self) -> List[str]:
        with self._lock:
            return list(self._histories.keys())

session_memory = SessionMemoryManager()
