import logging

from app.core.config import settings
from app.core.logging import configure_logging
from app.services.dspy_config import configure_dspy_with_novita

def on_startup() -> None:
    configure_logging()
    logger = logging.getLogger(__name__)

    if not settings.novita_api_key:
        msg = "NOVITA_API_KEY is not set. Jobs will fail until it is set."
        if settings.app_env == "production":
            raise RuntimeError(msg)
        logger.warning(msg)
        return
    try:
        configure_dspy_with_novita()
        logger.info("DSPy configured with Novita.")
    except Exception as e:
        if settings.app_env == "production":
            raise
        logger.warning("Failed to configure DSPy with Novita: %s", e)
