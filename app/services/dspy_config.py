import dspy
from app.core.config import settings

def configure_dspy_with_novita() -> None:
    if not settings.novita_api_key:
        raise RuntimeError("NOVITA_API_KEY is not set")

    lm = dspy.LM(
        model=settings.enhance_model,
        api_key=settings.novita_api_key,
        api_base=settings.novita_base_url,
        model_type="chat",
        timeout=int(settings.http_timeout_s),
    )
    dspy.configure(lm=lm)
