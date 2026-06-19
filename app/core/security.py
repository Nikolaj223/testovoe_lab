import hashlib
import hmac
import re
from html import escape
from typing import Optional


def stable_hash(value: Optional[str], secret: str, length: int = 16) -> str:
    if not value:
        return "unknown"
    digest = hmac.new(secret.encode("utf-8"), value.encode("utf-8"), hashlib.sha256).hexdigest()
    return digest[:length]


def normalize_spaces(value: str) -> str:
    return re.sub(r"\s+", " ", value).strip()


def sanitize_for_email(value: str) -> str:
    return escape(normalize_spaces(value), quote=False)


def mask_email(email: str) -> str:
    local, _, domain = email.partition("@")
    if len(local) <= 2:
        masked_local = local[:1] + "*"
    else:
        masked_local = local[:2] + "*" * min(5, max(1, len(local) - 2))
    return f"{masked_local}@{domain}"


def mask_phone(phone: str) -> str:
    digits = re.sub(r"\D", "", phone)
    if len(digits) <= 4:
        return "****"
    return f"+{'*' * max(3, len(digits) - 4)}{digits[-4:]}"

