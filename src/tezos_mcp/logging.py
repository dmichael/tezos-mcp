"""Structured logging configuration for tezos-mcp."""

import json
import logging
import sys
from datetime import datetime, timezone


class JsonFormatter(logging.Formatter):
    """JSON log formatter for structured logging."""

    def format(self, record: logging.LogRecord) -> str:
        log_data = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }
        if record.exc_info and record.exc_info[0]:
            log_data["exception"] = self.formatException(record.exc_info)
        return json.dumps(log_data)


def setup_logging(level: int = logging.INFO, json_format: bool = False) -> logging.Logger:
    """Configure structured logging to stderr."""
    root = logging.getLogger("tezos_mcp")
    root.setLevel(level)

    if not root.handlers:
        handler = logging.StreamHandler(sys.stderr)
        handler.setLevel(level)

        if json_format:
            handler.setFormatter(JsonFormatter())
        else:
            handler.setFormatter(
                logging.Formatter("%(asctime)s [%(levelname)s] %(name)s: %(message)s")
            )

        root.addHandler(handler)

    return root


def get_logger(name: str | None = None) -> logging.Logger:
    """Get a logger instance prefixed with 'tezos_mcp.'."""
    if name:
        return logging.getLogger(f"tezos_mcp.{name}")
    return logging.getLogger("tezos_mcp")
