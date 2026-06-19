import re
from typing import Any, Dict, Optional

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

from app.core.security import normalize_spaces
from app.domain.statuses import ContactCategory, DeliveryStatus, Priority, Sentiment


class ContactCreate(BaseModel):
    name: str = Field(..., min_length=2, max_length=80, examples=["Nikolay Ivanov"])
    phone: str = Field(..., min_length=7, max_length=32, examples=["+79991234567"])
    email: EmailStr = Field(..., examples=["nikolay@example.com"])
    comment: str = Field(..., min_length=10, max_length=2000, examples=["Хочу обсудить backend-интеграцию с AI."])
    source_page: Optional[str] = Field(None, max_length=200, examples=["/"])
    company_website: Optional[str] = Field(
        None,
        max_length=200,
        description="Optional honeypot field. Real users should leave it empty.",
    )

    @field_validator("name")
    @classmethod
    def validate_name(cls, value: str) -> str:
        value = normalize_spaces(value)
        if any(ch.isdigit() for ch in value):
            raise ValueError("name must not contain digits")
        if re.search(r"[\x00-\x1f<>/{}[\]$]", value):
            raise ValueError("name contains unsupported characters")
        return value

    @field_validator("phone")
    @classmethod
    def validate_phone(cls, value: str) -> str:
        value = normalize_spaces(value)
        if not re.fullmatch(r"[\d\s()+-]{7,32}", value):
            raise ValueError("phone must contain only digits, spaces, +, -, and parentheses")
        digits = re.sub(r"\D", "", value)
        if not 7 <= len(digits) <= 16:
            raise ValueError("phone must contain 7 to 16 digits")
        return value

    @field_validator("comment")
    @classmethod
    def validate_comment(cls, value: str) -> str:
        value = normalize_spaces(value)
        if re.search(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", value):
            raise ValueError("comment contains control characters")
        return value

    @field_validator("source_page")
    @classmethod
    def validate_source_page(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return value
        value = normalize_spaces(value)
        if not value.startswith("/"):
            raise ValueError("source_page must be a relative path")
        return value

    @field_validator("company_website")
    @classmethod
    def normalize_honeypot(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return None
        return normalize_spaces(value)


class AIInsight(BaseModel):
    sentiment: Sentiment
    category: ContactCategory
    priority: Priority
    confidence: float = Field(..., ge=0.0, le=1.0)
    summary: str
    suggested_reply: str
    provider: str
    fallback_used: bool
    error: Optional[str] = None


class DeliveryResult(BaseModel):
    status: DeliveryStatus
    queued_events: int
    sent_events: int
    failed_events: int


class ContactResponse(BaseModel):
    model_config = ConfigDict(use_enum_values=True)

    contact_id: str
    status: str
    deduplicated: bool
    ai: AIInsight
    delivery: DeliveryResult
    request_id: str
    created_at: str


class HealthResponse(BaseModel):
    status: str
    app: str
    version: str
    environment: str
    ai_provider: str
    mail_transport: str
    storage: Dict[str, Any]


class MetricsResponse(BaseModel):
    contacts_total: int
    contacts_completed: int
    rate_limited_total: int
    ai_fallback_total: int
    by_sentiment: Dict[str, int]
    by_category: Dict[str, int]
    delivery: Dict[str, int]
    updated_at: Optional[str]

