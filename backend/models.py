from __future__ import annotations
from datetime import datetime
from typing import Literal, Optional
from pydantic import BaseModel, Field
from bson import ObjectId


class PyObjectId(str):
    """Custom type to handle MongoDB ObjectId serialization."""

    @classmethod
    def __get_validators__(cls):
        yield cls.validate

    @classmethod
    def validate(cls, v):
        if not ObjectId.is_valid(str(v)):
            raise ValueError(f"Invalid ObjectId: {v}")
        return str(v)

    @classmethod
    def __get_pydantic_core_schema__(cls, source_type, handler):
        from pydantic_core import core_schema

        return core_schema.no_info_plain_validator_function(cls.validate)


# ─── Database document models ───────────────────────────────────────────────


class PatientDocument(BaseModel):
    """MongoDB patients collection document."""

    id: Optional[PyObjectId] = Field(default=None, alias="_id")
    name: str
    email: str
    phone: str  # stored AES-256 encrypted
    dob: str  # stored AES-256 encrypted (ISO 8601 date string)
    national_id: str  # stored AES-256 encrypted
    role: Literal["patient", "admin"] = "patient"
    hashed_password: str
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)

    model_config = {"populate_by_name": True, "arbitrary_types_allowed": True}


class DoctorDocument(BaseModel):
    """MongoDB doctors collection document."""

    id: Optional[PyObjectId] = Field(default=None, alias="_id")
    name: str
    specialty: str
    bio: Optional[str] = None
    available_days: list[str] = Field(default_factory=list)
    created_at: datetime = Field(default_factory=datetime.utcnow)

    model_config = {"populate_by_name": True, "arbitrary_types_allowed": True}


class SlotDocument(BaseModel):
    """MongoDB slots collection document."""

    id: Optional[PyObjectId] = Field(default=None, alias="_id")
    doctor_id: PyObjectId
    specialty: str
    start_time: datetime
    end_time: datetime
    booked: bool = False
    appointment_id: Optional[PyObjectId] = None
    created_at: datetime = Field(default_factory=datetime.utcnow)

    model_config = {"populate_by_name": True, "arbitrary_types_allowed": True}


class AppointmentDocument(BaseModel):
    """MongoDB appointments collection document."""

    id: Optional[PyObjectId] = Field(default=None, alias="_id")
    patient_id: PyObjectId
    doctor_id: PyObjectId
    slot_id: PyObjectId
    specialty: str
    status: Literal["confirmed", "cancelled", "rescheduled"] = "confirmed"
    appointment_type: str
    start_time: datetime
    end_time: datetime
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)
    cancelled_at: Optional[datetime] = None

    model_config = {"populate_by_name": True, "arbitrary_types_allowed": True}


# ─── API request / response models ──────────────────────────────────────────


class SlotResponse(BaseModel):
    id: str
    doctor_id: str
    doctor_name: str
    specialty: str
    start_time: datetime
    end_time: datetime


class AppointmentCreate(BaseModel):
    patient_id: str
    doctor_id: str
    slot_id: str
    appointment_type: str
    notes: Optional[str] = None


class AppointmentResponse(BaseModel):
    id: str
    patient_id: str
    doctor_id: str
    doctor_name: Optional[str] = None
    specialty: str
    status: Literal["confirmed", "cancelled", "rescheduled"]
    appointment_type: str
    start_time: datetime
    end_time: datetime
    created_at: datetime
    updated_at: datetime


class AppointmentReschedule(BaseModel):
    new_slot_id: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: Literal["bearer"] = "bearer"
    expires_in: int  # seconds


class TokenRequest(BaseModel):
    email: str
    password: str


class PatientCreate(BaseModel):
    name: str
    email: str
    phone: str
    dob: str  # ISO 8601 date string
    national_id: str
    password: str


class PatientResponse(BaseModel):
    id: str
    name: str
    email: str
    role: str
    created_at: datetime


class SMSNotifyRequest(BaseModel):
    phone: str  # will be decrypted server-side
    template: Literal["booking_confirm", "cancellation", "reschedule_confirm"]
    vars: dict


class HealthResponse(BaseModel):
    status: Literal["ok", "degraded"]
    database: Literal["connected", "disconnected"]
    version: str = "1.0.0"
