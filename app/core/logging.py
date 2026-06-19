import json
import logging
from logging.handlers import RotatingFileHandler
from typing import Any, Dict

from app.core.config import Settings
from app.utils.time import utc_now_iso


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        payload: Dict[str, Any] = {
            "at": utc_now_iso(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }
        if record.exc_info:
            payload["exception"] = self.formatException(record.exc_info)
        return json.dumps(payload, ensure_ascii=False)


def configure_logging(settings: Settings) -> None:
    settings.ensure_directories()
    formatter = JsonFormatter()
    root_logger = logging.getLogger("app")
    root_logger.setLevel(logging.INFO)
    root_logger.handlers.clear()

    file_handler = RotatingFileHandler(
        settings.app_log_file,
        maxBytes=2_000_000,
        backupCount=3,
        encoding="utf-8",
    )
    file_handler.setFormatter(formatter)
    root_logger.addHandler(file_handler)

    console_handler = logging.StreamHandler()
    console_handler.setFormatter(formatter)
    root_logger.addHandler(console_handler)

    request_logger = logging.getLogger("request")
    request_logger.setLevel(logging.INFO)
    request_logger.handlers.clear()
    request_handler = RotatingFileHandler(
        settings.request_log_file,
        maxBytes=2_000_000,
        backupCount=5,
        encoding="utf-8",
    )
    request_handler.setFormatter(logging.Formatter("%(message)s"))
    request_logger.addHandler(request_handler)


def log_request(payload: Dict[str, Any]) -> None:
    logging.getLogger("request").info(json.dumps(payload, ensure_ascii=False, sort_keys=True))

