# QA Enhancer + Playwright API Testing Builder (Modular)

This project takes a PRD/details payload and generates 4 artifacts per job:
1) Enhanced QA Spec (DSPy 2-stage + repair)
2) Enhanced API Testing Plan (LLM builder + validation/repair)
3) Playwright API Testing Project (multi-file TS code output) **stored both**:
   - as DOCX (for convenient review)
   - as real files under `jobs/<job_id>/playwright_project/`
4) Endpoints Blueprint (full endpoint specs incl. headers/payload/params + validation/repair)

## Run
```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

export NOVITA_API_KEY="..."
uvicorn app.main:app --reload --port 8000
```

## Docker (Production)
```bash
# from repo root
export NOVITA_API_KEY="..."
docker compose up --build
```

Optional env vars for Docker:
- `APP_ENV=production` (default in compose; enforces NOVITA_API_KEY)
- `UVICORN_WORKERS=2`
- `WRITE_DOCX=true` (set to `false` to skip DOCX generation for faster runs)
- `JOBS_DIR=/app/jobs`
- `NOVITA_BASE_URL`, `NOVITA_ENHANCE_MODEL`, `NOVITA_BUILDER_MODEL`

## API
- POST /jobs
- GET  /jobs/{job_id}
- GET  /jobs/{job_id}/files
- GET  /jobs/{job_id}/playwright-project (lists generated playwright files)
- POST /jobs/{job_id}/execute (runs Playwright tests for the job)

## Notes
- Job outputs are stored under `./jobs/<job_id>/`
- Playwright file parsing uses `### FILE: path` delimiters and writes only within the job directory.
- Execution logs are written to `playwright_install.log` and `playwright_run.log` under the job directory.
- The generated env var list is written to `env_vars.txt` under the job directory (one key per line).
- On execution failures, `playwright_error_context.json` is written with log tail and error file context.
- You can pass `env` overrides and enable `auto_fix` (with optional `rerun_after_fix`) when calling `/jobs/{job_id}/execute`.
- When auto-fix runs, `playwright_fix.json` is written with the original and fixed file content (truncated).
