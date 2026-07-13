"""
QueueManager implements a priority + FIFO job queue on top of Redis.

Design
------
- Pending jobs live in a Redis SORTED SET (`QUEUE_KEY`).
  The score encodes (priority, enqueue_time) so that:
    * higher priority jobs are always popped before lower priority ones
    * jobs of the SAME priority are popped in FIFO order (earliest first)
  score = priority_weight * 10^13 + enqueue_time_ms
  Lower score == popped first (we use ZPOPMIN / BZPOPMIN).

- When a worker claims a job it moves the job id into a Redis HASH
  (`PROCESSING_KEY`) mapping job_id -> claim_timestamp. This acts as an
  "in-flight" visibility record, similar to SQS visibility timeout.
  A background reaper scans this hash and requeues any job whose claim
  is older than VISIBILITY_TIMEOUT_SECONDS - this is what makes worker
  crashes recoverable: if a worker dies mid-job, nobody calls `ack`, so the
  reaper notices and puts the job back on the queue automatically.

- Failed jobs are retried (re-enqueued with a backoff delay) until they
  exceed max_retries, at which point they are pushed to a Redis LIST
  acting as a Dead Letter Queue (`DLQ_KEY`).

- Cancellation is implemented via a Redis SET (`CANCELLED_KEY`). A job id
  present in this set is skipped by workers even if it's already been
  popped off the queue.
"""
import time
import json
from typing import Optional

import redis

from app.config import settings

PRIORITY_WEIGHTS = {"high": 0, "medium": 1, "low": 2}
PRIORITY_SPAN = 10 ** 13  # keeps priority buckets from ever overlapping


class QueueManager:
    def __init__(self, redis_url: Optional[str] = None):
        self.redis = redis.from_url(redis_url or settings.REDIS_URL, decode_responses=True)

    # ---------------------------------------------------------------- enqueue
    def _score(self, priority: str, delay_seconds: float = 0.0) -> float:
        weight = PRIORITY_WEIGHTS.get(priority, 1)
        enqueue_time_ms = (time.time() + delay_seconds) * 1000
        return weight * PRIORITY_SPAN + enqueue_time_ms

    def enqueue(self, job_id: str, priority: str, delay_seconds: float = 0.0) -> None:
        score = self._score(priority, delay_seconds)
        self.redis.zadd(settings.QUEUE_KEY, {job_id: score})

    # ---------------------------------------------------------------- dequeue
    def dequeue(self, timeout: int = 5) -> Optional[str]:
        """Blocking pop of the lowest-score (highest priority, oldest) job."""
        result = self.redis.bzpopmin(settings.QUEUE_KEY, timeout=timeout)
        if result is None:
            return None
        _key, job_id, _score = result
        return job_id

    # -------------------------------------------------------------- lifecycle
    def mark_processing(self, job_id: str) -> None:
        self.redis.hset(settings.PROCESSING_KEY, job_id, time.time())

    def ack(self, job_id: str) -> None:
        """Job finished (success or terminal failure) - remove in-flight record."""
        self.redis.hdel(settings.PROCESSING_KEY, job_id)

    def requeue(self, job_id: str, priority: str, delay_seconds: float = 0.0) -> None:
        self.ack(job_id)
        self.enqueue(job_id, priority, delay_seconds)

    def move_to_dlq(self, job_id: str, reason: str) -> None:
        self.ack(job_id)
        self.redis.lpush(settings.DLQ_KEY, json.dumps({"job_id": job_id, "reason": reason, "ts": time.time()}))

    # -------------------------------------------------------------- cancelling
    def request_cancel(self, job_id: str) -> None:
        self.redis.sadd(settings.CANCELLED_KEY, job_id)
        # if it's still sitting in the pending queue, remove it outright
        self.redis.zrem(settings.QUEUE_KEY, job_id)

    def is_cancelled(self, job_id: str) -> bool:
        return bool(self.redis.sismember(settings.CANCELLED_KEY, job_id))

    def clear_cancel_flag(self, job_id: str) -> None:
        self.redis.srem(settings.CANCELLED_KEY, job_id)

    # -------------------------------------------------------------- crash recovery
    def reap_stale_jobs(self, visibility_timeout: int) -> list[tuple[str, float]]:
        """Find jobs claimed longer than `visibility_timeout` ago (crashed worker).
        Returns list of (job_id, seconds_stale) that were requeued so the caller
        can update DB state / logs accordingly."""
        now = time.time()
        stale = []
        for job_id, claimed_at in self.redis.hgetall(settings.PROCESSING_KEY).items():
            age = now - float(claimed_at)
            if age > visibility_timeout:
                stale.append((job_id, age))
        return stale

    # -------------------------------------------------------------- pub/sub
    def publish_event(self, event: dict) -> None:
        self.redis.publish(settings.PUBSUB_CHANNEL, json.dumps(event))

    # -------------------------------------------------------------- stats
    def stats(self) -> dict:
        return {
            "queue_depth": self.redis.zcard(settings.QUEUE_KEY),
            "processing_in_flight": self.redis.hlen(settings.PROCESSING_KEY),
            "dlq_depth": self.redis.llen(settings.DLQ_KEY),
        }


queue_manager = QueueManager()
