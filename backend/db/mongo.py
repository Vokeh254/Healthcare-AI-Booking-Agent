"""MongoDB connection management using Motor async driver."""
from __future__ import annotations

import structlog
from motor.motor_asyncio import AsyncIOMotorClient, AsyncIOMotorDatabase
from pymongo import ASCENDING, IndexModel

from backend.config import settings

log = structlog.get_logger(__name__)

_client: AsyncIOMotorClient | None = None
_db: AsyncIOMotorDatabase | None = None


def get_client() -> AsyncIOMotorClient:
    if _client is None:
        raise RuntimeError("Database client not initialised. Call connect_db() first.")
    return _client


def get_db() -> AsyncIOMotorDatabase:
    if _db is None:
        raise RuntimeError("Database not initialised. Call connect_db() first.")
    return _db


async def connect_db() -> None:
    """Initialise Motor client and create all required indexes."""
    global _client, _db
    _client = AsyncIOMotorClient(
        settings.mongodb_url,
        maxPoolSize=50,
        minPoolSize=10,
        serverSelectionTimeoutMS=5000,
    )
    _db = _client.get_default_database()
    await _create_indexes(_db)
    log.info("database.connected", url=settings.mongodb_url.split("@")[-1])


async def disconnect_db() -> None:
    """Close Motor client connection."""
    global _client, _db
    if _client:
        _client.close()
        _client = None
        _db = None
        log.info("database.disconnected")


async def _create_indexes(db: AsyncIOMotorDatabase) -> None:
    """Create all required collection indexes."""
    # patients: unique index on email
    await db.patients.create_indexes([
        IndexModel([("email", ASCENDING)], unique=True, name="patients_email_unique"),
    ])

    # doctors: indexes on specialty and name
    await db.doctors.create_indexes([
        IndexModel([("specialty", ASCENDING)], name="doctors_specialty"),
        IndexModel([("name", ASCENDING)], name="doctors_name"),
    ])

    # slots: compound indexes for availability queries
    await db.slots.create_indexes([
        IndexModel(
            [("doctor_id", ASCENDING), ("start_time", ASCENDING)],
            name="slots_doctor_start",
        ),
        IndexModel(
            [("specialty", ASCENDING), ("booked", ASCENDING), ("start_time", ASCENDING)],
            name="slots_specialty_available",
        ),
    ])

    # appointments: compound index on patient+status, unique on slot_id
    await db.appointments.create_indexes([
        IndexModel(
            [("patient_id", ASCENDING), ("status", ASCENDING)],
            name="appointments_patient_status",
        ),
        IndexModel(
            [("slot_id", ASCENDING)],
            unique=True,
            name="appointments_slot_unique",
        ),
    ])

    log.info("database.indexes_created")
