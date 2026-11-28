"""Logging that never records secrets.

Tokens and API keys must never reach qassimz-fonts.log; this filter scrubs
anything that looks like a session token or a provider key before it is written.
"""
from __future__ import annotations

import logging
import re
from logging.handlers import RotatingFileHandler
from pathlib import Path

_SECRET_PATTERNS = [
    re.compile(r"(?i)(x-qz-token\s*[:=]\s*)[^\s\"']+"),
    re.compile(r"([?&]t=)[A-Za-z0-9_\-]{8,}"),
    re.compile(r"(?i)(authorization\s*[:=]\s*bearer\s+)[^\s\"']+"),
    re.compile(r"(AIza[0-9A-Za-z_\-]{20,})"),
    re.compile(r"(sk-[A-Za-z0-9_\-]{16,})"),
    re.compile(r"(?i)(\"?(?:api_key|apikey|access_token|refresh_token)\"?\s*[:=]\s*\"?)[^\s\",}]+"),
]


class RedactFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        try:
            message = record.getMessage()
        except Exception:
            return True
        for pattern in _SECRET_PATTERNS:
            message = pattern.sub(lambda m: (m.group(1) if m.groups() else "") + "***", message)
        record.msg = message
        record.args = ()
        return True


def configure_logging(path: Path, level: int = logging.INFO) -> logging.Logger:
    logger = logging.getLogger("qassimz.fonts")
    logger.setLevel(level)
    logger.propagate = False
    if not any(isinstance(h, RotatingFileHandler) for h in logger.handlers):
        path.parent.mkdir(parents=True, exist_ok=True)
        handler = RotatingFileHandler(path, maxBytes=1_000_000, backupCount=3, encoding="utf-8")
        handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s"))
        handler.addFilter(RedactFilter())
        logger.addHandler(handler)
    return logger
