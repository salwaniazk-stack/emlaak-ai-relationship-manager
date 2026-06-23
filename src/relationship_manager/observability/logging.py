import sys

from loguru import logger

from relationship_manager.core.config import settings


def configure_logging() -> None:
    logger.remove()
    logger.add(sys.stderr, level=settings.log_level)
