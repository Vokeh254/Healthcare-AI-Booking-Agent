"""Slots router — availability queries."""
from __future__ import annotations
from datetime import datetime
from typing import List, Optional

import bleach
import structlog
from bson import ObjectId
from fastapi import APIRouter, Depends, HTTPException, Query, status
from motor.motor_asyncio import AsyncIOMotorDatabase

from backend.auth import TokenData, get_current_user
from backend.db import get_db
from backend.models import SlotResponse

log = structlog.get_logger(__name__)
router = APIRouter(prefix="/api/slots", tags=["slots"])


@router.get("/", response_model=List[SlotResponse])
async def get_available_slots(
    doctor_id: Optional[str] = Query(None),
    specialty: Optional[str] = Query(None),
    date_from: Optional[datetime] = Query(None),
    date_to: Optional[datetime] = Query(None),
    db: AsyncIOMotorDatabase = Depends(get_db),
    current_user: TokenData = Depends(get_current_user),
) -> List[SlotResponse]:
    """
    Query available (unbooked) appointment slots.

    Filters: doctor_id, specialty, date range (date_from / date_to).
    Returns slots joined with doctor name from the doctors collection.
    """
    # Sanitise string inputs
    if doctor_id:
        doctor_id = bleach.clean(doctor_id)
    if specialty:
        specialty = bleach.clean(specialty)

    # Build query filter
    query: dict = {"booked": False}
    if doctor_id:
        if not ObjectId.is_valid(doctor_id):
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Invalid doctor_id")
        query["doctor_id"] = ObjectId(doctor_id)
    if specialty:
        query["specialty"] = specialty
    if date_from:
        query.setdefault("start_time", {})["$gte"] = date_from
    if date_to:
        query.setdefault("start_time", {})["$lte"] = date_to

    slots = await db.slots.find(query).sort("start_time", 1).limit(50).to_list(50)

    # Resolve doctor names in batch
    doctor_ids = list({s["doctor_id"] for s in slots})
    doctors_cursor = db.doctors.find({"_id": {"$in": doctor_ids}})
    doctor_map = {str(d["_id"]): d["name"] async for d in doctors_cursor}

    results = []
    for s in slots:
        results.append(SlotResponse(
            id=str(s["_id"]),
            doctor_id=str(s["doctor_id"]),
            doctor_name=doctor_map.get(str(s["doctor_id"]), "Unknown"),
            specialty=s["specialty"],
            start_time=s["start_time"],
            end_time=s["end_time"],
        ))

    log.info("slots.queried", count=len(results), patient_id=current_user.patient_id)
    return results
