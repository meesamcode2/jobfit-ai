"""Limits for the endpoints that cost language-model credit, and safe HTTP headers."""
import time
from collections import defaultdict, deque

from fastapi import HTTPException, Request

PER_VISITOR, EVERYONE, WINDOW = 8, 25, 60
_visits: dict[str, deque] = defaultdict(deque)


def _take(key: str, limit: int, now: float) -> bool:
    times = _visits[key]
    while times and times[0] < now - WINDOW:
        times.popleft()
    if len(times) >= limit:
        return False
    times.append(now)
    return True


def ai_limit(request: Request) -> None:
    """FastAPI dependency: 8 AI requests a minute per visitor, 25 for everyone."""
    now = time.monotonic()
    if len(_visits) > 5000:
        for key in [k for k, v in _visits.items() if not v or v[-1] < now - WINDOW]:
            del _visits[key]
    forwarded = request.headers.get("x-forwarded-for", "").split(",")[0].strip()
    visitor = forwarded or (request.client.host if request.client else "unknown")
    if not _take(f"ip:{visitor}", PER_VISITOR, now) or not _take("all", EVERYONE, now):
        raise HTTPException(429, "Too many AI requests right now. Try again in a minute.")


async def safe_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["X-Frame-Options"] = "DENY"
    if request.url.path.startswith("/api/"):
        response.headers["Cache-Control"] = "no-store"
    elif not request.url.path.startswith(("/docs", "/redoc")):  # the API docs load scripts from a CDN
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; img-src 'self' data:; object-src 'none'; base-uri 'none'; form-action 'self'; frame-ancestors 'none'")
        response.headers["Cache-Control"] = "no-cache"  # always check for a newer version after a deploy
    return response
