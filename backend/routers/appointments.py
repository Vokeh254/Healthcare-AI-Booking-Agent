"""Appointments router — CRUD with atomic slot reservation."""
from __future__ import annotations
from datetime import datetime, timezone, timedelta
from typing import List, Optional

import bleach
import structlog
from bson import ObjectId
from fastapi import APIRouter, Depends, HTTPException, status
from motor.motor_asyncio import AsyncIOMotorDatabase

from backend.auth import TokenData, get_current_user
from backend.db import get_db
from backend.models import (
    AppointmentCreate,
    AppointmentResponse,
    AppointmentReschedule,
)

log = structlog.get_logger(__name__)
router = APIRouter(prefix="/api/appointments", tags=["appointments"])

CANCELLATION_WINDOW_HOURS = 2


def _oid(value: str) -> ObjectId:
    """Convert string to ObjectId, raising 422 on invalid format."""
    if not ObjectId.is_valid(value):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Invalid ObjectId: {value}",
        )
    return ObjectId(value)


async def _build_response(appt: dict, db: AsyncIOMotorDatabase) -> AppointmentResponse:
    """Build AppointmentResponse, joining doctor name."""
    doctor = await db.doctors.find_one({"_id": appt["doctor_id"]})
    return AppointmentResponse(
        id=str(appt["_id"]),
        patient_id=str(appt["patient_id"]),
        doctor_id=str(appt["doctor_id"]),
        doctor_name=doctor["name"] if doctor else None,
        specialty=appt["specialty"],
        status=appt["status"],
        appointment_type=appt["appointment_type"],
        start_time=appt["start_time"],
        end_time=appt["end_time"],
        created_at=appt["created_at"],
        updated_at=appt["updated_at"],
    )


@router.post("/", response_model=AppointmentResponse, status_code=status.HTTP_201_CREATED)
async def create_appointment(
    body: AppointmentCreate,
    db: AsyncIOMotorDatabase = Depends(get_db),
    current_user: TokenData = Depends(get_current_user),
) -> AppointmentResponse:
    """
    Create an appointment with atomic slot reservation.

    Uses findOneAndUpdate with booked:false filter to prevent double-booking.
    Returns 409 if the slot is already booked.
    """
    slot_oid = _oid(body.slot_id)
    doctor_oid = _oid(body.doctor_id)
    patient_oid = _oid(body.patient_id)

    # Verify slot exists and is available
    slot = await db.slots.find_one({"_id": slot_oid})
    if slot is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Slot not found")

    now = datetime.now(timezone.utc)
    appt_doc = {
        "patient_id": patient_oid,
        "doctor_id": doctor_oid,
        "slot_id": slot_oid,
        "specialty": slot["specialty"],
        "status": "confirmed",
        "appointment_type": bleach.clean(body.appointment_type),
        "start_time": slot["start_time"],
        "end_time": slot["end_time"],
        "created_at": now,
        "updated_at": now,
        "cancelled_at": None,
    }

    # Insert appointment first to get its _id
    try:
        result = await db.appointments.insert_one(appt_doc)
    except Exception:
        # Duplicate key on slot_id unique index = already booked
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This slot has already been booked. Please choose another time.",
        )

    appointment_id = result.inserted_id

    # Atomically mark slot as booked — if this fails, the slot was grabbed concurrently
    updated_slot = await db.slots.find_one_and_update(
        {"_id": slot_oid, "booked": False},
        {"$set": {"booked": True, "appointment_id": appointment_id}},
        return_document=True,
    )

    if updated_slot is None:
        # Slot was concurrently booked — roll back the appointment
        await db.appointments.delete_one({"_id": appointment_id})
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This slot has already been booked. Please choose another time.",
        )

    log.info(
        "appointment.created",
        appointment_id=str(appointment_id),
        patient_id=str(patient_oid),
        slot_id=str(slot_oid),
    )

    created = await db.appointments.find_one({"_id": appointment_id})
    return await _build_response(created, db)


@router.get("/{appointment_id}", response_model=AppointmentResponse)
async def get_appointment(
    appointment_id: str,
    db: AsyncIOMotorDatabase = Depends(get_db),
    current_user: TokenData = Depends(get_current_user),
) -> AppointmentResponse:
    """Retrieve a single appointment by ID."""
    appt = await db.appointments.find_one({"_id": _oid(appointment_id)})
    if appt is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Appointment not found")
    return await _build_response(appt, db)


@router.get("/patient/{patient_id}", response_model=List[AppointmentResponse])
async def get_patient_appointments(
    patient_id: str,
    db: AsyncIOMotorDatabase = Depends(get_db),
    current_user: TokenData = Depends(get_current_user),
) -> List[AppointmentResponse]:
    """Get all appointments for a patient."""
    patient_oid = _oid(patient_id)
    appts = await db.appointments.find({"patient_id": patient_oid}).sort("start_time", 1).to_list(100)
    return [await _build_response(a, db) for a in appts]


@router.patch("/{appointment_id}", response_model=AppointmentResponse)
async def reschedule_appointment(
    appointment_id: str,
    body: AppointmentReschedule,
    db: AsyncIOMotorDatabase = Depends(get_db),
    current_user: TokenData = Depends(get_current_user),
) -> AppointmentResponse:
    """
    Reschedule an appointment by atomically swapping slots.

    1. Release the original slot.
    2. Reserve the new slot (findOneAndUpdate with booked:false).
    3. Update the appointment record.

    Returns 409 if the new slot is unavailable.
    """
    appt_oid = _oid(appointment_id)
    new_slot_oid = _oid(body.new_slot_id)

    appt = await db.appointments.find_one({"_id": appt_oid})
    if appt is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Appointment not found")

    old_slot_oid = appt["slot_id"]

    # Atomically reserve the new slot
    new_slot = await db.slots.find_one_and_update(
        {"_id": new_slot_oid, "booked": False},
        {"$set": {"booked": True, "appointment_id": appt_oid}},
        return_document=True,
    )

    if new_slot is None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="The requested new slot is not available. Please choose another time.",
        )

    now = datetime.now(timezone.utc)

    # Release the original slot
    await db.slots.update_one(
        {"_id": old_slot_oid},
        {"$set": {"booked": False, "appointment_id": None}},
    )

    # Update the appointment record
    await db.appointments.update_one(
        {"_id": appt_oid},
        {
            "$set": {
                "slot_id": new_slot_oid,
                "start_time": new_slot["start_time"],
                "end_time": new_slot["end_time"],
                "status": "rescheduled",
                "updated_at": now,
            }
        },
    )

    log.info(
        "appointment.rescheduled",
        appointment_id=str(appt_oid),
        old_slot_id=str(old_slot_oid),
        new_slot_id=str(new_slot_oid),
    )

    updated = await db.appointments.find_one({"_id": appt_oid})
    return await _build_response(updated, db)


@router.delete("/{appointment_id}", status_code=status.HTTP_204_NO_CONTENT)
async def cancel_appointment(
    appointment_id: str,
    db: AsyncIOMotorDatabase = Depends(get_db),
    current_user: TokenData = Depends(get_current_user),
) -> None:
    """
    Cancel an appointment.

    Enforces 2-hour cancellation policy:
    - More than 2 hours before start_time: allowed.
    - Within 2 hours of start_time: rejected with 422.
    """
    appt_oid = _oid(appointment_id)
    appt = await db.appointments.find_one({"_id": appt_oid})
    if appt is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Appointment not found")

    if appt["status"] == "cancelled":
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Appointment is already cancelled")

    # Enforce 2-hour cancellation policy
    now = datetime.now(timezone.utc)
    start_time = appt["start_time"]
    # Ensure start_time is timezone-aware
    if start_time.tzinfo is None:
        start_time = start_time.replace(tzinfo=timezone.utc)

    hours_until = (start_time - now).total_seconds() / 3600
    if hours_until <= CANCELLATION_WINDOW_HOURS:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=(
                f"Cancellations must be made more than {CANCELLATION_WINDOW_HOURS} hours "
                "before the appointment. Please contact the clinic directly for late cancellations."
            ),
        )

    now = datetime.now(timezone.utc)
    await db.appointments.update_one(
        {"_id": appt_oid},
        {"$set": {"status": "cancelled", "cancelled_at": now, "updated_at": now}},
    )

    # Release the slot
    await db.slots.update_one(
        {"_id": appt["slot_id"]},
        {"$set": {"booked": False, "appointment_id": None}},
    )

    log.info("appointment.cancelled", appointment_id=str(appt_oid), patient_id=str(appt["patient_id"]))
