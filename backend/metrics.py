"""Prometheus custom metrics for the booking agent."""
from __future__ import annotations
from prometheus_client import Counter, Histogram, Gauge

# Intent confidence tracking
intent_confidence = Histogram(
    "booking_intent_confidence",
    "Distribution of NLU intent confidence scores",
    buckets=[0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.65, 0.7, 0.8, 0.9, 1.0],
)

# Fallback tracking
fallback_counter = Counter(
    "booking_fallback_total",
    "Total number of fallback dialogue turns",
)

intent_total = Counter(
    "booking_intent_total",
    "Total number of classified intents",
)

# Booking outcome tracking
booking_success_counter = Counter(
    "booking_success_total",
    "Total number of successful appointment bookings",
)

booking_failure_counter = Counter(
    "booking_failure_total",
    "Total number of failed booking attempts",
    ["reason"],  # e.g. "slot_conflict", "backend_error"
)

# Turns to booking
turns_to_book = Histogram(
    "booking_turns_to_complete",
    "Number of dialogue turns required to complete a booking",
    buckets=[1, 2, 3, 4, 5, 7, 10, 15, 20],
)

# Active WebSocket sessions
active_sessions = Gauge(
    "booking_active_sessions",
    "Number of currently active WebSocket chat sessions",
)
