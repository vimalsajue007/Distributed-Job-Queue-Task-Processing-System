"""
Worker process.

Run one or more independent OS processes of this module to scale out
horizontally (`python run_worker.py`, launched N times, or via
docker-compose `--scale worker=3`). Each process runs WORKER_CONCURRENCY
concurrent asyncio tasks, so a single process already handles many jobs
"at once" (I/O-bound simulated work), while multiple processes give you
true multi-core / multi-machine scaling.

Reliability guarantees implemented here:
  1. Jobs are claimed (moved to the `processing` hash) before work starts.
     If the worker crashes mid-job, the reaper (running in every worker
     process) will notice the stale claim and requeue it - no job is lost.
  2. Failures are retried up to `max_retries` with exponential backoff.
  3. Jobs that exhaust their retries are moved to the Dead Letter Queue
     and marked DEAD_LETTERED in the DB, instead of disappearing silently.
  4. Cancellation is honoured both before a job starts and is skipped if
     requested while it's sitting in the queue.
  5. SIGINT/SIGTERM trigger a graceful shutdown: in-flight jobs are allowed
     to finish before the process exits.
"""
import asyncio
import json
import signal
import time
import uuid
from datetime import datetime

from app.config import settings
from app.database import session_scope
from app.models import Job, JobStatus
from app.services.queue_manager import QueueManager
from app.workers.processors import run_processor, JobProcessingError
from app.logging_config import setup_logging

logger = setup_logging("worker")


class Worker:
    def __init__(self, worker_id: str | None = None, concurrency: int | None = None):
        self.worker_id = worker_id or f"worker-{uuid.uuid4().hex[:8]}"
        self.concurrency = concurrency or settings.WORKER_CONCURRENCY
        self.queue = QueueManager()
        self._shutdown = asyncio.Event()

    # ------------------------------------------------------------------ run
    async def run(self):
        logger.info(f"Starting {self.worker_id} with concurrency={self.concurrency}")
        loop = asyncio.get_running_loop()
        for sig in (signal.SIGINT, signal.SIGTERM):
            try:
                loop.add_signal_handler(sig, self._trigger_shutdown)
            except NotImplementedError:
                pass  # Windows

        tasks = [asyncio.create_task(self._worker_loop(i)) for i in range(self.concurrency)]
        tasks.append(asyncio.create_task(self._reaper_loop()))
        await self._shutdown.wait()
        logger.info(f"{self.worker_id}: shutdown signal received, draining in-flight jobs...")
        await asyncio.gather(*tasks, return_exceptions=True)
        logger.info(f"{self.worker_id}: stopped cleanly")

    def _trigger_shutdown(self):
        self._shutdown.set()

    # ----------------------------------------------------------- main loop
    async def _worker_loop(self, slot: int):
        slot_name = f"{self.worker_id}#{slot}"
        while not self._shutdown.is_set():
            job_id = await asyncio.to_thread(self.queue.dequeue, 5)
            if job_id is None:
                continue  # timed out waiting, loop again (also re-checks shutdown flag)
            await self._handle_job(job_id, slot_name)

    async def _handle_job(self, job_id: str, slot_name: str):
        if self.queue.is_cancelled(job_id):
            self.queue.clear_cancel_flag(job_id)
            logger.info(f"Skipping cancelled job {job_id}", extra={"job_id": job_id, "worker_id": slot_name})
            return

        self.queue.mark_processing(job_id)

        with session_scope() as db:
            job = db.query(Job).filter(Job.id == job_id).first()
            if job is None:
                logger.warning(f"Job {job_id} vanished from DB, dropping", extra={"job_id": job_id})
                self.queue.ack(job_id)
                return
            if job.status == JobStatus.CANCELLED:
                self.queue.ack(job_id)
                return

            job.status = JobStatus.RUNNING
            job.started_at = datetime.utcnow()
            db.add(job)
            self._log(db, job_id, f"Picked up by {slot_name} (attempt {job.retries + 1})")
            job_type, payload, priority = job.job_type.value, json.loads(job.payload), job.priority.value
            max_retries = job.max_retries

        self.queue.publish_event({"type": "job_started", "job_id": job_id, "status": "running"})

        start = time.monotonic()
        try:
            result = await run_processor(job_type, payload)
            elapsed = time.monotonic() - start
            with session_scope() as db:
                job = db.query(Job).filter(Job.id == job_id).first()
                job.status = JobStatus.COMPLETED
                job.completed_at = datetime.utcnow()
                job.processing_time_seconds = round(elapsed, 3)
                job.result = json.dumps(result)
                db.add(job)
                self._log(db, job_id, f"Completed successfully in {elapsed:.2f}s")
            self.queue.ack(job_id)
            self.queue.publish_event({"type": "job_completed", "job_id": job_id, "status": "completed"})

        except Exception as exc:  # noqa: BLE001 - we want to catch processor errors broadly
            elapsed = time.monotonic() - start
            await self._handle_failure(job_id, str(exc), max_retries, priority, elapsed)

    async def _handle_failure(self, job_id: str, error_msg: str, max_retries: int, priority: str, elapsed: float):
        with session_scope() as db:
            job = db.query(Job).filter(Job.id == job_id).first()
            job.retries += 1
            job.error = error_msg
            retries = job.retries

            if retries <= max_retries:
                job.status = JobStatus.PENDING
                self._log(
                    db, job_id,
                    f"Failed (attempt {retries}/{max_retries}): {error_msg}. Will retry.",
                    level="WARNING",
                )
                db.add(job)
                backoff = settings.RETRY_BACKOFF_BASE_SECONDS * (2 ** (retries - 1))
                self.queue.requeue(job_id, priority, delay_seconds=backoff)
                self.queue.publish_event({
                    "type": "job_retry", "job_id": job_id, "status": "pending",
                    "retries": retries, "max_retries": max_retries,
                })
            else:
                job.status = JobStatus.DEAD_LETTERED
                job.completed_at = datetime.utcnow()
                job.processing_time_seconds = round(elapsed, 3)
                self._log(
                    db, job_id,
                    f"Exceeded max retries ({max_retries}). Moving to dead-letter queue: {error_msg}",
                    level="ERROR",
                )
                db.add(job)
                self.queue.move_to_dlq(job_id, error_msg)
                self.queue.publish_event({"type": "job_dead_lettered", "job_id": job_id, "status": "dead_lettered"})

    # -------------------------------------------------------------- reaper
    async def _reaper_loop(self):
        """Detects jobs claimed by a worker that crashed (visibility timeout
        exceeded) and puts them back on the queue so they aren't lost."""
        while not self._shutdown.is_set():
            await asyncio.sleep(settings.REAPER_INTERVAL_SECONDS)
            stale = self.queue.reap_stale_jobs(settings.VISIBILITY_TIMEOUT_SECONDS)
            for job_id, age in stale:
                with session_scope() as db:
                    job = db.query(Job).filter(Job.id == job_id).first()
                    if job is None or job.status in (JobStatus.COMPLETED, JobStatus.CANCELLED, JobStatus.DEAD_LETTERED):
                        self.queue.ack(job_id)
                        continue
                    priority = job.priority.value
                    self._log(
                        db, job_id,
                        f"Detected crashed/stalled worker (claim age {age:.1f}s > "
                        f"{settings.VISIBILITY_TIMEOUT_SECONDS}s). Requeuing job.",
                        level="WARNING",
                    )
                    job.status = JobStatus.PENDING
                    db.add(job)
                self.queue.requeue(job_id, priority)
                logger.warning(f"Reaped stale job {job_id} (age={age:.1f}s)", extra={"job_id": job_id})

    @staticmethod
    def _log(db, job_id: str, message: str, level: str = "INFO"):
        from app.models import JobLog
        db.add(JobLog(job_id=job_id, message=message, level=level))
        logger.info(message, extra={"job_id": job_id})
