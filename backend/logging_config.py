"""Structlog configuration with PII masking filter."""
from __future__ import annotations
import logging
from typing import Any

import structlog


# PII field names that must never appear raw in logs
_PII_FIELDS = frozenset({"phone", "dob", "national_id", "password", "hashed_password"})


def pii_masking_processor(logger, method: str, event_dict: dict[str, Any]) -> dict[str, Any]:
    """
    Structlog processor that redacts PII fields from all log entries.
    Replaces raw values for phone, dob, national_id, password, and hashed_password
    with [REDACTED].
    """
    for key in list(event_dict.keys()):
        if key in _PII_FIELDS:
            event_dict[key] = "[REDACTED]"
    return event_dict


def configure_logging(log_level: str = "INFO") -> None:
    """Configure structlog with JSON rendering and PII masking."""
    level = getattr(logging, log_level.upper(), logging.INFO)
    logging.basicConfig(
        format="%(message)s",
        level=level,
    )
    structlog.configure(
        processors=[
            structlog.contextvars.merge_contextvars,
            structlog.stdlib.add_logger_name,
            structlog.processors.add_log_level,
            structlog.processors.TimeStamper(fmt="iso"),
            pii_masking_processor,  # PII masking applied before rendering
            structlog.processors.StackInfoRenderer(),
            structlog.processors.format_exc_info,
            structlog.processors.JSONRenderer(),
        ],
        wrapper_class=structlog.make_filtering_bound_logger(level),
        context_class=dict,
        logger_factory=structlog.PrintLoggerFactory(),
        cache_logger_on_first_use=True,
    )
