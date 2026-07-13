"""
Job type -> processing function.

Each processor:
  - receives the decoded payload dict
  - may raise an exception to simulate/represent failure (the worker layer
    handles retries / DLQ)
  - returns a JSON-serialisable result dict on success

These are deliberately simulated (sleep-based) so the assignment can be
graded without needing real files / SMTP / etc, but the structure is exactly
where you'd plug in real file I/O, pandas transforms, an email provider SDK,
or a PDF/report generator.
"""
import asyncio
import random
import time
from typing import Any, Dict


class JobProcessingError(Exception):
    """Raised by a processor to indicate the job failed."""


async def process_file_processing(payload: Dict[str, Any]) -> Dict[str, Any]:
    filename = payload.get("filename", "unknown.txt")
    lines = int(payload.get("lines", 100))
    duration = min(0.05 * (lines / 100), 5) + random.uniform(0.2, 0.8)
    await asyncio.sleep(duration)
    if payload.get("simulate_failure"):
        raise JobProcessingError(f"Simulated failure while processing file '{filename}'")
    return {"filename": filename, "lines_processed": lines, "duration_seconds": round(duration, 3)}


async def process_data_transformation(payload: Dict[str, Any]) -> Dict[str, Any]:
    records = int(payload.get("records", 500))
    transformation = payload.get("transformation", "normalize")
    duration = min(0.01 * (records / 100), 4) + random.uniform(0.2, 0.6)
    await asyncio.sleep(duration)
    if payload.get("simulate_failure"):
        raise JobProcessingError(f"Simulated failure during '{transformation}' transformation")
    return {"records_transformed": records, "transformation": transformation, "duration_seconds": round(duration, 3)}


async def process_email_sending(payload: Dict[str, Any]) -> Dict[str, Any]:
    recipient = payload.get("recipient", "unknown@example.com")
    duration = random.uniform(0.3, 1.2)
    await asyncio.sleep(duration)
    if payload.get("simulate_failure") or random.random() < float(payload.get("failure_rate", 0.0)):
        raise JobProcessingError(f"Simulated SMTP failure sending to {recipient}")
    return {"recipient": recipient, "status": "sent", "duration_seconds": round(duration, 3)}


async def process_report_generation(payload: Dict[str, Any]) -> Dict[str, Any]:
    report_name = payload.get("report_name", "report")
    pages = int(payload.get("pages", 5))
    duration = min(0.3 * pages, 6) + random.uniform(0.2, 0.9)
    await asyncio.sleep(duration)
    if payload.get("simulate_failure"):
        raise JobProcessingError(f"Simulated failure generating report '{report_name}'")
    return {"report_name": report_name, "pages": pages, "duration_seconds": round(duration, 3)}


PROCESSORS = {
    "file_processing": process_file_processing,
    "data_transformation": process_data_transformation,
    "email_sending": process_email_sending,
    "report_generation": process_report_generation,
}


async def run_processor(job_type: str, payload: Dict[str, Any]) -> Dict[str, Any]:
    fn = PROCESSORS.get(job_type)
    if fn is None:
        raise JobProcessingError(f"Unknown job type: {job_type}")
    start = time.time()
    result = await fn(payload)
    result["_elapsed"] = round(time.time() - start, 3)
    return result
