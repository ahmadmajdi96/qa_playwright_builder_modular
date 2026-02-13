from typing import Any, Dict, Optional
from pydantic import BaseModel, Field

class StartJobRequest(BaseModel):
    job_id: str = Field(..., description="Client-provided job id (letters/numbers/._-)")
    details: str = Field(..., min_length=20, description="PRD/details to enhance and generate SQA+Playwright artifacts")

class StartJobResponse(BaseModel):
    job_id: str
    state: str
    job_dir: str

class JobStatusResponse(BaseModel):
    job_id: str
    state: str
    error: Optional[str] = None
    files: Dict[str, str]
    enhance: Optional[Dict[str, Any]] = None
    build: Optional[Dict[str, Any]] = None
    execute: Optional[Dict[str, Any]] = None
    created_at_unix: float
    updated_at_unix: float


class ExecuteJobRequest(BaseModel):
    env: Optional[Dict[str, str]] = Field(
        default=None,
        description="Environment variables to pass to the Playwright execution",
    )
    auto_fix: bool = Field(
        default=False,
        description="Attempt to auto-fix Playwright failures by sending logs and file content to the model",
    )
    rerun_after_fix: bool = Field(
        default=False,
        description="Re-run Playwright tests after an auto-fix is applied",
    )
