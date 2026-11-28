import threading
import time
from collections import defaultdict, deque

from fastapi import HTTPException, Request, status

from .config import settings

# Simple per-process sliding window. Good enough for one container and for
# teaching; a multi-instance deployment needs Redis or an API gateway instead.
_hits: dict[str, deque[float]] = defaultdict(deque)
_lock = threading.Lock()


def rate_limit(bucket: str):
    def dependency(request: Request) -> None:
        if not settings.rate_limit_enabled:
            return

        client = request.client.host if request.client else "unknown"
        key = f"{bucket}:{client}"
        window = 60.0
        now = time.monotonic()

        with _lock:
            hits = _hits[key]
            while hits and now - hits[0] >= window:
                hits.popleft()
            if len(hits) >= settings.auth_rate_limit_per_minute:
                retry_after = max(1, int(window - (now - hits[0])))
                raise HTTPException(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    detail="Too many attempts. Try again in a minute.",
                    headers={"Retry-After": str(retry_after)},
                )
            hits.append(now)

    return dependency


def reset_rate_limits() -> None:
    """Used by tests so one test cannot exhaust another test's budget."""
    with _lock:
        _hits.clear()
