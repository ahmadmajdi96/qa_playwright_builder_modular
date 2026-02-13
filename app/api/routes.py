import time
from fastapi import APIRouter, HTTPException

from app.core.jobs import JOBS_DIR, JOB_LOCK, safe_job_id
from app.core.schemas import StartJobRequest, StartJobResponse, JobStatusResponse, ExecuteJobRequest
from app.services.runner import run_job
from app.services.executor import run_playwright_project
from app.utils.job_status import load_job_status, save_job_status
from app.utils.playwright_files import list_playwright_files
from app.utils.playwright_validation import validate_playwright_project_fs

router = APIRouter()

@router.get("/health")
def health():
    from app.core.config import settings
    return {
        "ok": True,
        "app_env": settings.app_env,
        "log_level": settings.log_level,
        "write_docx": settings.write_docx,
        "jobs_dir": str(JOBS_DIR),
        "novita_base_url": settings.novita_base_url,
        "enhance_model": settings.enhance_model,
        "builder_model": settings.builder_model,
    }

@router.post("/jobs", response_model=StartJobResponse)
async def start_job(req: StartJobRequest) -> StartJobResponse:
    try:
        job_id = safe_job_id(req.job_id)
    except ValueError as e:
        raise HTTPException(status_code=400, detail={"error": str(e)})

    job_dir = (JOBS_DIR / job_id).resolve()
    if not str(job_dir).startswith(str(JOBS_DIR)):
        raise HTTPException(status_code=400, detail={"error": "invalid job_id path"})

    async with JOB_LOCK:
        existing = job_dir.exists() and (job_dir / "job.json").exists()
        if existing:
            status = load_job_status(job_dir)
            return StartJobResponse(job_id=job_id, state=status.get("state", "unknown"), job_dir=str(job_dir))

        job_dir.mkdir(parents=True, exist_ok=True)
        import asyncio
        asyncio.create_task(run_job(job_id, req.details))

    return StartJobResponse(job_id=job_id, state="queued", job_dir=str(job_dir))

@router.get("/jobs/{job_id}", response_model=JobStatusResponse)
async def get_job(job_id: str) -> JobStatusResponse:
    try:
        job_id = safe_job_id(job_id)
    except ValueError as e:
        raise HTTPException(status_code=400, detail={"error": str(e)})

    job_dir = (JOBS_DIR / job_id).resolve()
    status_file = job_dir / "job.json"
    if not status_file.exists():
        raise HTTPException(status_code=404, detail={"error": "job not found"})

    status = load_job_status(job_dir)
    return JobStatusResponse(**status)

@router.get("/jobs/{job_id}/files")
async def list_job_files(job_id: str):
    try:
        job_id = safe_job_id(job_id)
    except ValueError as e:
        raise HTTPException(status_code=400, detail={"error": str(e)})

    job_dir = (JOBS_DIR / job_id).resolve()
    if not job_dir.exists():
        raise HTTPException(status_code=404, detail={"error": "job not found"})

    files = sorted([p.name for p in job_dir.iterdir() if p.is_file()])
    return {"job_id": job_id, "files": files, "job_dir": str(job_dir)}

@router.get("/jobs/{job_id}/playwright-project")
async def list_playwright_project_files(job_id: str):
    try:
        job_id = safe_job_id(job_id)
    except ValueError as e:
        raise HTTPException(status_code=400, detail={"error": str(e)})

    job_dir = (JOBS_DIR / job_id).resolve()
    if not job_dir.exists():
        raise HTTPException(status_code=404, detail={"error": "job not found"})

    project_dir = job_dir / "playwright_project"
    if not project_dir.exists():
        return {"job_id": job_id, "playwright_project_dir": str(project_dir), "files": []}

    files = list_playwright_files(project_dir)
    return {"job_id": job_id, "playwright_project_dir": str(project_dir), "files": files}


@router.post("/jobs/{job_id}/execute")
async def execute_job(job_id: str, req: ExecuteJobRequest | None = None):
    try:
        job_id = safe_job_id(job_id)
    except ValueError as e:
        raise HTTPException(status_code=400, detail={"error": str(e)})

    job_dir = (JOBS_DIR / job_id).resolve()
    status_file = job_dir / "job.json"
    if not status_file.exists():
        raise HTTPException(status_code=404, detail={"error": "job not found"})

    project_dir = job_dir / "playwright_project"
    if not project_dir.exists():
        raise HTTPException(status_code=400, detail={"error": "playwright_project_not_found"})

    validation = validate_playwright_project_fs(project_dir)
    validation_dict = {
        "ok": validation.ok,
        "errors": validation.errors,
        "warnings": validation.warnings,
        "files": validation.files,
    }

    async with JOB_LOCK:
        status = load_job_status(job_dir)
        if status.get("state") != "done":
            raise HTTPException(status_code=409, detail={"error": "job_not_ready", "state": status.get("state")})
        status["execute"] = {"state": "queued", "validation": validation_dict}
        status["updated_at_unix"] = time.time()
        await save_job_status(job_dir, status)

    if not validation.ok:
        async with JOB_LOCK:
            status = load_job_status(job_dir)
            status["execute"] = {"state": "failed_validation", "validation": validation_dict}
            status["updated_at_unix"] = time.time()
            await save_job_status(job_dir, status)
        raise HTTPException(status_code=400, detail={"error": "playwright_project_invalid", "validation": validation_dict})

    async with JOB_LOCK:
        status = load_job_status(job_dir)
        status["execute"] = {
            "state": "running",
            "validation": validation_dict,
            "started_at_unix": time.time(),
        }
        status["updated_at_unix"] = time.time()
        await save_job_status(job_dir, status)
        execute_snapshot = status["execute"]

    extra_env = req.env if req and req.env else None
    auto_fix = bool(req.auto_fix) if req else False
    rerun_after_fix = bool(req.rerun_after_fix) if req else False
    if rerun_after_fix and not auto_fix:
        auto_fix = True
    import asyncio

    async def _run_and_update() -> None:
        try:
            result = await asyncio.to_thread(
                run_playwright_project,
                project_dir,
                job_dir,
                extra_env,
                auto_fix,
                rerun_after_fix,
            )
        except Exception as exc:
            result = {
                "state": "failed",
                "error": str(exc),
                "ended_at_unix": time.time(),
            }
        async with JOB_LOCK:
            status = load_job_status(job_dir)
            status["execute"] = {"validation": validation_dict, **result}
            status["updated_at_unix"] = time.time()
            await save_job_status(job_dir, status)

    asyncio.create_task(_run_and_update())
    return execute_snapshot
