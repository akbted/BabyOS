import logging
from logging.handlers import RotatingFileHandler

from babymonitor.settings import Settings


def configure_logging(settings: Settings) -> logging.Logger:
    logger = logging.getLogger("babyos")
    logger.setLevel(settings.log_level.upper())
    logger.handlers.clear()
    logger.propagate = False

    formatter = logging.Formatter("%(asctime)s %(levelname)s %(name)s %(message)s")

    console = logging.StreamHandler()
    console.setFormatter(formatter)
    logger.addHandler(console)

    settings.log_dir.mkdir(parents=True, exist_ok=True)
    file_handler = RotatingFileHandler(
        settings.log_dir / "babyos.log",
        maxBytes=5_000_000,
        backupCount=3,
    )
    file_handler.setFormatter(formatter)
    logger.addHandler(file_handler)

    return logger
