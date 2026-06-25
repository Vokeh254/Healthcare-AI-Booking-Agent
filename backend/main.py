"""Healthcare Booking Agent — FastAPI application entry point."""
from __future__ import annotations

import time
from contextlib import asynccontextmanager
from typing import AsyncGenerator

import structlog
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from prometheus_fastapi_instrumentator import Instrumentator

from backend.config import settings
from backend.db import connect_db, disconnect_db
from backend.logging_config import configure_logging
from backend.models import HealthResponse
from backend.routers import auth as auth_router
from backend.routers import appointments as appointments_router
from backend.routers import slots as slots_router
from backend.routers import patients as patients_router
from backend.routers import notify as notify_router
from backend.websocket import handler as ws_handler

configure_logging(settings.log_level)

log = structlog.get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    """Startup and shutdown lifecycle management."""
    log.info("application.startup", environment=settings.environment)
    await connect_db()
    yield
    log.info("application.shutdown")
    await disconnect_db()


app = FastAPI(
    title="Healthcare Booking Agent API",
    version="1.0.0",
    description="Conversational clinic appointment booking system",
    lifespan=lifespan,
    docs_url="/docs" if settings.environment != "production" else None,
    redoc_url="/redoc" if settings.environment != "production" else None,
)

# ─── CORS middleware ─────────────────────────────────────────────────────────
allowed_origins = [o.strip() for o in settings.allowed_origins.split(",")]
app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ─── Request/response logging middleware ─────────────────────────────────────
@app.middleware("http")
async def logging_middleware(request: Request, call_next):
    """Log all HTTP requests/responses (no body content)."""
    start = time.perf_counter()
    response = await call_next(request)
    duration_ms = (time.perf_counter() - start) * 1000
    log.info(
        "http.request",
        method=request.method,
        path=request.url.path,
        status_code=response.status_code,
        duration_ms=round(duration_ms, 2),
    )
    return response


# ─── Global exception handlers ───────────────────────────────────────────────
@app.exception_handler(404)
async def not_found_handler(request: Request, exc):
    return JSONResponse(status_code=404, content={"detail": "Resource not found"})


@app.exception_handler(422)
async def validation_error_handler(request: Request, exc):
    return JSONResponse(status_code=422, content={"detail": "Validation error", "errors": str(exc)})


@app.exception_handler(500)
async def internal_error_handler(request: Request, exc):
    log.error("http.internal_error", path=request.url.path, error=str(exc))
    return JSONResponse(status_code=500, content={"detail": "Internal server error"})


# ─── Prometheus metrics ───────────────────────────────────────────────────────
Instrumentator().instrument(app).expose(app, endpoint="/metrics")


# ─── Health check ─────────────────────────────────────────────────────────────
@app.get("/health", response_model=HealthResponse, tags=["health"])
async def health_check() -> HealthResponse:
    """Health check endpoint — verifies DB connectivity."""
    from backend.db.mongo import get_client
    try:
        client = get_client()
        await client.admin.command("ping")
        db_status = "connected"
    except Exception:
        db_status = "disconnected"
    return HealthResponse(
        status="ok" if db_status == "connected" else "degraded",
        database=db_status,
    )


# ─── Routers ─────────────────────────────────────────────────────────────────
app.include_router(auth_router.router)
app.include_router(appointments_router.router)
app.include_router(slots_router.router)
app.include_router(patients_router.router)
app.include_router(notify_router.router)
app.include_router(ws_handler.router)
