import time
import threading
from collections import defaultdict
from app.core.exceptions import RateLimitError
from app.config import settings

class SlidingWindowRateLimiter:
    def __init__(self, max_per_minute: int = 60, window_sec: float = 60.0):
        self.max_per_minute = max_per_minute
        self.window_sec = window_sec
        self.requests = defaultdict(list)
        self._lock = threading.Lock()

    def check(self, key: str) -> None:
        if not key:
            return
        now = time.time()
        with self._lock:
            # Filter out timestamps outside window
            timestamps = [t for t in self.requests[key] if now - t < self.window_sec]
            if len(timestamps) >= self.max_per_minute:
                raise RateLimitError(
                    f"Rate limit of {self.max_per_minute} req/min exceeded for {key}."
                )
            timestamps.append(now)
            self.requests[key] = timestamps

    def get_remaining(self, key: str) -> int:
        if not key:
            return self.max_per_minute
        now = time.time()
        with self._lock:
            timestamps = [t for t in self.requests[key] if now - t < self.window_sec]
            return max(0, self.max_per_minute - len(timestamps))

# Global rate limiters
request_limiter = SlidingWindowRateLimiter(max_per_minute=settings.MAX_REQUESTS_PER_MINUTE)
session_limiter = SlidingWindowRateLimiter(max_per_minute=settings.MAX_SESSION_REQUESTS_PER_MINUTE)
