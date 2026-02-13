import time
from pathlib import Path
from typing import Any, Dict

from app.core.config import settings
from app.core.jobs import JOBS_DIR
from app.utils.io import write_docx, write_text, write_json
from app.utils.job_status import save_job_status
from app.services.enhancer import TwoStageEnhancer, EnhanceResult
from app.services.builders import (
    build_testing_plan_with_validation,
    build_playwright_project_with_validation,
    build_endpoints_blueprint_with_validation,
)
from app.utils.playwright_files import write_file_bundle
from app.utils.playwright_env import extract_env_keys

async def run_job(job_id: str, details: str) -> None:
    job_dir = (JOBS_DIR / job_id).resolve()
    job_dir.mkdir(parents=True, exist_ok=True)

    status: Dict[str, Any] = {
        "job_id": job_id,
        "state": "running",
        "created_at_unix": time.time(),
        "updated_at_unix": time.time(),
        "error": None,
        "enhance": None,
        "build": None,
        "execute": None,
        "files": {
            "original_txt": str((job_dir / "original.txt").name),
            "enhanced_docx": str((job_dir / "enhanced_sqa_spec.docx").name),
            "backend_docx": str((job_dir / "enhanced_testing_plan.docx").name),
            "frontend_docx": str((job_dir / "playwright_api_project.docx").name),
            "system_requirements_docx": str((job_dir / "endpoints_blueprint.docx").name),
            "job_json": str((job_dir / "job.json").name),
        },
    }

    await save_job_status(job_dir, status)

    try:
        write_text(details, job_dir / "original.txt")

        enhancer = TwoStageEnhancer()
        import asyncio
        enhance_result: EnhanceResult = await asyncio.to_thread(enhancer.run, details, settings.max_repairs_enhance)

        if not enhance_result.validation["ok"]:
            raise RuntimeError(f"Enhanced prompt failed validation: {enhance_result.validation}")

        write_docx(
            enhance_result.enhanced_prompt,
            job_dir / "enhanced_sqa_spec.docx",
            title=f"Enhanced SQA Spec (Playwright API Testing) (Job {job_id})",
        )

        status["enhance"] = {
            "repairs_done": enhance_result.repairs_done,
            "validation": enhance_result.validation,
            "module_map_preview": (
                (enhance_result.module_map[:2000] + "…")
                if len(enhance_result.module_map) > 2000
                else enhance_result.module_map
            ),
        }
        status["updated_at_unix"] = time.time()
        await save_job_status(job_dir, status)

        testing_plan, testing_plan_v, testing_plan_repairs = await build_testing_plan_with_validation(
            enhance_result.enhanced_prompt, settings.max_repairs_build
        )
        if not testing_plan_v["ok"]:
            raise RuntimeError(f"Enhanced testing plan failed validation after repairs: {testing_plan_v}")
        write_docx(testing_plan, job_dir / "enhanced_testing_plan.docx", title=f"Enhanced API Testing Plan (Job {job_id})")

        playwright_project_text, pw_v, pw_repairs = await build_playwright_project_with_validation(
            enhance_result.enhanced_prompt, testing_plan, settings.max_repairs_build
        )
        if not pw_v["ok"]:
            raise RuntimeError(f"Playwright project output failed validation after repairs: {pw_v}")

        # 1) Keep DOCX output for review
        write_docx(playwright_project_text, job_dir / "playwright_api_project.docx", title=f"Playwright API Project (Multi-file) (Job {job_id})")

        # 2) ALSO write real files under jobs/<id>/playwright_project/
        project_dir = job_dir / "playwright_project"
        bundle_result = write_file_bundle(playwright_project_text, project_dir)

        # Save a manifest for transparency/debugging
        write_json(bundle_result, job_dir / "playwright_project_manifest.json")
        # Save env var list for execution (one key per line)
        env_keys = extract_env_keys(project_dir)
        env_vars_file = job_dir / "env_vars.txt"
        write_text("\n".join(env_keys) + ("\n" if env_keys else ""), env_vars_file)

        endpoints_blueprint, ep_v, ep_repairs = await build_endpoints_blueprint_with_validation(
            enhance_result.enhanced_prompt, testing_plan, playwright_project_text, settings.max_repairs_build
        )
        if not ep_v["ok"]:
            raise RuntimeError(f"Endpoints blueprint failed validation after repairs: {ep_v}")
        write_docx(endpoints_blueprint, job_dir / "endpoints_blueprint.docx", title=f"Endpoints Blueprint (Payloads/Headers/Params) (Job {job_id})")

        status["build"] = {
            "enhanced_testing_plan": {"repairs_done": testing_plan_repairs, "validation": testing_plan_v},
            "playwright_api_project": {
                "repairs_done": pw_repairs,
                "validation": pw_v,
                "files_written": bundle_result.get("written", []),
                "files_skipped": bundle_result.get("skipped", []),
                "playwright_project_dir": str(project_dir),
                "env_vars_file": str(env_vars_file),
                "env_vars": env_keys,
            },
            "endpoints_blueprint": {"repairs_done": ep_repairs, "validation": ep_v},
        }
        status["state"] = "done"
        status["updated_at_unix"] = time.time()
        await save_job_status(job_dir, status)

    except Exception as e:
        status["state"] = "failed"
        status["error"] = str(e)
        status["updated_at_unix"] = time.time()
        await save_job_status(job_dir, status)
