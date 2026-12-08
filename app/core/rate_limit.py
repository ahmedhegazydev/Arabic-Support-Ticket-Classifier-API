import hashlib
import math
import time
from functools import lru_cache

from fastapi import Header, HTTPException, status
from limits import parse, storage, strategies

from app.core.settings import settings


@lru_cache(maxsize=1)
def _limiter() -> strategies.MovingWindowRateLimiter:
    # "memory://" counts inside this process only. With several instances
    # (Cloud Run), point RATE_LIMIT_STORAGE_URI at a shared Redis instead.
    return strategies.MovingWindowRateLimiter(
        storage.storage_from_string(settings.RATE_LIMIT_STORAGE_URI)
    )


def rate_limit(x_api_key: str | None = Header(default=None)) -> None:
    """Allow each API key RATE_LIMIT requests; answer 429 beyond that."""
    limit = parse(settings.RATE_LIMIT)
    # Count per client without keeping the raw key in the limiter storage.
    client = hashlib.sha256((x_api_key or "").encode()).hexdigest()[:16]

    if _limiter().hit(limit, "api", client):
        return

    reset_at = _limiter().get_window_stats(limit, "api", client).reset_time
    retry_after = max(1, math.ceil(reset_at - time.time()))
    raise HTTPException(
        status_code=status.HTTP_429_TOO_MANY_REQUESTS,
        detail="Too many requests",
        headers={"Retry-After": str(retry_after)},
    )
