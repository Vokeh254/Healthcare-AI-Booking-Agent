"""WebSocket chat handler — relays messages between patient and Rasa."""
from __future__ import annotations

import asyncio
import json
from typing import Optional

import httpx
import structlog
from fastapi import APIRouter, Query, WebSocket, WebSocketDisconnect, status

from backend.auth import validate_ws_token
from backend.config import settings
from backend.metrics import active_sessions
from backend.rate_limiter import rate_limiter

log = structlog.get_logger(__name__)
router = APIRouter(tags=["websocket"])

# In-memory session store: session_id -> {patient_id, turn_count}
# Purged on session end to satisfy HIPAA Requirement 12.4
_sessions: dict[str, dict] = {}


def _purge_session(session_id: str) -> None:
    """Remove all in-memory session data for a given session_id."""
    _sessions.pop(session_id, None)
    rate_limiter.reset(session_id)
    log.info("session.purged", session_id=session_id)


@router.websocket("/ws/chat/{session_id}")
async def websocket_chat(
    websocket: WebSocket,
    session_id: str,
    token: Optional[str] = Query(default=None),
) -> None:
    """
    WebSocket endpoint for patient ↔ Rasa chat relay.

    - Validates JWT from `?token=` query parameter on connect (Req 8.3).
    - Forwards patient messages to Rasa REST webhook (Req 9.1, 9.2).
    - Streams Rasa responses back to the patient.
    - Emits typing_on/typing_off events around Rasa calls (Req 9.5).
    - Enforces per-session rate limiting: 30 msg/min (Req 11.2, 11.3).
    - Enforces max message size of 1 KB.
    - Purges session data on disconnect/timeout/goodbye (Req 3.5, 12.4).
    """
    # ── Authenticate before accepting the connection ──────────────────────────
    try:
        token_data = validate_ws_token(token)
    except Exception:
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
        log.warning("ws.auth_failed", session_id=session_id)
        return

    await websocket.accept()
    _sessions[session_id] = {
        "patient_id": token_data.patient_id,
        "turn_count": 0,
    }
    active_sessions.inc()
    log.info("ws.connected", session_id=session_id, patient_id=token_data.patient_id)

    rasa_url = f"{settings.rasa_url}/webhooks/rest/webhook"
    rasa_headers: dict[str, str] = {}
    if settings.rasa_token:
        rasa_headers["Authorization"] = f"Bearer {settings.rasa_token}"

    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            while True:
                # ── Receive message from patient (10-min inactivity timeout) ───
                try:
                    raw = await asyncio.wait_for(
                        websocket.receive_text(), timeout=600.0
                    )
                except asyncio.TimeoutError:
                    log.info("ws.session_timeout", session_id=session_id)
                    await websocket.send_json({
                        "type": "error",
                        "message": "Session timed out due to inactivity. Please start a new conversation.",
                    })
                    break

                # ── Rate limiting ──────────────────────────────────────────────
                if not rate_limiter.is_allowed(session_id):
                    await websocket.send_json({
                        "type": "error",
                        "message": "Too many messages. Please wait a moment before sending more.",
                        "code": 429,
                    })
                    log.warning("ws.rate_limited", session_id=session_id)
                    continue

                # ── Parse inbound message ──────────────────────────────────────
                try:
                    data = json.loads(raw)
                    text: str = data.get("text", "").strip()
                except (json.JSONDecodeError, AttributeError):
                    text = raw.strip()

                if not text:
                    continue

                # ── Enforce max message size (1 KB) ────────────────────────────
                if len(text.encode("utf-8")) > 1024:
                    await websocket.send_json({
                        "type": "error",
                        "message": "Message too long. Please keep messages under 1KB.",
                    })
                    continue

                # Increment turn counter
                if session_id in _sessions:
                    _sessions[session_id]["turn_count"] += 1

                # ── Typing indicator ON ────────────────────────────────────────
                await websocket.send_json({"type": "typing_on"})

                # ── Forward to Rasa ────────────────────────────────────────────
                try:
                    response = await client.post(
                        rasa_url,
                        json={"sender": session_id, "message": text},
                        headers=rasa_headers,
                    )
                    response.raise_for_status()
                    rasa_messages: list[dict] = response.json()
                except httpx.HTTPStatusError as exc:
                    log.error(
                        "ws.rasa_http_error",
                        session_id=session_id,
                        rasa_status=exc.response.status_code,
                    )
                    await websocket.send_json({"type": "typing_off"})
                    await websocket.send_json({
                        "type": "error",
                        "message": "The assistant is temporarily unavailable. Please try again shortly.",
                    })
                    continue
                except httpx.RequestError as exc:
                    log.error("ws.rasa_unreachable", session_id=session_id, error=str(exc))
                    await websocket.send_json({"type": "typing_off"})
                    await websocket.send_json({
                        "type": "error",
                        "message": "Unable to reach the assistant. Please refresh and try again.",
                    })
                    break  # Rasa is down — close gracefully (Req 9.4)

                # ── Typing indicator OFF ───────────────────────────────────────
                await websocket.send_json({"type": "typing_off"})

                # ── Stream Rasa responses to patient ───────────────────────────
                session_should_end = False
                for msg in rasa_messages:
                    if "text" in msg:
                        payload: dict = {"type": "bot_message", "text": msg["text"]}
                        if "buttons" in msg:
                            payload["buttons"] = msg["buttons"]
                        await websocket.send_json(payload)
                    elif "custom" in msg:
                        # Rich custom payloads (appointment cards, etc.)
                        await websocket.send_json({
                            "type": "appointment_card",
                            "data": msg["custom"],
                        })

                    # Detect session-ending signals from Rasa
                    if msg.get("session_end") is True:
                        session_should_end = True

                if session_should_end:
                    log.info("ws.session_end_signal", session_id=session_id)
                    break

    except WebSocketDisconnect:
        log.info("ws.client_disconnected", session_id=session_id)
    except Exception as exc:
        log.error("ws.unexpected_error", session_id=session_id, error=str(exc))
    finally:
        active_sessions.dec()
        _purge_session(session_id)
        try:
            await websocket.close()
        except Exception:
            pass
