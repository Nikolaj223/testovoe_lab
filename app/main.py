from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse

from app.api.v1.router import api_router
from app.core.config import Settings
from app.core.errors import register_exception_handlers
from app.core.logging import configure_logging
from app.core.middleware import RequestContextMiddleware, RequestLoggingMiddleware
from app.repositories.contact_repository import ContactRepository, _default_contacts
from app.repositories.json_store import JsonFileStore
from app.repositories.metrics_repository import MetricsRepository, _default_metrics
from app.repositories.outbox_repository import OutboxRepository, _default_outbox
from app.repositories.rate_limit_repository import RateLimitRepository, _default_rate_limits
from app.services.ai_service import AIService
from app.services.contact_service import ContactService
from app.services.email_service import EmailService
from app.services.metrics_service import MetricsService
from app.services.rate_limiter import RateLimiter


def create_app(settings: Settings = None) -> FastAPI:
    settings = settings or Settings.from_env()
    settings.ensure_directories()
    configure_logging(settings)

    app = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        description=(
            "Backend API for a developer landing page: contact form, validation, "
            "AI analysis, email notifications, rate limiting, metrics, and file-based storage."
        ),
        docs_url="/docs",
        redoc_url="/redoc",
        openapi_url="/openapi.json",
    )
    app.state.settings = settings

    contact_repository = ContactRepository(
        JsonFileStore(settings.data_dir / "contacts.json", _default_contacts)
    )
    metrics_repository = MetricsRepository(
        JsonFileStore(settings.data_dir / "metrics.json", _default_metrics)
    )
    rate_limit_repository = RateLimitRepository(
        JsonFileStore(settings.data_dir / "rate_limits.json", _default_rate_limits)
    )
    outbox_repository = OutboxRepository(
        JsonFileStore(settings.data_dir / "outbox.json", _default_outbox),
        max_attempts=settings.outbox_max_attempts,
        retry_seconds=settings.outbox_retry_seconds,
    )

    rate_limiter = RateLimiter(
        repository=rate_limit_repository,
        metrics_repository=metrics_repository,
        secret=settings.app_secret,
        limit=settings.rate_limit_requests,
        window_seconds=settings.rate_limit_window_seconds,
    )
    ai_service = AIService(settings)
    email_service = EmailService(settings, outbox_repository)
    app.state.contact_service = ContactService(
        contacts=contact_repository,
        rate_limiter=rate_limiter,
        ai_service=ai_service,
        email_service=email_service,
        metrics=metrics_repository,
        app_secret=settings.app_secret,
    )
    app.state.email_service = email_service
    app.state.metrics_service = MetricsService(metrics_repository)

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=False,
        allow_methods=["GET", "POST", "OPTIONS"],
        allow_headers=["Content-Type", "Idempotency-Key", "X-Request-ID", "X-Admin-Token"],
        expose_headers=["X-Request-ID", "Retry-After"],
    )
    app.add_middleware(RequestLoggingMiddleware, settings=settings)
    app.add_middleware(RequestContextMiddleware, settings=settings)

    @app.get("/", include_in_schema=False)
    async def frontend_index() -> FileResponse:
        return FileResponse(Path("frontend") / "index.html")

    @app.get("/api", tags=["health"], summary="API index")
    async def api_index() -> dict:
        return {
            "status": "ok",
            "app": settings.app_name,
            "version": settings.app_version,
            "health": f"{settings.api_prefix}/health",
            "contact": f"{settings.api_prefix}/contact",
            "docs": "/docs",
            "openapi": "/openapi.json",
        }

    register_exception_handlers(app)
    app.include_router(api_router, prefix=settings.api_prefix)
    return app


app = create_app()
