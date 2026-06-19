from typing import Dict

from fastapi import APIRouter, Depends, Request

from app.api.v1.dependencies import require_admin_token


router = APIRouter(prefix="/admin", tags=["admin"], dependencies=[Depends(require_admin_token)])


@router.post("/outbox/dispatch", summary="Dispatch queued email outbox events")
async def dispatch_outbox(request: Request) -> Dict[str, int]:
    return request.app.state.email_service.dispatch_due(limit=50)

