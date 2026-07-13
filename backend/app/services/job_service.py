import json
from datetime import datetime
from typing import Optional

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.config import settings
from app.models import Job, JobLog, JobStatus, JobPriority
from app.schemas import JobCreateRequest
from app.services.queue_manager import queue_manager
from app.logging_config import setup_logging

logger = setup_logging("job_service")


def _log(db: Session, job_id: str, message: str, level: str = "INFO") -> None:
    db.add(JobLog(job_id=job_id, message=message, level=level))
    db.commit()
    logger.info(message, extra={"job_id": job_id})


def create_job(db: Session, req: JobCreateRequest) -> Job:
    job = Job(
        job_type=req.job_type,
        payload=json.dumps(req.payload),
        priority=req.priority,
        status=JobStatus.PENDING,
        max_retries=req.max_retries if req.max_retries is not None else settings.DEFAULT_MAX_RETRIES,
    )
    db.add(job)
    db.commit()
    db.refresh(job)

    queue_manager.enqueue(job.id, job.priority.value)
    _log(db, job.id, f"Job created and enqueued (type={job.job_type.value}, priority={job.priority.value})")
    queue_manager.publish_event({"type": "job_created", "job_id": job.id, "status": job.status.value})
    return job


def get_job(db: Session, job_id: str) -> Optional[Job]:
    return db.query(Job).filter(Job.id == job_id).first()


def list_jobs(
    db: Session,
    status: Optional[JobStatus] = None,
    priority: Optional[JobPriority] = None,
    job_type: Optional[str] = None,
    limit: int = 50,
    offset: int = 0,
):
    q = db.query(Job)
    if status:
        q = q.filter(Job.status == status)
    if priority:
        q = q.filter(Job.priority == priority)
    if job_type:
        q = q.filter(Job.job_type == job_type)
    total = q.count()
    items = q.order_by(Job.created_at.desc()).offset(offset).limit(limit).all()
    return total, items


def get_job_logs(db: Session, job_id: str):
    return db.query(JobLog).filter(JobLog.job_id == job_id).order_by(JobLog.timestamp.asc()).all()


def cancel_job(db: Session, job_id: str) -> Optional[Job]:
    job = get_job(db, job_id)
    if not job:
        return None
    if job.status in (JobStatus.COMPLETED, JobStatus.FAILED, JobStatus.DEAD_LETTERED, JobStatus.CANCELLED):
        return job  # already terminal, nothing to do
    queue_manager.request_cancel(job_id)
    job.status = JobStatus.CANCELLED
    job.completed_at = datetime.utcnow()
    db.commit()
    db.refresh(job)
    _log(db, job.id, "Job cancellation requested by user")
    queue_manager.publish_event({"type": "job_cancelled", "job_id": job.id, "status": job.status.value})
    return job


def get_dashboard_stats(db: Session):
    total = db.query(func.count(Job.id)).scalar()

    def count_status(status: JobStatus):
        return db.query(func.count(Job.id)).filter(Job.status == status).scalar()

    avg_time = (
        db.query(func.avg(Job.processing_time_seconds))
        .filter(Job.processing_time_seconds.isnot(None))
        .scalar()
    )

    by_type = dict(
        db.query(Job.job_type, func.count(Job.id)).group_by(Job.job_type).all()
    )
    by_type = {k.value if hasattr(k, "value") else k: v for k, v in by_type.items()}

    by_priority = dict(
        db.query(Job.priority, func.count(Job.id)).group_by(Job.priority).all()
    )
    by_priority = {k.value if hasattr(k, "value") else k: v for k, v in by_priority.items()}

    queue_stats = queue_manager.stats()

    return {
        "total_jobs": total or 0,
        "pending_jobs": count_status(JobStatus.PENDING) or 0,
        "running_jobs": count_status(JobStatus.RUNNING) or 0,
        "completed_jobs": count_status(JobStatus.COMPLETED) or 0,
        "failed_jobs": count_status(JobStatus.FAILED) or 0,
        "cancelled_jobs": count_status(JobStatus.CANCELLED) or 0,
        "dead_lettered_jobs": count_status(JobStatus.DEAD_LETTERED) or 0,
        "avg_processing_time_seconds": round(avg_time, 3) if avg_time else None,
        "jobs_by_type": by_type,
        "jobs_by_priority": by_priority,
        **queue_stats,
    }
