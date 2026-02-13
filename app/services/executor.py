import json
import os
import re
import subprocess
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

from app.core.config import settings
from app.services.novita_client import novita_chat
from app.services.prompts import build_playwright_fix_prompt

_ERROR_LOC_RE = re.compile(r"(?P<path>/[^\s:]+):(?P<line>\d+):(?P<col>\d+)")
_SYNTAX_ERROR_RE = re.compile(r"SyntaxError:\s+(?P<path>/[^\s:]+):.*\((?P<line>\d+):(?P<col>\d+)\)")
_FILE_HEADER_RE = re.compile(r"^###\s*FILE:\s*.+$", re.IGNORECASE)
_FENCE_RE = re.compile(r"^\s*(```|''')\s*([A-Za-z0-9_-]+)?\s*$")
_REQUIRE_STACK_RE = re.compile(r"^\s*-\s+(?P<path>/\S+)\s*$", re.MULTILINE)
_MISSING_MODULE_RE = re.compile(r"Cannot find module '([^']+)'")
_TRAILING_COMMA_RE = re.compile(r",\s*([}\]])")
_DOTENV_IMPORT_LINE_RE = re.compile(r"^\s*import\s+.*dotenv.*;?\s*$")
_DOTENV_REQUIRE_RE = re.compile(r"require\(['\"]dotenv['\"]\)")
_DOTENV_CONFIG_RE = re.compile(r"dotenv\.config\(\)\s*;?")
_UUID_IMPORT_RE = re.compile(r"import\s+\{\s*v4\s+as\s+uuidv4\s*\}\s+from\s+['\"]uuid['\"]\s*;?")
_UUID_REQUIRE_RE = re.compile(r"require\(['\"]uuid['\"]\)")
_SAFE_LOG_FN_RE = re.compile(r"^\s*export\s+function\s+safeLogResponse\s*\(")
_TEST_SHIPMENT_BLOCK_RE = re.compile(
    r"export\s+interface\s+TestShipment\s*\{[\s\S]*?\}\n",
    re.MULTILINE,
)
_GENERATE_SHIPMENT_RE = re.compile(
    r"static\s+generateShipment\s*\([\s\S]*?\n\s*\}\n",
    re.MULTILINE,
)


def _load_dotenv(dotenv_path: Path) -> Dict[str, str]:
    if not dotenv_path.exists():
        return {}
    env: Dict[str, str] = {}
    for raw in dotenv_path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip("'").strip('"')
        if key:
            env[key] = value
    return env

def _read_log_tail(log_path: Path, max_bytes: int = 20000) -> str:
    if not log_path.exists():
        return ""
    data = log_path.read_text(encoding="utf-8", errors="ignore")
    if len(data) <= max_bytes:
        return data
    return data[-max_bytes:]

def _extract_error_location(log_text: str) -> Dict[str, Any]:
    if not log_text:
        return {"error_file": None, "error_line": None, "error_col": None}
    m = _SYNTAX_ERROR_RE.search(log_text)
    if not m:
        stack_match = _REQUIRE_STACK_RE.search(log_text)
        if stack_match:
            return {"error_file": stack_match.group("path"), "error_line": None, "error_col": None}
        m = _ERROR_LOC_RE.search(log_text)
    if not m:
        return {"error_file": None, "error_line": None, "error_col": None}
    return {
        "error_file": m.group("path"),
        "error_line": int(m.group("line")),
        "error_col": int(m.group("col")),
    }

def _resolve_project_path(project_dir: Path, file_path: Optional[str]) -> Optional[Path]:
    if not file_path:
        return None
    candidate = Path(file_path)
    if not candidate.is_absolute():
        candidate = (project_dir / file_path).resolve()
    else:
        candidate = candidate.resolve()
    project_root = project_dir.resolve()
    if not str(candidate).startswith(str(project_root)):
        return None
    if not candidate.exists():
        return None
    return candidate

def _pick_fix_target(
    project_dir: Path,
    error_file: Optional[str],
    log_tail: str,
) -> Optional[Path]:
    missing = _MISSING_MODULE_RE.search(log_tail or "")
    if missing:
        if missing.group(1) == "dotenv":
            config_path = _resolve_project_path(project_dir, error_file) or (project_dir / "playwright.config.ts")
            if config_path and config_path.exists():
                return config_path.resolve()
        resolved = _resolve_project_path(project_dir, error_file)
        if resolved:
            return resolved
        pkg = project_dir / "package.json"
        if pkg.exists():
            return pkg.resolve()
    return _resolve_project_path(project_dir, error_file)

def _read_error_snippet(file_path: Path, line: Optional[int], context: int = 3) -> str:
    if not file_path.exists() or line is None:
        return ""
    lines = file_path.read_text(encoding="utf-8", errors="ignore").splitlines()
    start = max(0, line - context - 1)
    end = min(len(lines), line + context)
    snippet = []
    for idx in range(start, end):
        prefix = ">>" if (idx + 1) == line else "  "
        snippet.append(f"{prefix} {idx+1:4d} | {lines[idx]}")
    return "\n".join(snippet)

def _strip_model_wrappers(text: str) -> str:
    lines = (text or "").splitlines()
    while lines and not lines[0].strip():
        lines.pop(0)
    if lines and _FILE_HEADER_RE.match(lines[0].strip()):
        lines = lines[1:]
    if lines and _FENCE_RE.match(lines[0].strip()):
        fence = lines[0].strip().split()[0]
        lines = lines[1:]
        while lines and not lines[0].strip():
            lines.pop(0)
        while lines and not lines[-1].strip():
            lines.pop()
        if lines and _FENCE_RE.match(lines[-1].strip()) and lines[-1].strip().startswith(fence):
            lines = lines[:-1]
    cleaned = "\n".join(lines).strip()
    if not cleaned:
        return ""
    return cleaned + "\n"

def _clean_json_text(text: str) -> str:
    cleaned = (text or "").strip()
    if cleaned.startswith("\ufeff"):
        cleaned = cleaned.lstrip("\ufeff")
    cleaned = re.sub(r"^\s*//.*$", "", cleaned, flags=re.MULTILINE)
    cleaned = re.sub(r"/\*.*?\*/", "", cleaned, flags=re.DOTALL)
    cleaned = _TRAILING_COMMA_RE.sub(r"\1", cleaned)
    return cleaned.strip()

def _apply_missing_module_fix(pkg_text: str, module_name: str) -> Optional[str]:
    cleaned = _clean_json_text(pkg_text)
    try:
        pkg = json.loads(cleaned)
    except Exception:
        return None
    if not isinstance(pkg, dict):
        return None
    deps = pkg.get("dependencies")
    dev_deps = pkg.get("devDependencies")
    if isinstance(deps, dict) and module_name in deps:
        return None
    if isinstance(dev_deps, dict) and module_name in dev_deps:
        return None
    if isinstance(deps, dict):
        deps[module_name] = "^16.4.5"
    elif isinstance(dev_deps, dict):
        dev_deps[module_name] = "^16.4.5"
    else:
        pkg["dependencies"] = {module_name: "^16.4.5"}
    return json.dumps(pkg, indent=2, ensure_ascii=False) + "\n"

def _remove_dotenv_from_config(text: str) -> Optional[str]:
    lines = (text or "").splitlines()
    if not lines:
        return None
    out: List[str] = []
    changed = False
    for line in lines:
        if _DOTENV_IMPORT_LINE_RE.match(line):
            changed = True
            continue
        if _DOTENV_CONFIG_RE.search(line):
            changed = True
            continue
        if _DOTENV_REQUIRE_RE.search(line):
            changed = True
            continue
        out.append(line)
    if not changed:
        return None
    return "\n".join(out).rstrip() + "\n"

def _replace_uuid_with_crypto(text: str) -> Optional[str]:
    content = text or ""
    if "uuid" not in content:
        return None
    lines = content.splitlines()
    changed = False
    out: List[str] = []
    inserted_crypto_import = False
    for line in lines:
        if _UUID_IMPORT_RE.search(line):
            out.append("import { randomUUID } from 'crypto';")
            changed = True
            inserted_crypto_import = True
            continue
        if _UUID_REQUIRE_RE.search(line):
            out.append("const { randomUUID } = require('crypto');")
            changed = True
            inserted_crypto_import = True
            continue
        out.append(line)
    updated = "\n".join(out)
    if "uuidv4(" in updated:
        updated = updated.replace("uuidv4(", "randomUUID(")
        changed = True
    if changed:
        return updated.rstrip() + "\n"
    if inserted_crypto_import:
        return updated.rstrip() + "\n"
    return None

def _fix_api_client_helpers(text: str) -> Optional[str]:
    lines = (text or "").splitlines()
    if not lines:
        return None
    changed = False
    out: List[str] = []
    has_await = "await " in text
    for line in lines:
        if _SAFE_LOG_FN_RE.match(line) and has_await and "async function" not in line:
            out.append(line.replace("export function", "export async function"))
            changed = True
            continue
        if "console.log(`Headers:" in line and not line.rstrip().endswith("`);"):
            stripped = line.rstrip()
            if stripped.endswith(");"):
                stripped = stripped[:-2]
            out.append(stripped + "`);")
            changed = True
            continue
        out.append(line)
    if not changed:
        return None
    return "\n".join(out).rstrip() + "\n"

def _fix_data_generators(text: str) -> Optional[str]:
    content = text or ""
    if "export interface TestShipment" not in content and "generateShipment" not in content:
        return None
    updated = content
    changed = False
    if "export interface TestShipment" in updated:
        replacement = (
            "export interface TestShipment {\n"
            "  order_id: string;\n"
            "  carrier: 'ups' | 'fedex' | 'dhl';\n"
            "  service_level: string;\n"
            "  package_details?: {\n"
            "    weight_kg: number;\n"
            "    dimensions_cm?: {\n"
            "      length: number;\n"
            "      width: number;\n"
            "      height: number;\n"
            "    };\n"
            "  };\n"
            "}\n"
        )
        updated, count = _TEST_SHIPMENT_BLOCK_RE.subn(replacement, updated, count=1)
        if count:
            changed = True
    if "generateShipment" in updated:
        replacement = (
            "  static generateShipment(orderId: string, overrides: Partial<TestShipment> = {}): TestShipment {\n"
            "    return {\n"
            "      order_id: orderId,\n"
            "      carrier: 'ups',\n"
            "      service_level: 'ground',\n"
            "      package_details: {\n"
            "        weight_kg: 2.5,\n"
            "        dimensions_cm: { length: 30, width: 20, height: 10 },\n"
            "      },\n"
            "      ...overrides\n"
            "    };\n"
            "  }\n"
        )
        updated, count = _GENERATE_SHIPMENT_RE.subn(replacement, updated, count=1)
        if count:
            changed = True
    if not changed:
        return None
    return updated.rstrip() + "\n"

def _call_fix_model(
    error_file: str,
    error_line: Optional[int],
    error_col: Optional[int],
    log_tail: str,
    file_content: str,
) -> str:
    import asyncio
    messages = build_playwright_fix_prompt(error_file, error_line, error_col, log_tail, file_content)
    return asyncio.run(
        novita_chat(messages, model=settings.builder_model, max_tokens=4096, temperature=0.0)
    )

def _attempt_auto_fix(
    project_dir: Path,
    job_dir: Path,
    error_file: Optional[str],
    error_line: Optional[int],
    error_col: Optional[int],
    log_tail: str,
) -> Dict[str, Any]:
    result: Dict[str, Any] = {"attempted": False, "applied": False, "file": None, "fix_file": None}
    target_path = _pick_fix_target(project_dir, error_file, log_tail)
    if not target_path:
        return result
    try:
        original = target_path.read_text(encoding="utf-8", errors="ignore")
    except Exception:
        return result

    result["attempted"] = True
    cleaned: str = ""
    missing_module = _MISSING_MODULE_RE.search(log_tail or "")
    if missing_module and missing_module.group(1) == "dotenv" and target_path.suffix in {".ts", ".js"}:
        cleaned = _remove_dotenv_from_config(original) or ""
        if cleaned:
            result["strategy"] = "remove_dotenv"
    if not cleaned and missing_module and missing_module.group(1) == "uuid" and target_path.suffix in {".ts", ".js"}:
        cleaned = _replace_uuid_with_crypto(original) or ""
        if cleaned:
            result["strategy"] = "replace_uuid"
    if not cleaned and target_path.name == "api-client.ts":
        cleaned = _fix_api_client_helpers(original) or ""
        if cleaned:
            result["strategy"] = "fix_api_client"
    if not cleaned and target_path.name == "data-generators.ts":
        cleaned = _fix_data_generators(original) or ""
        if cleaned:
            result["strategy"] = "fix_data_generators"
    if not cleaned and missing_module and target_path.name == "package.json":
        cleaned = _apply_missing_module_fix(original, missing_module.group(1)) or ""
        if cleaned:
            result["strategy"] = "missing_module"
    if not cleaned:
        try:
            model_output = _call_fix_model(str(target_path), error_line, error_col, log_tail, original)
        except Exception as exc:
            result["error"] = f"model_call_failed: {exc}"
            model_output = ""
        cleaned = _strip_model_wrappers(model_output)
    if cleaned and cleaned != original:
        target_path.write_text(cleaned, encoding="utf-8")
        result["applied"] = True
    result["file"] = str(target_path)

    fix_payload = {
        "error_file": str(target_path),
        "error_line": error_line,
        "error_col": error_col,
        "log_tail": log_tail,
        "original": original[:20000],
        "fixed": cleaned[:20000],
    }
    fix_path = job_dir / "playwright_fix.json"
    fix_path.write_text(json.dumps(fix_payload, ensure_ascii=False, indent=2), encoding="utf-8")
    result["fix_file"] = str(fix_path.name)
    return result

def _write_error_context(
    project_dir: Path,
    job_dir: Path,
    log_tail: str,
    error_file: Optional[str],
    error_line: Optional[int],
    error_col: Optional[int],
    error_snippet: Optional[str],
) -> Optional[str]:
    if not log_tail and not error_file:
        return None
    error_file_content = ""
    resolved = _resolve_project_path(project_dir, error_file)
    if resolved:
        try:
            data = resolved.read_text(encoding="utf-8", errors="ignore")
            # cap to avoid huge payloads
            if len(data) > 20000:
                data = data[:20000] + "\n\n[TRUNCATED]\n"
            error_file_content = data
        except Exception:
            error_file_content = ""
    payload = {
        "log_tail": log_tail,
        "error_file": str(resolved) if resolved else error_file,
        "error_line": error_line,
        "error_col": error_col,
        "error_snippet": error_snippet,
        "error_file_content": error_file_content,
    }
    out_path = job_dir / "playwright_error_context.json"
    out_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return str(out_path.name)

def _run_cmd(
    cmd: List[str],
    cwd: Path,
    env: Dict[str, str],
    timeout_s: float,
    log_path: Path,
    append: bool = False,
) -> int:
    log_path.parent.mkdir(parents=True, exist_ok=True)
    mode = "a" if append else "w"
    with log_path.open(mode, encoding="utf-8") as log:
        log.write(f"$ {' '.join(cmd)}\n")
        log.flush()
        result = subprocess.run(
            cmd,
            cwd=str(cwd),
            env=env,
            stdout=log,
            stderr=subprocess.STDOUT,
            text=True,
            timeout=timeout_s,
            check=False,
        )
    return result.returncode


def _populate_failure_context(project_dir: Path, job_dir: Path, result: Dict[str, Any]) -> None:
    log_tail = _read_log_tail(job_dir / "playwright_run.log")
    loc = _extract_error_location(log_tail)
    result["log_tail"] = log_tail
    result.update(loc)
    error_path = _resolve_project_path(project_dir, loc.get("error_file"))
    if error_path:
        result["error_snippet"] = _read_error_snippet(error_path, loc.get("error_line"))
    else:
        result["error_snippet"] = None
    result["error_context_file"] = _write_error_context(
        project_dir,
        job_dir,
        log_tail=log_tail,
        error_file=loc.get("error_file"),
        error_line=loc.get("error_line"),
        error_col=loc.get("error_col"),
        error_snippet=result.get("error_snippet"),
    )

def _missing_module_name(log_text: str) -> Optional[str]:
    match = _MISSING_MODULE_RE.search(log_text or "")
    if not match:
        return None
    return match.group(1)

def _should_attempt_autofix(log_text: str) -> bool:
    if not log_text:
        return False
    if "Cannot find module" in log_text:
        return True
    if "SyntaxError" in log_text:
        return True
    if "Unexpected token" in log_text:
        return True
    return False

def run_playwright_project(
    project_dir: Path,
    job_dir: Path,
    extra_env: Optional[Dict[str, str]] = None,
    auto_fix: bool = False,
    rerun_after_fix: bool = False,
) -> Dict[str, Any]:
    started_at = time.time()
    env = os.environ.copy()
    env.update(_load_dotenv(project_dir / ".env"))
    # Use .env.example as fallback defaults to avoid hard failures on missing vars
    example_env = _load_dotenv(project_dir / ".env.example")
    for key, value in example_env.items():
        env.setdefault(key, value)
    if extra_env:
        env.update({k: str(v) for k, v in extra_env.items()})

    result: Dict[str, Any] = {
        "state": "running",
        "started_at_unix": started_at,
        "ended_at_unix": None,
        "exit_code": None,
        "install_exit_code": None,
        "log_file": str((job_dir / "playwright_run.log").name),
        "install_log_file": str((job_dir / "playwright_install.log").name),
        "error": None,
        "error_file": None,
        "error_line": None,
        "error_col": None,
        "error_snippet": None,
        "log_tail": None,
        "error_context_file": None,
        "auto_fix": None,
        "auto_fix_history": [],
        "rerun_exit_code": None,
    }

    try:
        if not (project_dir / "node_modules").exists():
            install_code = _run_cmd(
                ["npm", "install"],
                cwd=project_dir,
                env=env,
                timeout_s=settings.playwright_install_timeout_s,
                log_path=job_dir / "playwright_install.log",
                append=False,
            )
            result["install_exit_code"] = install_code
            if install_code != 0:
                result["state"] = "failed"
                result["ended_at_unix"] = time.time()
                return result

        run_code = _run_cmd(
            ["npx", "playwright", "test"],
            cwd=project_dir,
            env=env,
            timeout_s=settings.playwright_timeout_s,
            log_path=job_dir / "playwright_run.log",
            append=False,
        )
        result["exit_code"] = run_code
        result["state"] = "done" if run_code == 0 else "failed"
        if run_code != 0:
            _populate_failure_context(project_dir, job_dir, result)
            missing_module = _missing_module_name(result.get("log_tail") or "")
            if missing_module and (auto_fix or rerun_after_fix) and missing_module != "dotenv":
                install_code = _run_cmd(
                    ["npm", "install"],
                    cwd=project_dir,
                    env=env,
                    timeout_s=settings.playwright_install_timeout_s,
                    log_path=job_dir / "playwright_install.log",
                    append=False,
                )
                result["install_exit_code"] = install_code
                if install_code == 0:
                    rerun_code = _run_cmd(
                        ["npx", "playwright", "test"],
                        cwd=project_dir,
                        env=env,
                        timeout_s=settings.playwright_timeout_s,
                        log_path=job_dir / "playwright_run.log",
                        append=False,
                    )
                    result["rerun_exit_code"] = rerun_code
                    result["state"] = "done" if rerun_code == 0 else "failed"
                    if rerun_code != 0:
                        _populate_failure_context(project_dir, job_dir, result)

            fix_attempts = 0
            max_fix_attempts = 2
            should_fix = _should_attempt_autofix(result.get("log_tail") or "")
            while auto_fix and should_fix and fix_attempts < max_fix_attempts and result["state"] == "failed":
                fix_result = _attempt_auto_fix(
                    project_dir=project_dir,
                    job_dir=job_dir,
                    error_file=result.get("error_file"),
                    error_line=result.get("error_line"),
                    error_col=result.get("error_col"),
                    log_tail=result.get("log_tail") or "",
                )
                result["auto_fix"] = fix_result
                result["auto_fix_history"].append(fix_result)
                fix_attempts += 1
                if not (rerun_after_fix and fix_result.get("applied")):
                    break
                rerun_code = _run_cmd(
                    ["npx", "playwright", "test"],
                    cwd=project_dir,
                    env=env,
                    timeout_s=settings.playwright_timeout_s,
                    log_path=job_dir / "playwright_run.log",
                    append=False,
                )
                result["rerun_exit_code"] = rerun_code
                result["state"] = "done" if rerun_code == 0 else "failed"
                if rerun_code != 0:
                    _populate_failure_context(project_dir, job_dir, result)
        result["ended_at_unix"] = time.time()
        return result
    except subprocess.TimeoutExpired:
        result["state"] = "timeout"
        result["log_tail"] = _read_log_tail(job_dir / "playwright_run.log")
        result["error_context_file"] = _write_error_context(
            project_dir,
            job_dir,
            log_tail=result["log_tail"] or "",
            error_file=None,
            error_line=None,
            error_col=None,
            error_snippet=None,
        )
        result["ended_at_unix"] = time.time()
        return result
    except FileNotFoundError as e:
        result["state"] = "failed"
        result["error"] = str(e)
        result["log_tail"] = _read_log_tail(job_dir / "playwright_run.log")
        result["error_context_file"] = _write_error_context(
            project_dir,
            job_dir,
            log_tail=result["log_tail"] or "",
            error_file=None,
            error_line=None,
            error_col=None,
            error_snippet=None,
        )
        result["ended_at_unix"] = time.time()
        return result
