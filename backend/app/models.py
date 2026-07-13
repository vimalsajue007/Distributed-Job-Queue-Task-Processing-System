import enum
import uuid
from datetime import datetime

from sqlalchemy import Column, String, DateTime, Integer, Text, Enum, ForeignKey, Float
from sqlalchemy.orm import relationship

from app.database import Base


def gen_uuid() -> str:
    return str(uuid.uuid4())


class JobStatus(str, enum.Enum):
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"
    DEAD_LETTERED = "dead_lettered"


class JobPriority(str, enum.Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


class JobType(str, enum.Enum):
    FILE_PROCESSING = "file_processing"
    DATA_TRANSFORMATION = "data_transformation"
    EMAIL_SENDING = "email_sending"
    REPORT_GENERATION = "report_generation"


class Job(Base):
    __tablename__ = "jobs"

    id = Column(String, primary_key=True, default=gen_uuid)
    job_type = Column(Enum(JobType), nullable=False)
    payload = Column(Text, nullable=False, default="{}")
    priority = Column(Enum(JobPriority), nullable=False, default=JobPriority.MEDIUM)
    status = Column(Enum(JobStatus), nullable=False, default=JobStatus.PENDING, index=True)

    retries = Column(Integer, nullable=False, default=0)
    max_retries = Column(Integer, nullable=False, default=3)

    result = Column(Text, nullable=True)
    error = Column(Text, nullable=True)

    created_at = Column(DateTime, default=datetime.utcnow, index=True)
    started_at = Column(DateTime, nullable=True)
    completed_at = Column(DateTime, nullable=True)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    processing_time_seconds = Column(Float, nullable=True)

    logs = relationship("JobLog", back_populates="job", cascade="all, delete-orphan")


class JobLog(Base):
    __tablename__ = "job_logs"

    id = Column(Integer, primary_key=True, autoincrement=True)
    job_id = Column(String, ForeignKey("jobs.id"), index=True)
    timestamp = Column(DateTime, default=datetime.utcnow)
    level = Column(String, default="INFO")
    message = Column(Text)

    job = relationship("Job", back_populates="logs")
