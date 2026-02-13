from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Dict, List, Tuple

_FILE_HEADER_RE = re.compile(r"^###\s*FILE:\s*(.+?)\s*$", re.IGNORECASE)
_FENCE_RE = re.compile(r"^\s*(```|''')\s*([A-Za-z0-9_-]+)?\s*$")
_JSON_FENCE_RE = re.compile(r"```(?:json)?\s*(\{[\s\S]*\})\s*```", re.DOTALL)
_REPORTER_FIX_RE = re.compile(r"\]\]\s*,\s*(\['list'\])")

def _clean_json_text(text: str) -> str:
    cleaned = (text or "").strip()
    if cleaned.startswith("\ufeff"):
        cleaned = cleaned.lstrip("\ufeff")
    cleaned = re.sub(r"^\s*//.*$", "", cleaned, flags=re.MULTILINE)
    cleaned = re.sub(r"/\*.*?\*/", "", cleaned, flags=re.DOTALL)
    cleaned = re.sub(r",\s*([}\]])", r"\1", cleaned)
    return cleaned.strip()

def _extract_json_object(text: str) -> str:
    content = text or ""
    fence_match = _JSON_FENCE_RE.search(content)
    if fence_match:
        content = fence_match.group(1)
    else:
        start = content.find("{")
        end = content.rfind("}")
        if start != -1 and end != -1 and end > start:
            content = content[start : end + 1]
    return _clean_json_text(content)

def _fix_playwright_config(text: str) -> str:
    if not text:
        return text
    # Fix common malformed reporter array: extra closing bracket before ['list']
    fixed = _REPORTER_FIX_RE.sub(r"],\n    \1", text)
    return fixed

def _strip_code_fences(text: str) -> str:
    lines = (text or "").splitlines()
    # trim leading/trailing empty lines
    while lines and not lines[0].strip():
        lines.pop(0)
    while lines and not lines[-1].strip():
        lines.pop()
    if not lines:
        return ""

    m = _FENCE_RE.match(lines[0])
    if not m:
        return "\n".join(lines)

    fence = m.group(1)
    # remove opening fence line
    lines = lines[1:]
    # trim again
    while lines and not lines[0].strip():
        lines.pop(0)
    while lines and not lines[-1].strip():
        lines.pop()
    if not lines:
        return ""

    # remove closing fence if present
    if _FENCE_RE.match(lines[-1]) and lines[-1].strip().startswith(fence):
        lines = lines[:-1]
        while lines and not lines[-1].strip():
            lines.pop()
    return "\n".join(lines)

def parse_file_bundle(bundle_text: str) -> List[Tuple[str, str]]:
    """Parse a multi-file bundle using '### FILE: path' delimiters.

    Returns list of (relative_path, content) in order.
    """
    lines = (bundle_text or "").splitlines()
    current_path: str | None = None
    buf: List[str] = []
    out: List[Tuple[str, str]] = []

    def flush():
        nonlocal current_path, buf, out
        if current_path is not None:
            raw = "\n".join(buf)
            cleaned = _strip_code_fences(raw)
            if current_path.strip().lower() == "package.json":
                candidate = _extract_json_object(cleaned)
                try:
                    parsed = json.loads(candidate)
                    cleaned = json.dumps(parsed, indent=2, ensure_ascii=False) + "\n"
                except Exception:
                    cleaned = candidate
            if current_path.strip().lower() == "playwright.config.ts":
                cleaned = _fix_playwright_config(cleaned)
            out.append((current_path, cleaned.rstrip() + "\n"))
        current_path = None
        buf = []

    for line in lines:
        m = _FILE_HEADER_RE.match(line.strip())
        if m:
            flush()
            current_path = m.group(1).strip()
            continue
        buf.append(line)

    flush()
    # drop any leading garbage without a file header
    out = [(p, c) for (p, c) in out if p]
    return out

def _is_safe_relpath(rel: str) -> bool:
    if not rel or rel.strip() == "":
        return False
    rel = rel.replace("\\", "/").strip()
    if rel.startswith("/") or rel.startswith("~"):
        return False
    # prevent traversal
    if ".." in Path(rel).parts:
        return False
    return True

def write_file_bundle(bundle_text: str, out_dir: Path) -> Dict[str, List[str]]:
    """Write parsed bundle files under out_dir safely."""
    out_dir.mkdir(parents=True, exist_ok=True)

    parsed = parse_file_bundle(bundle_text)
    written: List[str] = []
    skipped: List[str] = []

    for rel, content in parsed:
        rel_norm = rel.replace("\\", "/").strip()
        if not _is_safe_relpath(rel_norm):
            skipped.append(rel)
            continue
        target = (out_dir / rel_norm).resolve()
        if not str(target).startswith(str(out_dir.resolve())):
            skipped.append(rel)
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")
        written.append(rel_norm)

    return {"written": written, "skipped": skipped}

def list_playwright_files(project_dir: Path) -> List[str]:
    if not project_dir.exists():
        return []
    files = []
    for p in project_dir.rglob("*"):
        if p.is_file():
            files.append(str(p.relative_to(project_dir)).replace("\\", "/"))
    return sorted(files)
