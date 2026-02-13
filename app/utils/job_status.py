import json
from pathlib import Path
from typing import Any, Dict

from app.utils.io import write_json

def load_job_status(job_dir: Path) -> Dict[str, Any]:
    status_file = job_dir / "job.json"
    return json.loads(status_file.read_text(encoding="utf-8"))

async def save_job_status(job_dir: Path, status: Dict[str, Any]) -> None:
    tmp = job_dir / "job.json.tmp"
    write_json(status, tmp)
    tmp.replace(job_dir / "job.json")
