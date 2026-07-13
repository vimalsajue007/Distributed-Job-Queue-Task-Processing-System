"""
Entrypoint for a standalone worker process.

Usage:
    python run_worker.py
    WORKER_ID=worker-1 python run_worker.py       # name it explicitly
    python run_worker.py & python run_worker.py & # run multiple instances

Workers are fully independent of the API server process - they only share
Redis (for the queue) and the database (for job state), exactly as required
by "Workers should run independently from API server".
"""
import asyncio
import os

from app.database import init_db
from app.workers.worker import Worker

if __name__ == "__main__":
    init_db()
    worker_id = os.environ.get("WORKER_ID")
    worker = Worker(worker_id=worker_id)
    asyncio.run(worker.run())
