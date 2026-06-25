"""Notify router — SMS dispatch via Africa's Talking."""
from __future__ import annotations

import structlog
import httpx
from fastapi import APIRouter, Depends, HTTPException, status

from backend.auth import TokenData, get_current_user
from backend.config import settings
from backend.models import SMSNotifyRequest

log = structlog.get_logger(__name__)
router = APIRouter(prefix="/api/notify", tags=["notify"])

# SMS templates
_TEMPLATES: dict[str, str] = {
    "booking_confirm": (
        "Your appointment (Ref: {appointment_id}) with {doctor_name} "
        "on {date} at {time} has been confirmed."
    ),
    "cancellation": (
        "Your appointment (Ref: {appointment_id}) has been cancelled. "
        "Contact us if you need to rebook."
    ),
    "reschedule_confirm": (
        "Your appointment (Ref: {appointment_id}) has been rescheduled to "
        "{new_date} at {new_time}."
    ),
}


@router.post("/sms", status_code=status.HTTP_204_NO_CONTENT)
async def send_sms(
    body: SMSNotifyRequest,
) -> None:
    """
    Dispatch an SMS notification via Africa's Talking.

    This endpoint is called by the Action Server (internal service call).
    Failures are logged but never raise — SMS is fire-and-forget.
    """
    template = _TEMPLATES.get(body.template)
    if not template:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Unknown SMS template: {body.template}",
        )

    try:
        message = template.format(**body.vars)
    except KeyError as exc:
        log.error("sms.template_format_error", template=body.template, missing_key=str(exc))
        return  # Don't fail the request — SMS is best-effort

    if not settings.africastalking_api_key:
        log.warning("sms.api_key_not_configured")
        return

    try:
        async with httpx.AsyncClient(timeout=httpx.Timeout(10.0)) as client:
            response = await client.post(
                "https://api.africastalking.com/version1/messaging",
                data={
                    "username": settings.africastalking_username,
                    "to": body.phone,  # phone is already masked in logs by PII filter
                    "message": message,
                },
                headers={
                    "apiKey": settings.africastalking_api_key,
                    "Accept": "application/json",
                },
            )
            if response.status_code not in (200, 201):
                log.error("sms.africastalking_error", status=response.status_code, template=body.template)
            else:
                log.info("sms.sent", template=body.template)
    except httpx.RequestError as exc:
        log.error("sms.network_error", template=body.template, error=str(exc))
