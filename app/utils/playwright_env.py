from __future__ import annotations

import re
from pathlib import Path
from typing import List

_ENV_LINE_RE = re.compile(r"^\s*([A-Za-z_][A-Za-z0-9_]*)\s*=")
_ENV_REF_RE = re.compile(r"process\.env\.([A-Za-z_][A-Za-z0-9_]*)")


def _parse_env_keys(text: str) -> List[str]:
    keys: List[str] = []
    for raw in (text or "").splitlines():
        m = _ENV_LINE_RE.match(raw)
        if m:
            keys.append(m.group(1))
    return keys


def extract_env_keys(project_dir: Path) -> List[str]:
    keys: List[str] = []
    env_example = project_dir / ".env.example"
    if env_example.exists():
        keys.extend(_parse_env_keys(env_example.read_text(encoding="utf-8")))

    if not keys:
        for path in project_dir.rglob("*.ts"):
            try:
                content = path.read_text(encoding="utf-8")
            except Exception:
                continue
            keys.extend(_ENV_REF_RE.findall(content))

    # De-dupe and sort
    return sorted({k for k in keys if k})
