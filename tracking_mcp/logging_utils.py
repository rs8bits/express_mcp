from __future__ import annotations

import logging
import sys
from pathlib import Path

from tracking_mcp.config import Settings


def configure_logging(settings: Settings) -> logging.Logger:
    """初始化日志，避免把日志写到标准输出。"""

    settings.log_dir.mkdir(parents=True, exist_ok=True)
    log_file = Path(settings.log_dir) / "tracking_mcp.log"
    logger = logging.getLogger("tracking_mcp")
    logger.setLevel(getattr(logging, settings.log_level, logging.INFO))
    logger.propagate = False

    if logger.handlers:
        for handler in list(logger.handlers):
            logger.removeHandler(handler)
            try:
                handler.close()
            except Exception:
                pass

    formatter = logging.Formatter(
        fmt="%(asctime)s [%(levelname)s] %(name)s - %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    file_handler = logging.FileHandler(log_file, encoding="utf-8")
    file_handler.setFormatter(formatter)

    logger.addHandler(file_handler)

    if settings.stderr_log_enabled:
        stderr_handler = logging.StreamHandler(sys.stderr)
        stderr_handler.setFormatter(formatter)
        logger.addHandler(stderr_handler)

    logger.info("日志已初始化，log_file=%s", log_file)
    return logger
