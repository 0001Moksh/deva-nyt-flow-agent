import time
import uuid
import threading
from typing import Dict, Any, Optional
from app.core.exceptions import ValidationError, SecurityError
from app.config import settings

class ConfirmationManager:
    def __init__(self, ttl_seconds: int = settings.CONFIRMATION_TTL_SECONDS):
        self.ttl_seconds = ttl_seconds
        self.pending: Dict[str, Dict[str, Any]] = {}
        self._lock = threading.Lock()

    def create(
        self,
        admin_id: str,
        operation: str,
        target: str,
        tool_name: str,
        arguments: Dict[str, Any]
    ) -> str:
        cid = f"conf_{uuid.uuid4().hex[:12]}"
        now = time.time()
        with self._lock:
            # Clean expired
            self._cleanup_expired(now)
            self.pending[cid] = {
                "admin_id": admin_id,
                "operation": operation,
                "target": target,
                "tool_name": tool_name,
                "arguments": arguments,
                "created_at": now,
                "expires_at": now + self.ttl_seconds,
            }
        return cid

    def get(self, confirmation_id: str) -> Optional[Dict[str, Any]]:
        with self._lock:
            return self.pending.get(confirmation_id)

    def validate_and_consume(self, confirmation_id: str, admin_id: str) -> Dict[str, Any]:
        now = time.time()
        with self._lock:
            entry = self.pending.get(confirmation_id)
            if not entry:
                raise ValidationError("Invalid or expired confirmation ID.")
            if entry["expires_at"] < now:
                del self.pending[confirmation_id]
                raise ValidationError("Confirmation ID has expired. Please reissue the command.")
            if entry["admin_id"] != admin_id:
                raise SecurityError("Confirmation ID was created by a different admin user.")
            del self.pending[confirmation_id]
            return entry

    def _cleanup_expired(self, now: float) -> None:
        expired = [k for k, v in self.pending.items() if v["expires_at"] < now]
        for k in expired:
            del self.pending[k]

confirmation_mgr = ConfirmationManager()
