"""Patients router — registration and profile management."""
from __future__ import annotations

import structlog
from bson import ObjectId
from fastapi import APIRouter, Depends, HTTPException, Query, status
from motor.motor_asyncio import AsyncIOMotorDatabase

from backend.auth import TokenData, get_current_user, hash_password
from backend.db import get_db
from backend.models import PatientCreate, PatientResponse

log = structlog.get_logger(__name__)
router = APIRouter(prefix="/api/patients", tags=["patients"])


@router.post("/", response_model=PatientResponse, status_code=status.HTTP_201_CREATED)
async def register_patient(
    body: PatientCreate,
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> PatientResponse:
    """Register a new patient. Encrypts PII fields before storage."""
    # Import here to avoid circular imports at module load
    from backend.encryption import encrypt_field

    existing = await db.patients.find_one({"email": body.email})
    if existing:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email already registered")

    from datetime import datetime, timezone
    now = datetime.now(timezone.utc)
    doc = {
        "name": body.name,
        "email": body.email,
        "phone": encrypt_field(body.phone),
        "dob": encrypt_field(body.dob),
        "national_id": encrypt_field(body.national_id),
        "role": "patient",
        "hashed_password": hash_password(body.password),
        "created_at": now,
        "updated_at": now,
    }
    result = await db.patients.insert_one(doc)
    log.info("patient.registered", patient_id=str(result.inserted_id))

    return PatientResponse(
        id=str(result.inserted_id),
        name=body.name,
        email=body.email,
        role="patient",
        created_at=now,
    )


@router.get("/", response_model=PatientResponse)
async def find_patient(
    phone: str = Query(None),
    national_id: str = Query(None),
    db: AsyncIOMotorDatabase = Depends(get_db),
    current_user: TokenData = Depends(get_current_user),
) -> PatientResponse:
    """Search patient by phone or national_id (values must be pre-encrypted for lookup)."""
    from backend.encryption import encrypt_field
    query: dict = {}
    if phone:
        query["phone"] = encrypt_field(phone)
    if national_id:
        query["national_id"] = encrypt_field(national_id)
    if not query:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Provide phone or national_id")

    patient = await db.patients.find_one(query)
    if not patient:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Patient not found")

    return PatientResponse(
        id=str(patient["_id"]),
        name=patient["name"],
        email=patient["email"],
        role=patient["role"],
        created_at=patient["created_at"],
    )


@router.get("/{patient_id}", response_model=PatientResponse)
async def get_patient(
    patient_id: str,
    db: AsyncIOMotorDatabase = Depends(get_db),
    current_user: TokenData = Depends(get_current_user),
) -> PatientResponse:
    """Get patient profile by ID."""
    if not ObjectId.is_valid(patient_id):
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Invalid patient_id")
    patient = await db.patients.find_one({"_id": ObjectId(patient_id)})
    if not patient:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Patient not found")

    return PatientResponse(
        id=str(patient["_id"]),
        name=patient["name"],
        email=patient["email"],
        role=patient["role"],
        created_at=patient["created_at"],
    )
