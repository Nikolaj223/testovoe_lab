from fastapi import APIRouter, Depends, Request

from app.api.v1.dependencies import require_admin_token
from app.schemas.contact import MetricsResponse


router = APIRouter(tags=["metrics"])


@router.get(
    "/metrics",
    response_model=MetricsResponse,
    dependencies=[Depends(require_admin_token)],
    summary="Contact form metrics",
)
async def metrics(request: Request) -> MetricsResponse:
    return MetricsResponse(**request.app.state.metrics_service.snapshot())

