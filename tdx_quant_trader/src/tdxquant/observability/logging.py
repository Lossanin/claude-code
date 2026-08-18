"""Logging setup shared by the CLI and long-running paper/live trading loops.

Writes to both stderr and a rotating file under `config.settings.log_dir`,
so a paper/live trading run left going overnight has a durable trail.
"""
import logging
import logging.handlers
from pathlib import Path

from tdxquant import config

_CONFIGURED = False


def configure_logging(level=logging.INFO, log_file: str = "tdxquant.log"):
    global _CONFIGURED
    if _CONFIGURED:
        return
    config.settings.ensure_dirs()
    log_path = Path(config.settings.log_dir) / log_file

    root = logging.getLogger()
    root.setLevel(level)
    fmt = logging.Formatter("%(asctime)s %(levelname)-8s %(name)s: %(message)s")

    stream_handler = logging.StreamHandler()
    stream_handler.setFormatter(fmt)
    root.addHandler(stream_handler)

    file_handler = logging.handlers.RotatingFileHandler(
        log_path, maxBytes=5 * 1024 * 1024, backupCount=3, encoding="utf-8"
    )
    file_handler.setFormatter(fmt)
    root.addHandler(file_handler)

    _CONFIGURED = True
