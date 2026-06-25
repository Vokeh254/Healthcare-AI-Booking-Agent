"""Utility helpers for the Rasa Action Server."""
from __future__ import annotations

import asyncio
import time
from functools import wraps
from typing import Any, Callable, Optional

import httpx
import structlog

log = structlog.get_logger(__name__)

# Retry configuration
MAX_RETRIES = 3
BACKOFF_SECONDS = [1, 2, 4]  # exponential: 1s, 2s, 4s


async def http_with_retry(
    client: httpx.AsyncClient,
    method: str,
    url: str,
    **kwargs: Any,
) -> httpx.Response:
    """
    Make an HTTP request with automatic retry on network errors and 5xx responses.

    - Retries up to MAX_RETRIES times with exponential backoff.
    - Does NOT retry on 4xx responses (client errors — not worth retrying).
    - Raises the last exception after all retries are exhausted.
    """
    last_exc: Optional[Exception] = None

    for attempt in range(MAX_RETRIES):
        try:
            response = await getattr(client, method)(url, **kwargs)

            # Don't retry 4xx — they're client errors
            if 400 <= response.status_code < 500:
                return response

            # Retry on 5xx
            if response.status_code >= 500:
                log.warning(
                    "http.retryable_error",
                    attempt=attempt + 1,
                    status=response.status_code,
                    url=url,
                )
                last_exc = httpx.HTTPStatusError(
                    f"Server error {response.status_code}",
                    request=response.request,
                    response=response,
                )
                if attempt < MAX_RETRIES - 1:
                    await asyncio.sleep(BACKOFF_SECONDS[attempt])
                continue

            return response

        except httpx.RequestError as exc:
            log.warning(
                "http.request_error",
                attempt=attempt + 1,
                error=str(exc),
                url=url,
            )
            last_exc = exc
            if attempt < MAX_RETRIES - 1:
                await asyncio.sleep(BACKOFF_SECONDS[attempt])

    raise last_exc or RuntimeError(f"All {MAX_RETRIES} retries exhausted for {url}")


def log_action(func: Callable) -> Callable:
    """
    Decorator that emits a structured log entry for every action execution.
    Logs: action_name, session_id, status, duration_ms, timestamp.
    """
    @wraps(func)
    async def wrapper(self, dispatcher, tracker, domain):
        action_name = getattr(self, "name", lambda: func.__name__)()
        session_id = tracker.sender_id
        start = time.perf_counter()
        status = "success"
        try:
            result = await func(self, dispatcher, tracker, domain)
            return result
        except Exception as exc:
            status = "error"
            log.error(
                "action.error",
                action_name=action_name,
                session_id=session_id,
                error=str(exc),
            )
            raise
        finally:
            duration_ms = round((time.perf_counter() - start) * 1000, 2)
            log.info(
                "action.executed",
                action_name=action_name,
                session_id=session_id,
                status=status,
                duration_ms=duration_ms,
            )
    return wrapper


def normalise_date_entity(raw: str) -> str:
    """
    Normalise a date string from various formats to ISO 8601 (YYYY-MM-DD).
    Falls back to the original string if parsing fails.
    """
    from dateutil.parser import parse as dateutil_parse
    from datetime import date
    try:
        parsed = dateutil_parse(raw, default=None)
        return parsed.date().isoformat()
    except Exception:
        return raw
