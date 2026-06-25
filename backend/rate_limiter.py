"""Per-session WebSocket rate limiter — fixed window counter algorithm."""
from __future__ import annotations
import time
from collections import defaultdict
from dataclasses import dataclass, field
from threading import Lock

RATE_LIMIT_MAX = 30           # messages allowed per window
RATE_LIMIT_WINDOW_SECS = 60   # sliding window duration in seconds


@dataclass
class _BucketState:
    count: int = 0
    window_start: float = field(default_factory=time.monotonic)


class RateLimiter:
    """
    Thread-safe in-memory rate limiter using a fixed window counter.

    Allows up to RATE_LIMIT_MAX messages per RATE_LIMIT_WINDOW_SECS
    per session_id. The 31st message within a window returns False.
    After the window resets, messages are accepted again.
    """

    def __init__(
        self,
        max_messages: int = RATE_LIMIT_MAX,
        window_secs: float = RATE_LIMIT_WINDOW_SECS,
    ) -> None:
        self._max = max_messages
        self._window = window_secs
        self._buckets: dict[str, _BucketState] = defaultdict(_BucketState)
        self._lock = Lock()

    def is_allowed(self, session_id: str) -> bool:
        """
        Check whether a message from the given session is within rate limits.

        Returns True if the message is allowed, False if rate limit exceeded.
        Increments the counter for allowed messages.
        """
        now = time.monotonic()
        with self._lock:
            bucket = self._buckets[session_id]
            # Reset window if expired
            if now - bucket.window_start >= self._window:
                bucket.count = 0
                bucket.window_start = now
            # Check limit
            if bucket.count >= self._max:
                return False
            bucket.count += 1
            return True

    def reset(self, session_id: str) -> None:
        """Remove a session from the rate limiter (call on session end)."""
        with self._lock:
            self._buckets.pop(session_id, None)


# Module-level singleton used by the WebSocket handler
rate_limiter = RateLimiter()
