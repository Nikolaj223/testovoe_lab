from typing import Optional

from fastapi import APIRouter, Header, Request, Response, status

from app.schemas.contact import ContactCreate, ContactResponse
from app.utils.request import get_client_ip


router = APIRouter(tags=["contact"])


@router.post(
    "/contact",
    response_model=ContactResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Submit contact form",
    description="Validates contact data, applies rate limiting, runs AI analysis, queues email notifications.",
)
async def submit_contact(
    payload: ContactCreate,
    request: Request,
    response: Response,
    idempotency_key: Optional[str] = Header(default=None, alias="Idempotency-Key"),
) -> ContactResponse:
    metadata = {
        "client_ip": get_client_ip(request, request.app.state.settings.trust_proxy_headers),
        "user_agent": request.headers.get("user-agent", ""),
        "origin": request.headers.get("origin", ""),
    }
    result = await request.app.state.contact_service.submit(
        payload=payload,
        metadata=metadata,
        idempotency_key=idempotency_key,
        request_id=request.state.request_id,
    )
    if result.deduplicated:
        response.status_code = status.HTTP_200_OK
    return result

