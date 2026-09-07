import time
from collections import defaultdict, deque

from fastapi import HTTPException, status

from app.core.config import get_settings


class InMemoryRateLimiter:
    def __init__(self) -> None:
        self.events: dict[str, deque[float]] = defaultdict(deque)

    def check(self, key: str) -> None:
        settings = get_settings()
        now = time.time()
        window_start = now - settings.rate_limit_window_seconds
        bucket = self.events[key]
        while bucket and bucket[0] < window_start:
            bucket.popleft()
        if len(bucket) >= settings.rate_limit_max:
            raise HTTPException(status_code=status.HTTP_429_TOO_MANY_REQUESTS, detail="Rate limit exceeded")
        bucket.append(now)

    def reset(self) -> None:
        self.events.clear()


rate_limiter = InMemoryRateLimiter()

