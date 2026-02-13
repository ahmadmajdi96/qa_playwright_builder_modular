from __future__ import annotations
import json
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List

from app.utils.playwright_files import parse_file_bundle
 
_REQUIRED_PATHS = [
    "package.json",
    "playwright.config.ts",
    "README.md",
    "global-setup.ts",
    ".env.example",
]

_TEST_PATH_RE = re.compile(r"^tests/.+\.spec\.ts$")
_DATA_GENERATOR_FILE_RE = re.compile(r"^helpers/.*data-generators?\.ts$")
_DISALLOWED_PATTERNS = [
    re.compile(r'from\s+"playwright"'),
    re.compile(r"chromium\.launch"),
    re.compile(r"page\.goto"),
]
_JSON_FENCE_RE = re.compile(r"```(?:json)?\s*(\{[\s\S]*\})\s*```", re.DOTALL)
_DOTENV_IMPORT_RE = re.compile(r"(from\s+['\"]dotenv['\"]|require\(['\"]dotenv['\"]\)|dotenv/config)")

def _clean_json_text(text: str) -> str:
    cleaned = (text or "").strip()
    # Remove leading BOM if present
    if cleaned.startswith("\ufeff"):
        cleaned = cleaned.lstrip("\ufeff")
    # Remove full-line comments and block comments
    cleaned = re.sub(r"^\s*//.*$", "", cleaned, flags=re.MULTILINE)
    cleaned = re.sub(r"/\*.*?\*/", "", cleaned, flags=re.DOTALL)
    # Remove trailing commas
    cleaned = re.sub(r",\s*([}\]])", r"\1", cleaned)
    return cleaned.strip()

@dataclass
class BundleValidationResult:
    ok: bool
    errors: List[str] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)
    files: List[str] = field(default_factory=list)

def _validate_playwright_files(file_map: Dict[str, str]) -> BundleValidationResult:
    files = sorted(file_map.keys())
    result = BundleValidationResult(ok=True, files=files)
    pkg_deps: Dict[str, str] = {}

    if not files:
        result.ok = False
        result.errors.append("no_files_parsed")
        return result

    missing = [p for p in _REQUIRED_PATHS if p not in files]
    if missing:
        result.ok = False
        result.errors.append(f"missing_required_files:{','.join(missing)}")

    test_files = [p for p in files if _TEST_PATH_RE.match(p)]
    if not test_files:
        result.ok = False
        result.errors.append("missing_tests")

    has_data_generator = any(_DATA_GENERATOR_FILE_RE.match(p) for p in files)
    if not has_data_generator:
        result.ok = False
        result.errors.append("missing_data_generators")

    if "package.json" in file_map:
        content_candidate = file_map.get("package.json") or ""
        fence_match = _JSON_FENCE_RE.search(content_candidate)
        if fence_match:
            content_candidate = fence_match.group(1)
        else:
            start = content_candidate.find("{")
            end = content_candidate.rfind("}")
            if start != -1 and end != -1 and end > start:
                content_candidate = content_candidate[start : end + 1]
        content_candidate = _clean_json_text(content_candidate)
        try:
            pkg = json.loads(content_candidate)
        except Exception:
            result.ok = False
            result.errors.append("package_json_invalid_json")
            pkg = None
        if not isinstance(pkg, dict):
            result.ok = False
            result.errors.append("package_json_invalid_or_missing_name")
        else:
            name_value = pkg.get("name")
            if not isinstance(name_value, str) or not name_value.strip():
                result.ok = False
                result.errors.append("package_json_invalid_or_missing_name")
            if "scripts" not in pkg:
                result.warnings.append("package_json_missing_scripts")
            if isinstance(pkg.get("dependencies"), dict):
                pkg_deps.update(pkg.get("dependencies"))
            if isinstance(pkg.get("devDependencies"), dict):
                pkg_deps.update(pkg.get("devDependencies"))
            if "@playwright/test" not in pkg_deps:
                result.ok = False
                result.errors.append("package_json_missing_playwright_dependency")

    uses_data_generator = False
    for path, content in file_map.items():
        lower = (content or "").lower()
        if path.startswith("tests/") and ("data-generators" in lower or "datagenerator" in lower):
            uses_data_generator = True
        if path.startswith("tests/") and "apirequestcontext" not in lower and "request.newcontext" not in lower:
            result.warnings.append(f"test_missing_api_request_context:{path}")
        if path.startswith("tests/") and "expect(" not in lower:
            result.ok = False
            result.errors.append(f"test_missing_expect:{path}")
        if path.startswith("tests/") or path.startswith("helpers/") or path == "global-setup.ts":
            for pat in _DISALLOWED_PATTERNS:
                if pat.search(content or ""):
                    result.ok = False
                    result.errors.append(f"disallowed_browser_usage:{path}")
        if path == "README.md" and not (content or "").strip():
            result.warnings.append("readme_empty")
        if path == "playwright.config.ts" and _DOTENV_IMPORT_RE.search(content or ""):
            if "dotenv" not in pkg_deps:
                result.warnings.append("package_json_missing_dependency:dotenv")

    if "playwright.config.ts" not in files:
        result.ok = False
        result.errors.append("missing_playwright_config")

    if test_files and not uses_data_generator:
        result.ok = False
        result.errors.append("tests_missing_data_generators")

    return result

def validate_playwright_bundle_text(bundle_text: str) -> BundleValidationResult:
    parsed = parse_file_bundle(bundle_text)
    file_map = {p.replace("\\", "/"): c for (p, c) in parsed}
    return _validate_playwright_files(file_map)

def validate_playwright_project_fs(project_dir: Path) -> BundleValidationResult:
    if not project_dir.exists():
        return BundleValidationResult(ok=False, errors=["project_dir_missing"])

    file_map: Dict[str, str] = {}
    skip_dirs = {"node_modules", "playwright-report", "test-results", ".git"}
    for path in project_dir.rglob("*"):
        if any(part in skip_dirs for part in path.parts):
            continue
        if path.is_file():
            rel = str(path.relative_to(project_dir)).replace("\\", "/")
            try:
                file_map[rel] = path.read_text(encoding="utf-8")
            except Exception:
                file_map[rel] = ""
    return _validate_playwright_files(file_map)
