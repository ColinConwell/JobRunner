"""Structured logging utilities for JobRunner."""

from __future__ import annotations

import logging
import sys

from rich.console import Console
from rich.logging import RichHandler

console = Console(stderr=True)

_LOG_FORMAT = "%(message)s"


def setup_logging(verbosity: int = 0) -> logging.Logger:
    """Configure the root jobrunner logger with Rich output."""
    level = {0: logging.WARNING, 1: logging.INFO}.get(verbosity, logging.DEBUG)

    handler = RichHandler(
        console=console,
        show_time=True,
        show_path=False,
        markup=True,
    )
    handler.setFormatter(logging.Formatter(_LOG_FORMAT))

    logger = logging.getLogger("jobrunner")
    logger.handlers.clear()
    logger.addHandler(handler)
    logger.setLevel(level)
    return logger


def get_logger(name: str) -> logging.Logger:
    return logging.getLogger(f"jobrunner.{name}")
