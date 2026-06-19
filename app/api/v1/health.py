from pathlib import Path

from fastapi import APIRouter, Request

from app.schemas.contact import HealthResponse


router = APIRouter(tags=["health"])


@router.get("/health", response_model=HealthResponse, summary="Service health")
async def health(request: Request) -> HealthResponse:
    settings = request.app.state.settings
    storage_path = Path(settings.data_dir)
    writable = False
    try:
        storage_path.mkdir(parents=True, exist_ok=True)
        probe = storage_path / ".healthcheck"
        probe.write_text("ok", encoding="utf-8")
        probe.unlink(missing_ok=True)
        writable = True
    except OSError:
        writable = False
    return HealthResponse(
        status="ok" if writable else "degraded",
        app=settings.app_name,
        version=settings.app_version,
        environment=settings.environment,
        ai_provider=settings.ai_provider if settings.openai_api_key else "heuristic_fallback",
        mail_transport=settings.mail_transport,
        storage={
            "driver": "json_files",
            "path": str(storage_path),
            "writable": writable,
        },
    )
