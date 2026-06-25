# Healthcare Booking Agent

A production-ready, conversational clinic appointment booking system. Patients interact with an AI chatbot over WebSocket to book, reschedule, and cancel appointments — with SMS confirmations and real-time slot availability.

---

## Table of Contents

- [Architecture Overview](#architecture-overview)
- [Services](#services)
- [Prerequisites](#prerequisites)
- [Quick Start](#quick-start)
- [Environment Variables](#environment-variables)
- [Project Structure](#project-structure)
- [Backend (FastAPI)](#backend-fastapi)
  - [API Reference](#api-reference)
  - [WebSocket Protocol](#websocket-protocol)
  - [Authentication](#authentication)
  - [Data Models](#data-models)
  - [Security](#security)
- [Rasa NLU & Dialogue](#rasa-nlu--dialogue)
  - [Intents & Entities](#intents--entities)
  - [Conversation Forms](#conversation-forms)
  - [Custom Actions](#custom-actions)
- [Action Server](#action-server)
- [Frontend (React + Vite)](#frontend-react--vite)
  - [Component Tree](#component-tree)
  - [WebSocket Hook](#websocket-hook)
- [Docker & Networking](#docker--networking)
- [Development](#development)
- [Monitoring](#monitoring)
- [Testing](#testing)

---

## Architecture Overview

```
                    ┌──────────────┐
                    │   Browser    │
                    │  (React UI)  │
                    └──────┬───────┘
                           │ WebSocket + REST
                    ┌──────▼───────┐
                    │   Frontend   │  nginx :80 → host :3000
                    └──────────────┘
                           │ Proxy /api  /ws
                    ┌──────▼───────┐
                    │   Backend    │  FastAPI :8000
                    │  (FastAPI)   │
                    └──┬───────┬───┘
                       │       │
          ┌────────────▼──┐  ┌─▼────────────┐
          │    MongoDB    │  │     Rasa      │  :5005
          │   (clinic_db) │  │  NLU/Core     │
          └───────────────┘  └──────┬────────┘
                                    │
                             ┌──────▼────────┐
                             │ Action Server │  Rasa SDK :5055
                             └───────────────┘
```

The backend acts as a **hub**: it handles REST requests from the frontend, proxies chat messages to Rasa over HTTP, and streams Rasa responses back to the browser over WebSocket. The internal `backend_net` Docker network isolates all backend services from direct internet access.

---

## Services

| Service | Image / Build | Port | Purpose |
|---|---|---|---|
| `mongodb` | `mongo:7.0` | — (internal) | Primary database |
| `backend` | `./backend` | `8000` | FastAPI REST + WebSocket gateway |
| `action-server` | `./action_server` | `5055` | Rasa custom action handlers |
| `rasa` | `rasa/rasa:3.6.11-full` | `5005` | NLU + dialogue management |
| `frontend` | `./frontend` | `3000→80` | React chat UI served by nginx |
| `mongo-express` | `mongo-express:1.0.2` | `8081` | DB admin UI *(dev profile only)* |

---

## Prerequisites

- **Docker** ≥ 24 and **Docker Compose** ≥ 2.20
- A trained Rasa model (see [Development](#development))
- Africa's Talking account for SMS *(optional — system works without it)*

---

## Quick Start

```bash
# 1. Clone the repo
git clone <repo-url>
cd healthcare-booking-agent

# 2. Create your environment file
cp .env.example .env
# Edit .env — at minimum set SECRET_KEY and ENCRYPTION_KEY

# 3. Build and start all services
docker-compose up -d --build

# 4. Check health
curl http://localhost:8000/health
```

The chat UI is available at **http://localhost:3000**.  
The FastAPI interactive docs (dev only) are at **http://localhost:8000/docs**.

> **Note:** Rasa requires a trained model before it will respond to messages. See [Training the Model](#training-the-model) below.

### Training the Model

```bash
# Train inside the Rasa container
docker-compose run --rm rasa train

# The trained model is saved to ./rasa/models/ (mounted volume)
# Restart Rasa to pick it up
docker-compose restart rasa
```

### Dev Profile (includes Mongo Express)

```bash
docker-compose --profile dev up -d
# Mongo Express UI: http://localhost:8081  (admin / admin)
```

---

## Environment Variables

Copy `.env.example` to `.env` and fill in all required values.

| Variable | Required | Default | Description |
|---|---|---|---|
| `MONGODB_URL` | ✓ | `mongodb://mongodb:27017/clinic_db` | MongoDB connection string |
| `SECRET_KEY` | ✓ | — | JWT signing secret (min 32 chars) |
| `ENCRYPTION_KEY` | ✓ | — | AES-256 key for PII — base64-encoded 32 bytes |
| `RASA_URL` | | `http://rasa:5005` | Rasa server URL |
| `RASA_TOKEN` | | — | Shared token for Rasa auth |
| `BACKEND_URL` | | `http://backend:8000` | Backend URL (used by Action Server) |
| `ALLOWED_ORIGINS` | | `http://localhost:3000` | CORS origin allowlist (comma-separated) |
| `AFRICASTALKING_USERNAME` | | `sandbox` | Africa's Talking account username |
| `AFRICASTALKING_API_KEY` | | — | Africa's Talking API key |
| `REACT_APP_WS_URL` | | `ws://localhost:8000/ws/chat` | WebSocket URL injected into frontend build |
| `REACT_APP_API_URL` | | `http://localhost:8000/api` | REST API URL injected into frontend build |
| `LOG_LEVEL` | | `INFO` | `DEBUG`, `INFO`, `WARNING`, `ERROR` |
| `ENVIRONMENT` | | `production` | `production` hides `/docs` and `/redoc` |

### Generating keys

```bash
# SECRET_KEY (random 64-char hex)
python3 -c "import secrets; print(secrets.token_hex(32))"

# ENCRYPTION_KEY (base64-encoded 32 random bytes)
python3 -c "import os, base64; print(base64.b64encode(os.urandom(32)).decode())"
```

---

## Project Structure

```
healthcare-booking-agent/
├── .env.example              # Environment variable template
├── docker-compose.yml        # Multi-service orchestration
│
├── backend/                  # FastAPI application
│   ├── main.py               # App factory, CORS, middleware, routers
│   ├── config.py             # Pydantic settings (reads from .env)
│   ├── models.py             # Pydantic DB + API models
│   ├── auth.py               # JWT creation, validation, bcrypt hashing
│   ├── encryption.py         # AES-256-GCM field-level encryption
│   ├── rate_limiter.py       # Per-session fixed-window rate limiter
│   ├── metrics.py            # Prometheus custom metrics
│   ├── logging_config.py     # Structured logging setup (structlog)
│   ├── db/
│   │   ├── __init__.py       # connect_db / disconnect_db / get_db
│   │   └── mongo.py          # Motor async client
│   ├── routers/
│   │   ├── auth.py           # POST /auth/token
│   │   ├── appointments.py   # CRUD /api/appointments
│   │   ├── slots.py          # GET /api/slots
│   │   ├── patients.py       # CRUD /api/patients
│   │   └── notify.py         # POST /api/notify/sms
│   ├── websocket/
│   │   └── handler.py        # WS /ws/chat/{session_id}
│   ├── requirements.txt
│   └── Dockerfile
│
├── action_server/            # Rasa SDK custom actions
│   ├── actions.py            # All custom action classes
│   ├── utils.py              # Retry helpers, date normalisation
│   ├── requirements.txt
│   └── Dockerfile
│
├── rasa/                     # Rasa NLU + Core configuration
│   ├── config.yml            # NLU pipeline + dialogue policies
│   ├── domain.yml            # Intents, entities, slots, responses, actions
│   ├── endpoints.yml         # Action server + tracker store config
│   ├── credentials.yml       # Channel credentials
│   ├── data/
│   │   ├── nlu.yml           # Training examples (15 intents, synonyms)
│   │   ├── stories.yml       # Happy-path conversation flows
│   │   ├── rules.yml         # Rule-based dialogue (fallback, forms)
│   │   └── lookup/
│   │       ├── doctor_names.txt
│   │       └── medical_specialties.txt
│   └── tests/
│       └── test_nlu.yml
│
├── frontend/                 # React + TypeScript + Vite
│   ├── index.html            # Vite entry HTML
│   ├── vite.config.ts        # Vite + React plugin config
│   ├── tsconfig.json         # TypeScript config
│   ├── tailwind.config.js    # Tailwind + custom healthcare palette
│   ├── postcss.config.js
│   ├── package.json
│   ├── Dockerfile            # Node 20 build → nginx serve
│   ├── nginx.conf            # SPA routing + API/WS proxy
│   └── src/
│       ├── index.tsx         # React DOM root
│       ├── App.tsx           # Root component
│       ├── types.ts          # Shared TS interfaces
│       ├── index.css         # Tailwind directives + Inter font
│       ├── components/
│       │   ├── ChatWindow.tsx       # Main chat layout + input
│       │   ├── MessageBubble.tsx    # User/bot message renderer
│       │   ├── QuickReplies.tsx     # Pill button quick replies
│       │   └── TypingIndicator.tsx  # Animated typing dots
│       ├── hooks/
│       │   └── useWebSocket.ts      # WS connection + reconnect logic
│       └── services/
│           └── api.ts               # REST API helpers
│
└── tests/                    # Integration + API tests
    ├── api/
    └── actions/
```

---

## Backend (FastAPI)

The backend is a FastAPI application running on **Uvicorn** with async Motor (MongoDB) access. It serves as the central hub: authenticating users, managing appointment data, proxying chat to Rasa, and dispatching SMS notifications.

### API Reference

All REST endpoints (except `POST /auth/token` and `POST /api/patients`) require a `Bearer` token in the `Authorization` header.

#### Health

| Method | Path | Auth | Description |
|---|---|---|---|
| `GET` | `/health` | — | Returns DB connectivity status |
| `GET` | `/metrics` | — | Prometheus metrics endpoint |

#### Auth

| Method | Path | Auth | Description |
|---|---|---|---|
| `POST` | `/auth/token` | — | Exchange email+password for JWT |

**Request body:**
```json
{ "email": "patient@example.com", "password": "secret" }
```

**Response:**
```json
{ "access_token": "<jwt>", "token_type": "bearer", "expires_in": 3600 }
```

Patients receive a **1-hour** token; admins receive an **8-hour** token.

#### Patients

| Method | Path | Auth | Description |
|---|---|---|---|
| `POST` | `/api/patients` | — | Register new patient |
| `GET` | `/api/patients` | Bearer | Search by `?phone=` or `?national_id=` |
| `GET` | `/api/patients/{id}` | Bearer | Get patient profile |

Registration automatically encrypts `phone`, `dob`, and `national_id` with AES-256-GCM before storing them in MongoDB.

#### Slots

| Method | Path | Auth | Description |
|---|---|---|---|
| `GET` | `/api/slots` | Bearer | Query available appointment slots |

Query parameters: `doctor_id`, `specialty`, `date_from` (ISO 8601), `date_to` (ISO 8601). Returns up to 50 slots sorted by start time, joined with doctor name.

#### Appointments

| Method | Path | Auth | Description |
|---|---|---|---|
| `POST` | `/api/appointments` | Bearer | Book an appointment |
| `GET` | `/api/appointments/{id}` | Bearer | Get appointment details |
| `GET` | `/api/appointments/patient/{id}` | Bearer | List patient's appointments |
| `PATCH` | `/api/appointments/{id}` | Bearer | Reschedule to a new slot |
| `DELETE` | `/api/appointments/{id}` | Bearer | Cancel (2-hour policy enforced) |

Booking uses `findOneAndUpdate` with `booked: false` to atomically prevent double-booking — if two users grab the same slot simultaneously, the second receives `409 Conflict`.

Cancellations are rejected with `422` if the appointment starts within 2 hours.

#### Notifications

| Method | Path | Auth | Description |
|---|---|---|---|
| `POST` | `/api/notify/sms` | — | Send SMS via Africa's Talking |

Called internally by the Action Server. Templates: `booking_confirm`, `cancellation`, `reschedule_confirm`. SMS failures are logged but never surface as errors.

---

### WebSocket Protocol

Connect to:
```
ws://localhost:8000/ws/chat/{session_id}?token=<jwt>
```

`session_id` is a UUID generated by the client and stored in `localStorage`. The JWT is validated before the connection is accepted — unauthenticated connections are closed with code `1008`.

#### Client → Server

```json
{ "type": "user_message", "text": "Book me with a cardiologist tomorrow", "session_id": "<uuid>" }
```

#### Server → Client events

| Type | Payload | Description |
|---|---|---|
| `typing_on` | — | Bot is processing |
| `typing_off` | — | Processing complete |
| `bot_message` | `{ text, buttons? }` | Text reply, optionally with quick-reply buttons |
| `appointment_card` | `{ data: { appointment_id, doctor_name, specialty, date, time, status } }` | Rich booking confirmation card |
| `error` | `{ message, code? }` | Error message (code `429` = rate limited) |

#### Rate limits & constraints

- **30 messages per minute** per session (fixed window)
- **1 KB** maximum message size
- **10-minute** inactivity timeout (session closed with error message)
- Up to **5 reconnection retries** with exponential backoff on the client side
- All session data is purged from memory on disconnect

---

### Authentication

JWT tokens are signed with `HS256` using `SECRET_KEY`. The payload contains:

```json
{ "sub": "<patient_id>", "role": "patient|admin", "iat": 1234567890, "exp": 1234571490 }
```

Passwords are hashed with **bcrypt** (auto-salted). There is no password reset flow in the current version.

Role-based access:
- `patient` — can manage their own appointments
- `admin` — full access; uses the `require_admin` FastAPI dependency

---

### Data Models

**MongoDB collections:**

| Collection | Key fields |
|---|---|
| `patients` | `name`, `email`, `phone`\*, `dob`\*, `national_id`\*, `role`, `hashed_password` |
| `doctors` | `name`, `specialty`, `bio`, `available_days` |
| `slots` | `doctor_id`, `specialty`, `start_time`, `end_time`, `booked`, `appointment_id` |
| `appointments` | `patient_id`, `doctor_id`, `slot_id`, `specialty`, `status`, `appointment_type`, `start_time`, `end_time` |

\* Fields marked with asterisk are stored AES-256-GCM encrypted.

`status` values for appointments: `confirmed`, `cancelled`, `rescheduled`.

---

### Security

| Feature | Implementation |
|---|---|
| PII field encryption | AES-256-GCM (`cryptography` library), 12-byte random nonce per field |
| Password storage | bcrypt with auto-generated salt |
| Input sanitisation | `bleach.clean()` on all user-supplied strings |
| Rate limiting | In-memory fixed-window counter (30 msg/60s per session) |
| CORS | Explicit origin allowlist via `ALLOWED_ORIGINS` |
| Network isolation | Internal `backend_net` — MongoDB and Rasa are not reachable from the host |
| Session purge | All in-memory session data deleted on WebSocket disconnect |
| Docs hiding | `/docs` and `/redoc` disabled when `ENVIRONMENT=production` |

---

## Rasa NLU & Dialogue

The Rasa server handles intent classification, entity extraction, and dialogue management. The NLU pipeline runs entirely offline inside the container — no external NLU API calls.

### Intents & Entities

**Intents (14):**

| Intent | Example utterance |
|---|---|
| `greet` | "Hello, good morning" |
| `book_appointment` | "Book me with a cardiologist on Friday at 10am" |
| `reschedule_appointment` | "Move my appointment to next Monday at 2pm" |
| `cancel_appointment` | "Cancel appointment APT-456" |
| `check_availability` | "What slots are available with Dr. Omondi?" |
| `provide_patient_info` | "My name is John Doe, phone 0712345678" |
| `confirm` | "Yes", "That's correct", "Go ahead" |
| `deny` | "No", "That's wrong", "Cancel that" |
| `ask_wait_time` | "How long is the wait time?" |
| `ask_directions` | "Where is the clinic located?" |
| `goodbye` | "Bye, thanks for your help" |
| `out_of_scope` | "What's the weather today?" |

**Entities (11):** `doctor_name`, `specialty`, `date`, `time`, `time_range`, `appointment_type`, `patient_name`, `phone_number`, `date_of_birth`, `id_number`, `appointment_id`

**Specialty synonyms:** "heart doctor" → `cardiologist`, "skin doctor" → `dermatologist`, "bone doctor" → `orthopedic`, "GP" → `general practitioner`, etc.

**Lookup tables:** `doctor_names.txt`, `medical_specialties.txt` — used by `RegexFeaturizer` to improve entity recognition.

### NLU Pipeline

```
WhitespaceTokenizer
→ RegexFeaturizer
→ LexicalSyntacticFeaturizer
→ CountVectorsFeaturizer (word + char n-gram, 1-4)
→ DIETClassifier (100 epochs, joint NLU)
→ EntitySynonymMapper
→ ResponseSelector (100 epochs)
→ FallbackClassifier (threshold: 0.65, ambiguity: 0.10)
```

### Dialogue Policies

```
MemoizationPolicy    (max_history: 5)
TEDPolicy            (max_history: 10, 100 epochs)
RulePolicy           (core_fallback_threshold: 0.40, escalation after 3 fallbacks)
```

### Conversation Forms

| Form | Required slots |
|---|---|
| `booking_form` | `patient_name`, `phone_number`, `appointment_date`, `appointment_time`, `appointment_type` |
| `reschedule_form` | `appointment_id`, `new_date`, `new_time` |
| `cancellation_form` | `appointment_id` |

### Custom Actions

| Action | Behaviour |
|---|---|
| `action_session_start` | Initialises session, utters welcome message |
| `action_check_availability` | Queries `/api/slots`, returns up to 5 quick-reply buttons |
| `action_fetch_patient_record` | Looks up patient by phone, pre-fills `patient_id` and `patient_name` slots |
| `action_book_appointment` | POSTs to `/api/appointments`, triggers SMS fire-and-forget |
| `action_reschedule_appointment` | PATCHes `/api/appointments/{id}`, triggers SMS |
| `action_cancel_appointment` | DELETEs `/api/appointments/{id}`, enforces 2-hour policy |
| `action_send_confirmation_sms` | Standalone SMS dispatch action |
| `action_default_fallback` | Increments `fallback_count`; escalates after 3 |
| `action_escalate_to_human` | Utters escalation response with buttons |

All actions use `httpx` with a 5-second timeout and retry logic. Backend calls use the `X-Service-Token` header for inter-service authentication.

---

## Action Server

The Action Server runs the Rasa SDK and exposes the custom actions to Rasa over HTTP.

**Key dependencies:**
- `rasa-sdk==3.6.2`
- `httpx==0.27.0` — async HTTP with retry
- `structlog==24.1.0` — structured logging
- `python-dateutil==2.9.0` — date entity normalisation

The `utils.py` module provides:
- `http_with_retry` — retries up to 3 times with exponential backoff on transient errors
- `log_action` — decorator that logs action entry/exit with timing
- `normalise_date_entity` — converts Duckling-style date entities to ISO 8601 strings

---

## Frontend (React + Vite)

The frontend is a React 18 single-page application built with Vite and styled with Tailwind CSS, designed with a mobile-first healthcare aesthetic (deep blue gradient header, white cards, rounded elements).

### Component Tree

```
App
└── ChatWindow              # Full-screen chat layout, input bar, connection status
    ├── MessageBubble       # Renders a single message (user/bot/card/error)
    │   └── QuickReplies    # Scrollable pill-button options from bot
    └── TypingIndicator     # Animated three-dot typing feedback
```

**ChatWindow** manages the WebSocket connection via `useWebSocket`, auto-scrolls on new messages, and shows specialty quick-chip buttons on the empty state so users can start a conversation with one tap.

**MessageBubble** handles four message types:
- `text` — user bubble (right, blue gradient) or bot bubble (left, white card)
- `quick_reply` — bot bubble with `QuickReplies` component below
- `appointment_card` — rich confirmation card with gradient header, icon rows, status indicator
- `error` — red-tinted alert box with warning icon

### WebSocket Hook

`useWebSocket(sessionId, token)` encapsulates all connection logic:

```typescript
const { messages, sendMessage, isConnected, isTyping } = useWebSocket(sessionId, token);
```

- Connects to `VITE_WS_URL/{sessionId}?token={token}`
- Reconnects up to 5 times with exponential backoff starting at 1s (`1s, 2s, 4s, 8s, 16s`)
- Queues messages sent while disconnected and flushes them on reconnect
- Parses all server events (`typing_on`, `typing_off`, `bot_message`, `appointment_card`, `error`)

### Build & environment

The Vite build injects environment variables at compile time:

| Variable | Purpose |
|---|---|
| `VITE_WS_URL` | WebSocket server base URL |
| `VITE_API_URL` | REST API base URL |

Both are set via Docker build args in `docker-compose.yml` (mapped from `REACT_APP_WS_URL` / `REACT_APP_API_URL` in `.env`).

---

## Docker & Networking

Two Docker networks are defined:

| Network | Type | Members |
|---|---|---|
| `backend_net` | `bridge`, `internal: true` | mongodb, backend, action-server, rasa |
| `frontend_net` | `bridge` | frontend, backend |

`internal: true` means `backend_net` has no outbound internet access — MongoDB and Rasa are completely isolated. Only the backend bridges both networks, acting as the sole gateway between the browser and the internal services.

**Startup order (via healthchecks):**
```
mongodb → backend → action-server → rasa
                 ↘ frontend
```

Each service has a healthcheck so `depends_on: condition: service_healthy` ensures the chain starts in order.

**Persistent volumes:**
- `mongo_data` — MongoDB data directory
- `rasa_models` — trained Rasa model files

---

## Development

### Running services individually

```bash
# Backend only (with hot reload)
cd backend
pip install -r requirements.txt
uvicorn backend.main:app --reload --port 8000

# Action server
cd action_server
pip install -r requirements.txt
rasa run actions --port 5055

# Frontend dev server
cd frontend
npm install
npm run start   # http://localhost:5173
```

### Rebuilding a single service

```bash
docker-compose build --no-cache backend
docker-compose up -d backend
```

### Wiping all data

```bash
docker-compose down -v   # removes containers and named volumes
```

---

## Monitoring

Prometheus metrics are exposed at `http://localhost:8000/metrics`.

**Custom metrics:**

| Metric | Type | Description |
|---|---|---|
| `booking_intent_confidence` | Histogram | NLU intent confidence score distribution |
| `booking_fallback_total` | Counter | Total fallback dialogue turns |
| `booking_intent_total` | Counter | Total classified intents |
| `booking_success_total` | Counter | Successful appointment bookings |
| `booking_failure_total` | Counter | Failed booking attempts (labelled by reason) |
| `booking_turns_to_complete` | Histogram | Dialogue turns required to complete a booking |
| `booking_active_sessions` | Gauge | Currently active WebSocket sessions |

Standard FastAPI/HTTP metrics (latency, status codes, request counts) are provided by `prometheus-fastapi-instrumentator`.

---

## Testing

### Backend

```bash
cd backend
pip install -r requirements.txt
pytest --ini-file=pytest.ini -v
```

### Action Server

```bash
cd action_server
pip install -r requirements.txt
pytest tests/ -v
```

The action server tests use `respx` to mock `httpx` calls and `pytest-asyncio` for async test cases.

### Rasa NLU

```bash
# Run built-in NLU test stories
docker-compose run --rm rasa test nlu --nlu data/nlu.yml

# Run conversation tests
docker-compose run --rm rasa test
```

---

## License

This project is intended for educational and demonstration purposes. Ensure appropriate compliance review before deploying in a real clinical environment.
