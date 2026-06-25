"""Authentication router — JWT issuance."""
from __future__ import annotations

import structlog
from fastapi import APIRouter, Depends, HTTPException, status
from motor.motor_asyncio import AsyncIOMotorDatabase

from backend.auth import create_access_token, verify_password
from backend.db import get_db
from backend.models import TokenRequest, TokenResponse

log = structlog.get_logger(__name__)
router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/token", response_model=TokenResponse, status_code=status.HTTP_200_OK)
async def issue_token(
    body: TokenRequest,
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> TokenResponse:
    """
    Validate patient/admin credentials and issue a JWT.

    - Patients receive a 1-hour token.
    - Admins receive an 8-hour token.
    """
    patient = await db.patients.find_one({"email": body.email})
    if patient is None or not verify_password(body.password, patient["hashed_password"]):
        log.warning("auth.login_failed", email_domain=body.email.split("@")[-1])
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )

    role = patient.get("role", "patient")
    token, expires_in = create_access_token(sub=str(patient["_id"]), role=role)

    log.info("auth.token_issued", patient_id=str(patient["_id"]), role=role)
    return TokenResponse(access_token=token, token_type="bearer", expires_in=expires_in)
