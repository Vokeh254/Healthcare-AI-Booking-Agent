"""Rasa custom actions for the Healthcare Booking Agent."""
from __future__ import annotations

import asyncio
import os
from typing import Any, Dict, List, Optional, Text

import httpx
import structlog
from rasa_sdk import Action, Tracker
from rasa_sdk.events import SlotSet, SessionStarted, ActionExecuted, AllSlotsReset
from rasa_sdk.executor import CollectingDispatcher

from action_server.utils import http_with_retry, log_action, normalise_date_entity

log = structlog.get_logger(__name__)

BACKEND_URL = os.environ.get("BACKEND_URL", "http://backend:8000")
SERVICE_TOKEN = os.environ.get("RASA_TOKEN", "")

_HEADERS = {"X-Service-Token": SERVICE_TOKEN} if SERVICE_TOKEN else {}

# HTTP client config — 5s timeout per call before retries
_CLIENT_TIMEOUT = httpx.Timeout(5.0)


# ─── ActionSessionStart ──────────────────────────────────────────────────────

class ActionSessionStart(Action):
    """Initialise a new conversation session."""

    def name(self) -> Text:
        return "action_session_start"

    async def run(
        self,
        dispatcher: CollectingDispatcher,
        tracker: Tracker,
        domain: Dict[Text, Any],
    ) -> List[Dict[Text, Any]]:
        events: list = [SessionStarted(), ActionExecuted("action_listen")]
        dispatcher.utter_message(response="utter_session_start")
        return events


# ─── ActionCheckAvailability ─────────────────────────────────────────────────

class ActionCheckAvailability(Action):
    """Check available appointment slots and present quick-reply options."""

    def name(self) -> Text:
        return "action_check_availability"

    @log_action
    async def run(
        self,
        dispatcher: CollectingDispatcher,
        tracker: Tracker,
        domain: Dict[Text, Any],
    ) -> List[Dict[Text, Any]]:
        specialty = tracker.get_slot("specialty")
        doctor_name = tracker.get_slot("doctor_name")
        date_raw = tracker.get_slot("appointment_date")
        date = normalise_date_entity(date_raw) if date_raw else None

        params: dict = {}
        if specialty:
            params["specialty"] = specialty
        if date:
            params["date_from"] = date
            params["date_to"] = date

        try:
            async with httpx.AsyncClient(timeout=_CLIENT_TIMEOUT) as client:
                response = await http_with_retry(
                    client, "get",
                    f"{BACKEND_URL}/api/slots",
                    params=params,
                    headers=_HEADERS,
                )
        except Exception as exc:
            log.error("action.check_availability.backend_error", error=str(exc))
            dispatcher.utter_message(
                text="I'm sorry, I couldn't check availability right now. Please try again shortly."
            )
            return []

        if response.status_code != 200:
            dispatcher.utter_message(text="Unable to retrieve availability at this time.")
            return []

        slots_data: list = response.json()

        if not slots_data:
            dispatcher.utter_message(response="utter_no_availability")
            return []

        # Present up to 5 slots as quick-reply buttons
        shown = slots_data[:5]
        buttons = []
        for slot in shown:
            from datetime import datetime
            start_dt = datetime.fromisoformat(slot["start_time"].replace("Z", "+00:00"))
            label = f"{slot['doctor_name']} — {start_dt.strftime('%a %d %b, %I:%M %p')}"
            payload = (
                f'/book_appointment{{"doctor_name": "{slot["doctor_name"]}", '
                f'"appointment_date": "{start_dt.date().isoformat()}", '
                f'"appointment_time": "{start_dt.strftime("%H:%M")}", '
                f'"slot_id": "{slot["id"]}"}}'
            )
            buttons.append({"title": label, "payload": payload})

        dispatcher.utter_message(
            text="Here are the available slots:",
            buttons=buttons,
        )
        return []


# ─── ActionFetchPatientRecord ────────────────────────────────────────────────

class ActionFetchPatientRecord(Action):
    """Look up a patient record by phone number and pre-fill slots."""

    def name(self) -> Text:
        return "action_fetch_patient_record"

    @log_action
    async def run(
        self,
        dispatcher: CollectingDispatcher,
        tracker: Tracker,
        domain: Dict[Text, Any],
    ) -> List[Dict[Text, Any]]:
        phone = tracker.get_slot("phone_number")
        if not phone:
            return []

        try:
            async with httpx.AsyncClient(timeout=_CLIENT_TIMEOUT) as client:
                response = await http_with_retry(
                    client, "get",
                    f"{BACKEND_URL}/api/patients",
                    params={"phone": phone},
                    headers=_HEADERS,
                )
        except Exception as exc:
            log.error("action.fetch_patient.backend_error", error=str(exc))
            return []

        if response.status_code == 200:
            patient = response.json()
            return [
                SlotSet("patient_id", patient["id"]),
                SlotSet("patient_name", patient["name"]),
            ]
        elif response.status_code == 404:
            # New patient — continue to registration
            log.info("action.fetch_patient.not_found")
        return []


# ─── ActionBookAppointment ───────────────────────────────────────────────────

class ActionBookAppointment(Action):
    """Create an appointment via the backend REST API."""

    def name(self) -> Text:
        return "action_book_appointment"

    @log_action
    async def run(
        self,
        dispatcher: CollectingDispatcher,
        tracker: Tracker,
        domain: Dict[Text, Any],
    ) -> List[Dict[Text, Any]]:
        patient_id = tracker.get_slot("patient_id")
        doctor_name = tracker.get_slot("doctor_name")
        appointment_date = tracker.get_slot("appointment_date")
        appointment_time = tracker.get_slot("appointment_time")
        appointment_type = tracker.get_slot("appointment_type") or "consultation"
        specialty = tracker.get_slot("specialty")

        # Validate required slots
        if not all([patient_id, appointment_date, appointment_time]):
            dispatcher.utter_message(
                text="I'm missing some booking details. Could you please confirm your name and preferred time?"
            )
            return []

        # Find matching slot from backend
        params: dict = {}
        if specialty:
            params["specialty"] = specialty
        if appointment_date:
            params["date_from"] = normalise_date_entity(appointment_date)
            params["date_to"] = normalise_date_entity(appointment_date)

        slot_id = tracker.get_slot("slot_id") if hasattr(tracker, "get_slot") else None

        # If no pre-selected slot_id, look up by date/specialty
        if not slot_id:
            try:
                async with httpx.AsyncClient(timeout=_CLIENT_TIMEOUT) as client:
                    slots_resp = await http_with_retry(
                        client, "get",
                        f"{BACKEND_URL}/api/slots",
                        params=params,
                        headers=_HEADERS,
                    )
                    if slots_resp.status_code == 200 and slots_resp.json():
                        slot_id = slots_resp.json()[0]["id"]
                        doctor_id = slots_resp.json()[0]["doctor_id"]
                    else:
                        dispatcher.utter_message(response="utter_no_availability")
                        return []
            except Exception as exc:
                log.error("action.book.slot_lookup_failed", error=str(exc))
                dispatcher.utter_message(response="utter_booking_failed")
                return []
        else:
            # Get doctor_id from slot
            try:
                async with httpx.AsyncClient(timeout=_CLIENT_TIMEOUT) as client:
                    slots_resp = await http_with_retry(
                        client, "get",
                        f"{BACKEND_URL}/api/slots",
                        params=params,
                        headers=_HEADERS,
                    )
                    doctor_id = slots_resp.json()[0]["doctor_id"] if slots_resp.json() else "unknown"
            except Exception:
                doctor_id = "unknown"

        payload = {
            "patient_id": patient_id,
            "doctor_id": doctor_id,
            "slot_id": slot_id,
            "appointment_type": appointment_type,
        }

        try:
            async with httpx.AsyncClient(timeout=_CLIENT_TIMEOUT) as client:
                response = await http_with_retry(
                    client, "post",
                    f"{BACKEND_URL}/api/appointments",
                    json=payload,
                    headers=_HEADERS,
                )
        except Exception as exc:
            log.error("action.book.backend_unreachable", error=str(exc))
            dispatcher.utter_message(
                text="I'm sorry, I wasn't able to complete your booking right now. "
                     "Please try again or contact the clinic directly."
            )
            return []

        if response.status_code == 201:
            appt = response.json()
            appt_id = appt["id"]
            # Fire-and-forget SMS
            asyncio.create_task(
                _send_sms_notification(
                    phone=tracker.get_slot("phone_number"),
                    template="booking_confirm",
                    vars={
                        "appointment_id": appt_id,
                        "doctor_name": doctor_name or "your doctor",
                        "date": appointment_date,
                        "time": appointment_time,
                    },
                )
            )
            dispatcher.utter_message(
                response="utter_booking_success",
                appointment_id=appt_id,
            )
            return [SlotSet("appointment_id", appt_id), SlotSet("confirmed", False)]

        elif response.status_code == 409:
            dispatcher.utter_message(
                text="I'm sorry, that slot was just taken by someone else. "
                     "Let me show you the next available times."
            )
            return []

        else:
            log.error("action.book.unexpected_status", status=response.status_code)
            dispatcher.utter_message(response="utter_booking_failed")
            return []


# ─── ActionRescheduleAppointment ─────────────────────────────────────────────

class ActionRescheduleAppointment(Action):
    """Reschedule an existing appointment."""

    def name(self) -> Text:
        return "action_reschedule_appointment"

    @log_action
    async def run(
        self,
        dispatcher: CollectingDispatcher,
        tracker: Tracker,
        domain: Dict[Text, Any],
    ) -> List[Dict[Text, Any]]:
        appointment_id = tracker.get_slot("appointment_id")
        new_date = tracker.get_slot("new_date")
        new_time = tracker.get_slot("new_time")
        specialty = tracker.get_slot("specialty")

        if not appointment_id:
            dispatcher.utter_message(response="utter_ask_appointment_id")
            return []

        # Find a slot matching the new requested date
        params: dict = {}
        if new_date:
            norm_date = normalise_date_entity(new_date)
            params["date_from"] = norm_date
            params["date_to"] = norm_date
        if specialty:
            params["specialty"] = specialty

        new_slot_id: Optional[str] = None
        try:
            async with httpx.AsyncClient(timeout=_CLIENT_TIMEOUT) as client:
                slots_resp = await http_with_retry(
                    client, "get",
                    f"{BACKEND_URL}/api/slots",
                    params=params,
                    headers=_HEADERS,
                )
                if slots_resp.status_code == 200 and slots_resp.json():
                    new_slot_id = slots_resp.json()[0]["id"]
                else:
                    dispatcher.utter_message(response="utter_no_availability")
                    return []
        except Exception as exc:
            log.error("action.reschedule.slot_lookup_failed", error=str(exc))
            dispatcher.utter_message(response="utter_booking_failed")
            return []

        try:
            async with httpx.AsyncClient(timeout=_CLIENT_TIMEOUT) as client:
                response = await http_with_retry(
                    client, "patch",
                    f"{BACKEND_URL}/api/appointments/{appointment_id}",
                    json={"new_slot_id": new_slot_id},
                    headers=_HEADERS,
                )
        except Exception as exc:
            log.error("action.reschedule.backend_error", error=str(exc))
            dispatcher.utter_message(response="utter_booking_failed")
            return []

        if response.status_code == 200:
            asyncio.create_task(
                _send_sms_notification(
                    phone=tracker.get_slot("phone_number"),
                    template="reschedule_confirm",
                    vars={
                        "appointment_id": appointment_id,
                        "new_date": new_date,
                        "new_time": new_time,
                    },
                )
            )
            dispatcher.utter_message(
                response="utter_reschedule_success",
                new_date=new_date or "",
                new_time=new_time or "",
            )
            return [SlotSet("appointment_date", new_date), SlotSet("appointment_time", new_time)]

        elif response.status_code == 409:
            dispatcher.utter_message(
                text="That slot is no longer available. Let me find you the next available times."
            )
            return []

        elif response.status_code == 404:
            dispatcher.utter_message(response="utter_appointment_not_found")
            return []

        else:
            dispatcher.utter_message(response="utter_booking_failed")
            return []


# ─── ActionCancelAppointment ─────────────────────────────────────────────────

class ActionCancelAppointment(Action):
    """Cancel an appointment, honouring the 2-hour cancellation policy."""

    def name(self) -> Text:
        return "action_cancel_appointment"

    @log_action
    async def run(
        self,
        dispatcher: CollectingDispatcher,
        tracker: Tracker,
        domain: Dict[Text, Any],
    ) -> List[Dict[Text, Any]]:
        appointment_id = tracker.get_slot("appointment_id")

        if not appointment_id:
            dispatcher.utter_message(response="utter_ask_appointment_id")
            return []

        try:
            async with httpx.AsyncClient(timeout=_CLIENT_TIMEOUT) as client:
                response = await http_with_retry(
                    client, "delete",
                    f"{BACKEND_URL}/api/appointments/{appointment_id}",
                    headers=_HEADERS,
                )
        except Exception as exc:
            log.error("action.cancel.backend_error", error=str(exc))
            dispatcher.utter_message(
                text="I'm sorry, I couldn't process your cancellation right now. "
                     "Please contact the clinic directly for urgent cancellations."
            )
            return []

        if response.status_code == 204:
            asyncio.create_task(
                _send_sms_notification(
                    phone=tracker.get_slot("phone_number"),
                    template="cancellation",
                    vars={"appointment_id": appointment_id},
                )
            )
            dispatcher.utter_message(response="utter_cancel_success")
            return [SlotSet("appointment_id", None)]

        elif response.status_code == 422:
            # Backend rejected — within 2-hour window
            dispatcher.utter_message(response="utter_cancel_policy")
            return []

        elif response.status_code == 404:
            dispatcher.utter_message(response="utter_appointment_not_found")
            return []

        else:
            dispatcher.utter_message(
                text="I wasn't able to cancel that appointment. Please try again or contact the clinic."
            )
            return []


# ─── ActionSendConfirmationSMS ───────────────────────────────────────────────

class ActionSendConfirmationSMS(Action):
    """Send an SMS confirmation (fire-and-forget — never blocks the booking flow)."""

    def name(self) -> Text:
        return "action_send_confirmation_sms"

    async def run(
        self,
        dispatcher: CollectingDispatcher,
        tracker: Tracker,
        domain: Dict[Text, Any],
    ) -> List[Dict[Text, Any]]:
        phone = tracker.get_slot("phone_number")
        appointment_id = tracker.get_slot("appointment_id")

        asyncio.create_task(
            _send_sms_notification(
                phone=phone,
                template="booking_confirm",
                vars={"appointment_id": appointment_id},
            )
        )
        return []


# ─── ActionDefaultFallback ───────────────────────────────────────────────────

class ActionDefaultFallback(Action):
    """Handle low-confidence turns, escalating after 3 consecutive fallbacks."""

    def name(self) -> Text:
        return "action_default_fallback"

    async def run(
        self,
        dispatcher: CollectingDispatcher,
        tracker: Tracker,
        domain: Dict[Text, Any],
    ) -> List[Dict[Text, Any]]:
        count = tracker.get_slot("fallback_count") or 0
        count = float(count) + 1

        if count >= 3:
            return [SlotSet("fallback_count", 0)]  # escalation handled via rule

        dispatcher.utter_message(response="utter_fallback")
        return [SlotSet("fallback_count", count)]


# ─── ActionEscalateToHuman ───────────────────────────────────────────────────

class ActionEscalateToHuman(Action):
    """Offer the patient escalation to a human agent after repeated fallbacks."""

    def name(self) -> Text:
        return "action_escalate_to_human"

    async def run(
        self,
        dispatcher: CollectingDispatcher,
        tracker: Tracker,
        domain: Dict[Text, Any],
    ) -> List[Dict[Text, Any]]:
        dispatcher.utter_message(response="utter_escalate")
        return [SlotSet("fallback_count", 0)]


# ─── Internal SMS helper ─────────────────────────────────────────────────────

async def _send_sms_notification(
    phone: Optional[str],
    template: str,
    vars: dict,
) -> None:
    """
    Fire-and-forget SMS dispatch via the backend /api/notify endpoint.
    Failures are logged at ERROR level but never surface to the patient.
    """
    if not phone:
        return
    try:
        async with httpx.AsyncClient(timeout=httpx.Timeout(10.0)) as client:
            response = await client.post(
                f"{BACKEND_URL}/api/notify/sms",
                json={"phone": phone, "template": template, "vars": vars},
                headers=_HEADERS,
            )
            if response.status_code not in (200, 201, 204):
                log.error(
                    "sms.dispatch_failed",
                    template=template,
                    status=response.status_code,
                )
    except Exception as exc:
        log.error("sms.dispatch_exception", template=template, error=str(exc))
