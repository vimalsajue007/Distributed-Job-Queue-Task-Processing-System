from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import settings
from app.database import init_db
from app.middleware.rate_limit import RateLimitMiddleware
from app.routes import jobs, dashboard, websocket
from app.logging_config import setup_logging

logger = setup_logging("api")

app = FastAPI(
    title="Async Job Queue System",
    description="Submit long-running jobs and process them asynchronously via background workers.",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[o.strip() for o in settings.CORS_ORIGINS.split(",")],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.add_middleware(RateLimitMiddleware)

app.include_router(jobs.router)
app.include_router(dashboard.router)
app.include_router(websocket.router)


@app.on_event("startup")
def on_startup():
    init_db()
    logger.info("Database initialised")
    websocket.start_listener()
    if settings.ENABLE_SCHEDULER:
        from app.workers.scheduler import start_scheduler
        start_scheduler()


@app.on_event("shutdown")
def on_shutdown():
    websocket.stop_listener()
    if settings.ENABLE_SCHEDULER:
        from app.workers.scheduler import stop_scheduler
        stop_scheduler()


@app.get("/health")
def health():
    return {"status": "ok"}
