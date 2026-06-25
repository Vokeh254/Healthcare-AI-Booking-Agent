"""JWT authentication helpers and FastAPI dependencies."""
from __future__ import annotations
from datetime import datetime, timedelta, timezone
from typing import Optional

import bcrypt
import structlog
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer, HTTPBearer, HTTPAuthorizationCredentials
from jose import JWTError, jwt
from pydantic import BaseModel

from backend.config import settings

log = structlog.get_logger(__name__)

# OAuth2 scheme for protected REST endpoints
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth/token", auto_error=False)

# HTTP Bearer for WebSocket auth (query param handled separately)
http_bearer = HTTPBearer(auto_error=False)


class TokenData(BaseModel):
    patient_id: str
    role: str  # "patient" | "admin"


def create_access_token(sub: str, role: str) -> tuple[str, int]:
    """
    Create a signed JWT.

    Returns:
        (token_string, expires_in_seconds)
    """
    if role == "admin":
        expire_seconds = settings.admin_token_expire_seconds
    else:
        expire_seconds = settings.patient_token_expire_seconds

    now = datetime.now(timezone.utc)
    expire = now + timedelta(seconds=expire_seconds)

    payload = {
        "sub": sub,
        "role": role,
        "iat": int(now.timestamp()),
        "exp": int(expire.timestamp()),
    }
    token = jwt.encode(payload, settings.secret_key, algorithm=settings.jwt_algorithm)
    return token, expire_seconds


def decode_token(token: str) -> TokenData:
    """Decode and validate a JWT. Raises HTTPException on failure."""
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        payload = jwt.decode(
            token,
            settings.secret_key,
            algorithms=[settings.jwt_algorithm],
        )
        patient_id: Optional[str] = payload.get("sub")
        role: Optional[str] = payload.get("role")
        if patient_id is None or role is None:
            raise credentials_exception
        return TokenData(patient_id=patient_id, role=role)
    except JWTError as exc:
        log.warning("auth.jwt_decode_failed", error=str(exc))
        raise credentials_exception


def hash_password(plain: str) -> str:
    """Hash a plaintext password with bcrypt."""
    return bcrypt.hashpw(plain.encode(), bcrypt.gensalt()).decode()


def verify_password(plain: str, hashed: str) -> bool:
    """Verify a plaintext password against a bcrypt hash."""
    return bcrypt.checkpw(plain.encode(), hashed.encode())


# ─── FastAPI dependencies ────────────────────────────────────────────────────

async def get_current_user(token: Optional[str] = Depends(oauth2_scheme)) -> TokenData:
    """
    Dependency: validate JWT from Authorization header.
    Raises 401 if token is missing or invalid.
    """
    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Not authenticated",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return decode_token(token)


async def require_admin(current_user: TokenData = Depends(get_current_user)) -> TokenData:
    """
    Dependency: ensure the authenticated user has the admin role.
    Raises 403 if the user is a patient.
    """
    if current_user.role != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin privileges required",
        )
    return current_user


def validate_ws_token(token: Optional[str]) -> TokenData:
    """
    Validate a JWT passed as a WebSocket query parameter.
    Raises HTTPException(401) on failure.
    """
    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="WebSocket authentication token missing",
        )
    return decode_token(token)
