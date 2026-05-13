"""
Idempotency Middleware
======================
Prevents duplicate POST mutations when Streamlit re-runs or the user
double-clicks a button.

How it works
------------
1. The client sends an ``Idempotency-Key: <uuid>`` header with every
   mutating POST request.
2. The middleware checks an in-memory cache keyed by ``{user_id}:{key}``.
   - Cache HIT  → return the stored response immediately (HTTP 200/201)
     without touching any business logic.
   - Cache MISS → forward to the handler, cache the response if 2xx.
3. Keys expire after ``TTL_SECONDS`` (default 24 h).

Scope
-----
Only POST requests are intercepted.  GET / DELETE / PATCH are naturally
idempotent (or intentionally re-executable) and are left untouched.

Thread-safety
-------------
The in-memory dict is protected by a threading.Lock so it is safe with
uvicorn's default threaded workers.  For multi-process or multi-replica
deployments, swap the store for Redis.
"""

from __future__ import annotations

import json
import threading
import time
from typing import Any, Optional

import jwt
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse, Response

# ---------------------------------------------------------------------------
# In-memory store
# ---------------------------------------------------------------------------

TTL_SECONDS = 86_400  # 24 hours

_store: dict[str, dict[str, Any]] = {}
_lock  = threading.Lock()


def _prune() -> None:
    """Remove expired entries.  Called lazily on each write."""
    now = time.monotonic()
    expired = [k for k, v in _store.items() if now - v["ts"] > TTL_SECONDS]
    for k in expired:
        del _store[k]


def _get(cache_key: str) -> Optional[dict]:
    with _lock:
        entry = _store.get(cache_key)
        if entry is None:
            return None
        if time.monotonic() - entry["ts"] > TTL_SECONDS:
            del _store[cache_key]
            return None
        return entry


def _put(cache_key: str, status_code: int, body: bytes, media_type: str) -> None:
    with _lock:
        _prune()
        _store[cache_key] = {
            "ts":         time.monotonic(),
            "status_code": status_code,
            "body":        body,
            "media_type":  media_type,
        }


# ---------------------------------------------------------------------------
# JWT helper (mirror of deps.py, without DB)
# ---------------------------------------------------------------------------

def _extract_user_id(authorization: str, secret: str, algorithm: str) -> str:
    """Return the 'sub' claim from the Bearer token, or '' on failure."""
    if not authorization.startswith("Bearer "):
        return ""
    try:
        token   = authorization[7:]
        payload = jwt.decode(token, secret, algorithms=[algorithm])
        return str(payload.get("sub", ""))
    except Exception:
        return ""


# ---------------------------------------------------------------------------
# Middleware
# ---------------------------------------------------------------------------

class IdempotencyMiddleware(BaseHTTPMiddleware):
    """
    Attach to the FastAPI app with::

        app.add_middleware(IdempotencyMiddleware,
                           secret=settings.secret_key.get_secret_value(),
                           algorithm=settings.algorithm)
    """

    def __init__(self, app, secret: str, algorithm: str = "HS256") -> None:
        super().__init__(app)
        self._secret    = secret
        self._algorithm = algorithm

    async def dispatch(self, request: Request, call_next):
        # Only intercept POST (mutations).  GETs / DELETEs / PATCHes are skipped.
        if request.method != "POST":
            return await call_next(request)

        idem_key = request.headers.get("Idempotency-Key", "").strip()
        if not idem_key:
            return await call_next(request)  # key not provided → pass through

        # Scope the key to the authenticated user so keys can't be replayed
        # across different accounts.
        user_id   = _extract_user_id(
            request.headers.get("Authorization", ""),
            self._secret,
            self._algorithm,
        )
        cache_key = f"{user_id}:{idem_key}"

        # ── Cache HIT ────────────────────────────────────────────────────────
        cached = _get(cache_key)
        if cached is not None:
            return Response(
                content    = cached["body"],
                status_code= cached["status_code"],
                media_type = cached["media_type"],
                headers    = {"X-Idempotency-Replayed": "true"},
            )

        # ── Cache MISS → forward to handler ──────────────────────────────────
        response = await call_next(request)

        # Only cache successful responses (2xx).
        # Errors (4xx/5xx) are not cached so the client can retry after fixing
        # the problem.
        if 200 <= response.status_code < 300:
            body = b""
            async for chunk in response.body_iterator:
                body += chunk

            _put(cache_key, response.status_code, body,
                 response.media_type or "application/json")

            # Re-build a complete response (body_iterator is exhausted)
            return Response(
                content    = body,
                status_code= response.status_code,
                media_type = response.media_type,
                headers    = {
                    k: v for k, v in response.headers.items()
                    if k.lower() != "content-length"   # length will be recalculated
                },
            )

        return response
