# Regia — Asynchronous Job Queue System

A backend system for submitting long-running jobs and processing them
asynchronously with independent worker processes. Built with **FastAPI**,
a **Redis-backed priority queue**, **SQLAlchemy** (SQLite or PostgreSQL),
and a **React** dashboard (royal red / "throne room" theme).

```
Client / Dashboard
        │  REST + WebSocket
        ▼
  ┌───────────┐        enqueue        ┌────────────┐
  │  FastAPI  │ ─────────────────────▶ │   Redis    │
  │  (API)    │                        │ (queue +   │
  │           │ ◀───────────────────── │  pub/sub)  │
  └─────┬─────┘     publish events      └─────┬──────┘
        │                                     │ dequeue
        │ read/write job rows                 ▼
        ▼                              ┌──────────────┐
  ┌───────────┐                        │  Worker(s)   │
  │  Database │ ◀───────────────────── │  (N async    │
  │ (SQLite / │     update status       │  processes)  │
  │ Postgres) │                        └──────────────┘
  └───────────┘
```

## 1. Architecture overview

The system is split into four clean layers (kept in separate modules so
each can be tested, replaced, or scaled independently):

| Layer | Location | Responsibility |
|---|---|---|
| **Routes** | `app/routes/` | HTTP/WebSocket surface only — validation, status codes, no business logic |
| **Services** | `app/services/` | Business logic — creating/cancelling jobs, computing dashboard stats |
| **Queue manager** | `app/services/queue_manager.py` | All Redis interaction: enqueue, dequeue, retries, DLQ, cancellation, crash recovery |
| **Worker layer** | `app/workers/` | The actual async processing engine + simulated job processors |

The **API server** and **worker processes** are completely independent
programs (`uvicorn app.main:app` vs. `python run_worker.py`). They never
call each other directly — they only communicate through Redis (the queue)
and the database (job state), which is what makes the system reliable and
horizontally scalable: you can kill/restart/scale either side without
affecting the other.

## 2. Queue processing flow

1. **Submit** — `POST /jobs` validates the request, writes a `Job` row with
   status `pending`, and pushes the job id onto a **Redis sorted set**
   (`jobqueue:pending`).
2. **Priority + FIFO** — the score for each job is
   `priority_weight * 10^13 + enqueue_time_ms`. Because `high=0`,
   `medium=1`, `low=2`, popping the **lowest score** (`ZPOPMIN`) always
   returns the highest-priority job first, and within the same priority the
   earliest-submitted job wins — i.e. **strict priority ordering with FIFO
   as the tiebreaker**.
3. **Claim** — a worker blocks on `BZPOPMIN` (efficient, no polling loop),
   and as soon as it gets a job id it records a claim in a Redis hash
   (`jobqueue:processing → job_id: claimed_at`). This is a visibility
   record, similar in spirit to an SQS visibility timeout.
4. **Process** — the worker marks the DB row `running`, sets `started_at`,
   runs the job-type-specific processor, and on success marks it
   `completed` with the result JSON and processing time. On failure the
   error is recorded.
5. **Retry** — if `retries < max_retries`, the job is re-enqueued with an
   **exponential backoff delay** (`base * 2^(attempt-1)`) and status goes
   back to `pending`. This repeats until it either succeeds or exhausts its
   retry budget.
6. **Dead-letter queue** — once retries are exhausted, the job is pushed to
   a Redis list (`jobqueue:dlq`) and the DB row is marked
   `dead_lettered` with the final error — nothing is silently dropped.
7. **Cancellation** — `POST /jobs/{id}/cancel` removes the job from the
   pending sorted set (if it's still waiting) and adds it to a "cancelled"
   set. A worker that has already popped a cancelled job checks the set
   before doing any work and skips it.
8. **Crash recovery** — every worker process also runs a **reaper loop**
   that scans the `processing` hash every `REAPER_INTERVAL_SECONDS`. Any
   claim older than `VISIBILITY_TIMEOUT_SECONDS` means the worker that
   claimed it died mid-job (crashed, OOM-killed, etc.) without acking —
   the reaper puts the job back on the queue automatically. **No job is
   ever permanently lost because a worker crashed.**
9. **Live updates** — every state transition is published to a Redis
   pub/sub channel (`jobqueue:events`). The API subscribes once at startup
   and fans the events out to all connected WebSocket clients
   (`/ws/jobs`), so the dashboard updates in real time without polling.

## 3. Worker design

* Each worker **process** (`run_worker.py`) runs `WORKER_CONCURRENCY`
  independent asyncio tasks (default 4), so a single process already
  handles several jobs concurrently — appropriate since the simulated
  workloads are I/O-bound (`asyncio.sleep`); swap in real
  file/network/DB calls and the same concurrency model applies.
* **Multiple worker instances**: because workers only coordinate through
  Redis/DB, you can run as many processes as you like, on as many
  machines as you like:
  ```bash
  WORKER_ID=worker-1 python run_worker.py &
  WORKER_ID=worker-2 python run_worker.py &
  ```
  or with Docker Compose: `docker compose up --scale worker=5`.
* **Graceful shutdown**: `SIGINT`/`SIGTERM` set an asyncio event; the
  in-flight job loop finishes its current job before the process exits
  rather than being killed mid-task.
* **Graceful crash handling**: if a worker is killed ungracefully
  (`kill -9`, container OOM), it never gets to update the DB or ack the
  job — the *reaper* (see step 8 above) detects the stale claim and
  requeues the job for another worker to pick up.

## 4. Data model

```
Job
 ├─ id (uuid)
 ├─ job_type            file_processing | data_transformation |
 │                      email_sending | report_generation
 ├─ payload             JSON string
 ├─ priority            low | medium | high
 ├─ status              pending | running | completed | failed |
 │                      cancelled | dead_lettered
 ├─ retries / max_retries
 ├─ result / error
 ├─ created_at / started_at / completed_at / updated_at
 └─ processing_time_seconds

JobLog
 ├─ job_id (FK)
 ├─ timestamp
 ├─ level               INFO | WARNING | ERROR
 └─ message
```

`JobLog` gives every job a structured, chronological audit trail
(submission → attempts → retries → failure/completion) — visible via
`GET /jobs/{id}/logs` and in the dashboard's job detail view.

## 5. API reference

| Method | Path | Description |
|---|---|---|
| `POST` | `/jobs` | Create a job (`job_type`, `payload`, `priority`, optional `max_retries`) |
| `GET` | `/jobs` | List jobs, filterable by `status`, `priority`, `job_type` |
| `GET` | `/jobs/{id}` | Job detail |
| `GET` | `/jobs/{id}/logs` | Structured logs for a job |
| `POST` | `/jobs/{id}/cancel` | Cancel a pending/running job |
| `GET` | `/dashboard/stats` | Totals, running/failed counts, avg processing time, queue depth, DLQ depth |
| `WS` | `/ws/jobs` | Live job-event stream |
| `GET` | `/health` | Liveness check |

Full interactive docs are auto-generated by FastAPI at `/docs`.

## 6. Reliability & scalability features checklist

- [x] FIFO within priority, strict priority across levels
- [x] Configurable per-job retry limit with exponential backoff
- [x] Dead-letter queue for permanently failed jobs
- [x] Crash-safe: a reaper requeues jobs whose worker died mid-task
- [x] Job cancellation (both queued and in-flight)
- [x] Structured JSON logging + per-job audit log in the DB
- [x] Rate limiting (in-memory sliding window per client IP)
- [x] Live WebSocket updates via Redis pub/sub (no dashboard polling needed, though polling is also used as a fallback)
- [x] Horizontally scalable workers (stateless, coordinate only via Redis/DB)
- [x] Scheduled/cron-like jobs (APScheduler, `ENABLE_SCHEDULER=true`)
- [x] Dockerized (API, worker ×N, Redis, Postgres, frontend)

## 7. Setup instructions

### Option A — Docker Compose (recommended, full stack)

```bash
docker compose up --build
```

This starts Redis, Postgres, the API (`:8000`), two worker replicas, and
the frontend (`:5173`). Scale workers with:

```bash
docker compose up --build --scale worker=5
```

### Option B — Run locally

**Prerequisites:** Python 3.11+, Node 18+, Redis running locally.

```bash
# 1. Start Redis (or use Docker: docker run -p 6379:6379 redis:7-alpine)
redis-server

# 2. Backend
cd backend
python -m venv venv && .\venv\Scripts\Activate.ps1  
pip install -r requirements.txt
cp .env.example .env          # defaults to SQLite, localhost Redis
uvicorn app.main:app --reload --port 8000

# 3. Worker(s) — in separate terminals
cd backend
python run_worker.py
# python run_worker.py   # run again for a second worker instance

# 4. Frontend
cd frontend
npm install
npm run dev                    # http://localhost:5173
```

### Try it out

```bash
# Submit a normal job
curl -X POST http://localhost:8000/jobs \
  -H "Content-Type: application/json" \
  -d '{"job_type":"report_generation","payload":{"report_name":"Q3","pages":10},"priority":"high"}'

# Submit a job that will fail and demonstrate retries → dead-letter queue
curl -X POST http://localhost:8000/jobs \
  -H "Content-Type: application/json" \
  -d '{"job_type":"email_sending","payload":{"recipient":"a@b.com","simulate_failure":true},"priority":"low","max_retries":2}'

# Watch the dashboard stats
curl http://localhost:8000/dashboard/stats
```

## 8. Frontend

The dashboard ("Regia") uses a royal red / gold command-room theme:
deep crimson panels, gold hairline borders, a wax-seal badge per job
priority, jewel-toned status pills (sapphire = running, emerald =
completed, rose = failed), and a live "Proceedings" feed driven by the
WebSocket stream. It polls `/dashboard/stats` and `/jobs` every few
seconds as a fallback and applies live WebSocket events on top for
near-instant updates.

## 9. Configuration

All settings are environment variables (see `backend/.env.example`):
`DATABASE_URL`, `REDIS_URL`, `WORKER_CONCURRENCY`,
`VISIBILITY_TIMEOUT_SECONDS`, `DEFAULT_MAX_RETRIES`,
`RETRY_BACKOFF_BASE_SECONDS`, `RATE_LIMIT_PER_MINUTE`,
`ENABLE_SCHEDULER`, `SCHEDULED_JOB_INTERVAL_MINUTES`.

## 10. Project structure

```
job_queue_system/
├── backend/
│   ├── app/
│   │   ├── main.py                # FastAPI app, startup/shutdown hooks
│   │   ├── config.py              # Settings (env-driven)
│   │   ├── database.py            # SQLAlchemy engine/session
│   │   ├── models.py              # Job, JobLog ORM models
│   │   ├── schemas.py             # Pydantic request/response models
│   │   ├── logging_config.py      # Structured JSON logging
│   │   ├── routes/                # jobs.py, dashboard.py, websocket.py
│   │   ├── services/              # job_service.py, queue_manager.py
│   │   ├── workers/               # worker.py, processors.py, scheduler.py
│   │   └── middleware/            # rate_limit.py
│   ├── run_worker.py              # Worker process entrypoint
│   ├── requirements.txt
│   ├── Dockerfile / Dockerfile.worker
│   └── .env.example
├── frontend/                      # React + Vite dashboard
│   └── src/
│       ├── App.jsx, api.js, index.css
│       └── components/            # Sidebar, StatsGrid, JobsTable, JobForm, JobDetail, ActivityFeed, Badges
├── docker-compose.yml
└── README.md
```
