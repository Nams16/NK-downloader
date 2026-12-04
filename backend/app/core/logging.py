"""Logging configuration."""

from __future__ import annotations

import logging
import sys

LOG_FORMAT = "%(asctime)s %(levelname)-8s %(name)s: %(message)s"


def configure_logging(level: str = "INFO") -> None:
    """Configure root logging once with a consistent format."""
    root = logging.getLogger()
    if not any(getattr(h, "_nkd_handler", False) for h in root.handlers):
        handler = logging.StreamHandler(sys.stdout)
        handler.setFormatter(logging.Formatter(LOG_FORMAT))
        handler._nkd_handler = True  # type: ignore[attr-defined]
        root.addHandler(handler)
    root.setLevel(level)
    # yt-dlp is chatty; we log through our own wrapper instead.
    logging.getLogger("yt_dlp").setLevel(logging.WARNING)
