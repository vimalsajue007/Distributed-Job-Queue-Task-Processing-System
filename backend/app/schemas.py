from datetime import datetime
from typing import Optional, Any, Dict, List

from pydantic import BaseModel, Field

from app.models import JobStatus, JobPriority, JobType


class JobCreateRequest(BaseModel):
    job_type: JobType
    payload: Dict[str, Any] = Field(default_factory=dict)
    priority: JobPriority = JobPriority.MEDIUM
    max_retries: Optional[int] = None


class JobResponse(BaseModel):
    id: str
    job_type: JobType
    priority: JobPriority
    status: JobStatus
    payload: str
    retries: int
    max_retries: int
    result: Optional[str] = None
    error: Optional[str] = None
    created_at: datetime
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    processing_time_seconds: Optional[float] = None

    class Config:
        from_attributes = True


class JobLogResponse(BaseModel):
    timestamp: datetime
    level: str
    message: str

    class Config:
        from_attributes = True


class JobListResponse(BaseModel):
    total: int
    items: List[JobResponse]


class DashboardStats(BaseModel):
    total_jobs: int
    pending_jobs: int
    running_jobs: int
    completed_jobs: int
    failed_jobs: int
    cancelled_jobs: int
    dead_lettered_jobs: int
    avg_processing_time_seconds: Optional[float]
    queue_depth: int
    processing_in_flight: int
    dlq_depth: int
    jobs_by_type: Dict[str, int]
    jobs_by_priority: Dict[str, int]
