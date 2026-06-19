import os
from dataclasses import dataclass
from pathlib import Path
from typing import List, Optional

from dotenv import load_dotenv


def _env(name: str, default: Optional[str] = None) -> Optional[str]:
    value = os.getenv(name)
    if value is None or value == "":
        return default
    return value


def _env_int(name: str, default: int) -> int:
    raw = _env(name)
    if raw is None:
        return default
    try:
        return int(raw)
    except ValueError:
        return default


def _env_float(name: str, default: float) -> float:
    raw = _env(name)
    if raw is None:
        return default
    try:
        return float(raw)
    except ValueError:
        return default


def _env_bool(name: str, default: bool = False) -> bool:
    raw = _env(name)
    if raw is None:
        return default
    return raw.lower() in {"1", "true", "yes", "on"}


def _env_csv(name: str, default: str) -> List[str]:
    raw = _env(name, default) or default
    return [item.strip() for item in raw.split(",") if item.strip()]


@dataclass(frozen=True)
class Settings:
    app_name: str
    app_version: str
    environment: str
    api_prefix: str
    data_dir: Path
    logs_dir: Path
    request_log_file: Path
    app_log_file: Path
    mailbox_dir: Path
    cors_origins: List[str]
    trust_proxy_headers: bool
    app_secret: str

    rate_limit_requests: int
    rate_limit_window_seconds: int

    ai_provider: str
    ai_timeout_seconds: float
    ai_max_output_tokens: int
    openai_api_key: Optional[str]
    openai_base_url: str
    openai_model: str

    mail_transport: str
    owner_email: str
    mail_from: str
    smtp_host: Optional[str]
    smtp_port: int
    smtp_username: Optional[str]
    smtp_password: Optional[str]
    smtp_use_tls: bool
    outbox_max_attempts: int
    outbox_retry_seconds: int

    admin_token: Optional[str]

    @classmethod
    def from_env(cls) -> "Settings":
        load_dotenv()
        data_dir = Path(_env("DATA_DIR", "data") or "data").resolve()
        logs_dir = data_dir / "logs"
        mailbox_dir = data_dir / "mailbox"
        return cls(
            app_name=_env("APP_NAME", "InternetLab Developer Landing API") or "InternetLab Developer Landing API",
            app_version=_env("APP_VERSION", "1.0.0") or "1.0.0",
            environment=_env("APP_ENV", "local") or "local",
            api_prefix=_env("API_PREFIX", "/api") or "/api",
            data_dir=data_dir,
            logs_dir=logs_dir,
            request_log_file=logs_dir / "requests.log",
            app_log_file=logs_dir / "app.log",
            mailbox_dir=mailbox_dir,
            cors_origins=_env_csv("CORS_ORIGINS", "http://localhost:3000,http://127.0.0.1:3000"),
            trust_proxy_headers=_env_bool("TRUST_PROXY_HEADERS", False),
            app_secret=_env("APP_SECRET", "dev-secret-change-me") or "dev-secret-change-me",
            rate_limit_requests=_env_int("RATE_LIMIT_REQUESTS", 5),
            rate_limit_window_seconds=_env_int("RATE_LIMIT_WINDOW_SECONDS", 300),
            ai_provider=(_env("AI_PROVIDER", "openai") or "openai").lower(),
            ai_timeout_seconds=_env_float("AI_TIMEOUT_SECONDS", 6.0),
            ai_max_output_tokens=_env_int("AI_MAX_OUTPUT_TOKENS", 700),
            openai_api_key=_env("OPENAI_API_KEY"),
            openai_base_url=_env("OPENAI_BASE_URL", "https://api.openai.com/v1") or "https://api.openai.com/v1",
            openai_model=_env("OPENAI_MODEL", "gpt-4o-mini") or "gpt-4o-mini",
            mail_transport=(_env("MAIL_TRANSPORT", "file") or "file").lower(),
            owner_email=_env("OWNER_EMAIL", "owner@example.com") or "owner@example.com",
            mail_from=_env("MAIL_FROM", "noreply@example.com") or "noreply@example.com",
            smtp_host=_env("SMTP_HOST"),
            smtp_port=_env_int("SMTP_PORT", 587),
            smtp_username=_env("SMTP_USERNAME"),
            smtp_password=_env("SMTP_PASSWORD"),
            smtp_use_tls=_env_bool("SMTP_USE_TLS", True),
            outbox_max_attempts=_env_int("OUTBOX_MAX_ATTEMPTS", 5),
            outbox_retry_seconds=_env_int("OUTBOX_RETRY_SECONDS", 60),
            admin_token=_env("ADMIN_TOKEN"),
        )

    def ensure_directories(self) -> None:
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.logs_dir.mkdir(parents=True, exist_ok=True)
        self.mailbox_dir.mkdir(parents=True, exist_ok=True)

