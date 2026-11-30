"""Logging of the desktop application to a file (start, loaded files, operations, errors)."""

import logging
from pathlib import Path

LOGGER_NAME = "datastudio"


def setup_logging(path: Path) -> logging.Logger:
    """Log to `path`; when the file cannot be created the application still runs without it."""
    logger = logging.getLogger(LOGGER_NAME)
    logger.setLevel(logging.INFO)
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        handler = logging.FileHandler(path, encoding="utf-8")
    except OSError:
        return logger
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
    logger.addHandler(handler)
    return logger
