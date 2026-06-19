from typing import Optional

from fastapi import Header, Request

from app.core.errors import UnauthorizedError


def require_admin_token(request: Request, x_admin_token: Optional[str] = Header(default=None)) -> None:
    settings = request.app.state.settings
    if not settings.admin_token:
        return
    if x_admin_token != settings.admin_token:
        raise UnauthorizedError()

