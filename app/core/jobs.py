import asyncio
import re
from app.core.config import settings
from pathlib import Path

JOBS_DIR = settings.jobs_dir
JOBS_DIR.mkdir(parents=True, exist_ok=True)

JOB_LOCK = asyncio.Lock()

def safe_job_id(job_id: str) -> str:
    job_id = job_id.strip()
    if not job_id:
        raise ValueError("job_id is empty")
    if len(job_id) > 80:
        raise ValueError("job_id too long")
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.\-]{0,79}", job_id):
        raise ValueError("job_id must match [A-Za-z0-9][A-Za-z0-9_.-]*")
    return job_id
