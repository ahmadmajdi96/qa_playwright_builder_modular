import os
from dataclasses import dataclass
from pathlib import Path

def _env(name: str, default: str) -> str:
    return os.getenv(name, default)

def _env_bool(name: str, default: bool) -> bool:
    raw = os.getenv(name)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "y", "on"}

@dataclass(frozen=True)
class Settings:
    app_env: str
    log_level: str
    jobs_dir: Path
    novita_base_url: str
    novita_api_key: str
    enhance_model: str
    builder_model: str
    max_repairs_enhance: int
    max_repairs_build: int
    http_timeout_s: float
    max_output_chars: int
    playwright_timeout_s: float
    playwright_install_timeout_s: float
    write_docx: bool

settings = Settings(
    app_env=_env("APP_ENV", "development").strip().lower(),
    log_level=_env("LOG_LEVEL", "INFO").strip().upper(),
    jobs_dir=Path(_env("JOBS_DIR", "./jobs")).resolve(),
    novita_base_url=_env("NOVITA_BASE_URL", "https://api.novita.ai/openai"),
    novita_api_key=_env("NOVITA_API_KEY", "").strip(),
    enhance_model=_env("NOVITA_ENHANCE_MODEL", "novita/deepseek/deepseek-v3.2-exp").strip(),
    builder_model=_env("NOVITA_BUILDER_MODEL", "novita/deepseek/deepseek-v3.2-exp").strip(),
    max_repairs_enhance=int(_env("MAX_REPAIRS_ENHANCE", "2")),
    max_repairs_build=int(_env("MAX_REPAIRS_BUILD", "2")),
    http_timeout_s=float(_env("HTTP_TIMEOUT_S", "180")),
    max_output_chars=int(_env("MAX_OUTPUT_CHARS", "2000000")),
    playwright_timeout_s=float(_env("PLAYWRIGHT_TIMEOUT_S", "900")),
    playwright_install_timeout_s=float(_env("PLAYWRIGHT_INSTALL_TIMEOUT_S", "600")),
    write_docx=_env_bool("WRITE_DOCX", True),
)
