"""
Central configuration for the Job Queue System.
All values are overridable via environment variables / .env file.
"""
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    # --- Database ---
    DATABASE_URL: str = "sqlite:///./jobqueue.db"

    # --- Redis (broker + queue + pub/sub) ---
    REDIS_URL: str = "redis://localhost:6379/0"
    QUEUE_KEY: str = "jobqueue:pending"          # sorted set: score = priority+time
    PROCESSING_KEY: str = "jobqueue:processing"  # hash: job_id -> claimed_at timestamp
    DLQ_KEY: str = "jobqueue:dlq"                # list: dead-lettered job ids
    CANCELLED_KEY: str = "jobqueue:cancelled"    # set: job ids requested for cancellation
    PUBSUB_CHANNEL: str = "jobqueue:events"

    # --- Worker behaviour ---
    WORKER_CONCURRENCY: int = 4          # concurrent async tasks per worker process
    VISIBILITY_TIMEOUT_SECONDS: int = 30  # if a claimed job isn't ack'd in time, requeue it
    REAPER_INTERVAL_SECONDS: int = 10
    DEFAULT_MAX_RETRIES: int = 3
    RETRY_BACKOFF_BASE_SECONDS: float = 2.0  # exponential backoff base

    # --- API ---
    RATE_LIMIT_PER_MINUTE: int = 120
    CORS_ORIGINS: str = "*"

    # --- Scheduler (bonus cron-like jobs) ---
    ENABLE_SCHEDULER: bool = False
    SCHEDULED_JOB_INTERVAL_MINUTES: int = 30

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


settings = Settings()
