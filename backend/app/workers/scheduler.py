"""
Bonus feature: cron-like scheduled job submission using APScheduler.

This demonstrates recurring jobs (e.g. "generate a report every 30 minutes")
without needing a full cron daemon. It runs inside the FastAPI process on
startup when ENABLE_SCHEDULER=true.
"""
from apscheduler.schedulers.asyncio import AsyncIOScheduler

from app.config import settings
from app.database import session_scope
from app.schemas import JobCreateRequest
from app.models import JobType, JobPriority
from app.services import job_service
from app.logging_config import setup_logging

logger = setup_logging("scheduler")

_scheduler: AsyncIOScheduler | None = None


def _submit_scheduled_report():
    with session_scope() as db:
        req = JobCreateRequest(
            job_type=JobType.REPORT_GENERATION,
            payload={"report_name": "scheduled_summary_report", "pages": 3},
            priority=JobPriority.LOW,
        )
        job = job_service.create_job(db, req)
        logger.info(f"Scheduler submitted recurring report job {job.id}")


def start_scheduler() -> AsyncIOScheduler:
    global _scheduler
    _scheduler = AsyncIOScheduler()
    _scheduler.add_job(
        _submit_scheduled_report,
        "interval",
        minutes=settings.SCHEDULED_JOB_INTERVAL_MINUTES,
        id="scheduled_report_generation",
        replace_existing=True,
    )
    _scheduler.start()
    logger.info(f"Scheduler started: report generation every {settings.SCHEDULED_JOB_INTERVAL_MINUTES}m")
    return _scheduler


def stop_scheduler():
    if _scheduler:
        _scheduler.shutdown(wait=False)
