"""
A tiny "sliding window" rate limiter: at most LIMIT calls in any WINDOW seconds.

How it works: remember the timestamp of each accepted call. On a new call, forget the
timestamps older than WINDOW; if LIMIT are still left, refuse (HTTP 429) and tell the
client how many seconds until the oldest one expires.

The limit is GLOBAL (shared by every browser tab / client), because its purpose is to
protect the Groq quota, not to be fair between users. It lives in memory: restarting the
server resets it, and it would not be shared between several server processes.
"""
import threading
import time
from collections import deque

from fastapi import HTTPException


class RateLimiter:
    def __init__(self, limit: int, window: float = 60.0):
        self.limit, self.window = limit, window
        self.calls: deque[float] = deque()
        self.lock = threading.Lock()   # FastAPI may handle requests in parallel threads

    def _forget_old(self, now: float) -> None:
        while self.calls and now - self.calls[0] >= self.window:
            self.calls.popleft()

    def status(self) -> dict:
        with self.lock:
            now = time.monotonic()
            self._forget_old(now)
            reset = self.window - (now - self.calls[0]) if self.calls else 0
            return {"limit": self.limit, "window_seconds": int(self.window),
                    "remaining": self.limit - len(self.calls), "reset_seconds": round(reset, 1)}

    def hit(self) -> dict:
        """Count one call, or raise HTTP 429 if the limit is reached."""
        with self.lock:
            now = time.monotonic()
            self._forget_old(now)
            if len(self.calls) >= self.limit:
                retry = int(self.window - (now - self.calls[0])) + 1
                raise HTTPException(
                    status_code=429,
                    detail=f"Rate limit reached: {self.limit} calls per {int(self.window)}s. Retry in {retry}s.",
                    headers={"Retry-After": str(retry)},
                )
            self.calls.append(now)
        return self.status()

    def headers(self) -> dict:
        s = self.status()
        return {"X-RateLimit-Limit": str(s["limit"]), "X-RateLimit-Remaining": str(s["remaining"])}
