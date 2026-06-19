from typing import Any, Dict, Optional

from app.core.security import stable_hash
from app.domain.statuses import ContactCategory, ContactStatus, DeliveryStatus, Priority, Sentiment
from app.repositories.contact_repository import ContactRepository
from app.repositories.metrics_repository import MetricsRepository
from app.schemas.contact import AIInsight, ContactCreate, ContactResponse, DeliveryResult
from app.services.ai_service import AIService
from app.services.email_service import EmailService
from app.services.rate_limiter import RateLimiter


class ContactService:
    def __init__(
        self,
        contacts: ContactRepository,
        rate_limiter: RateLimiter,
        ai_service: AIService,
        email_service: EmailService,
        metrics: MetricsRepository,
        app_secret: str,
    ):
        self.contacts = contacts
        self.rate_limiter = rate_limiter
        self.ai_service = ai_service
        self.email_service = email_service
        self.metrics = metrics
        self.app_secret = app_secret

    async def submit(
        self,
        payload: ContactCreate,
        metadata: Dict[str, Any],
        idempotency_key: Optional[str],
        request_id: str,
    ) -> ContactResponse:
        self.rate_limiter.check_ip(metadata.get("client_ip", "unknown"))
        self.rate_limiter.check_email(str(payload.email))

        idempotency_hash = stable_hash(idempotency_key, self.app_secret) if idempotency_key else None
        stored_contact, created = self.contacts.create_or_get(
            payload=payload,
            metadata=self._safe_metadata(metadata),
            idempotency_key_hash=idempotency_hash,
            request_id=request_id,
        )
        if not created:
            ai = stored_contact.get("ai") or AIInsight(
                sentiment=Sentiment.NEUTRAL,
                category=ContactCategory.OTHER,
                priority=Priority.NORMAL,
                confidence=1.0,
                summary="Повторный idempotent-запрос уже принят и еще обрабатывается.",
                suggested_reply="Ваше обращение уже принято. Повторная отправка не создаст дубликат.",
                provider="system",
                fallback_used=False,
                error=None,
            )
            delivery = stored_contact.get("delivery") or DeliveryResult(
                status=DeliveryStatus.QUEUED,
                queued_events=0,
                sent_events=0,
                failed_events=0,
            )
            return ContactResponse(
                contact_id=stored_contact["id"],
                status=stored_contact["status"],
                deduplicated=True,
                ai=ai,
                delivery=delivery,
                request_id=request_id,
                created_at=stored_contact["created_at"],
            )

        ai = await self.ai_service.analyze(payload)
        stored_contact = self.contacts.update(
            stored_contact["id"],
            status=ContactStatus.AI_ANALYZED,
            ai=ai.model_dump(mode="json"),
            event_type="contact.ai_analyzed",
            event_details={"provider": ai.provider, "fallback_used": ai.fallback_used},
        ) or stored_contact

        self.email_service.queue_contact_notifications(stored_contact, ai)
        stored_contact = self.contacts.update(
            stored_contact["id"],
            status=ContactStatus.NOTIFICATIONS_QUEUED,
            event_type="contact.notifications_queued",
        ) or stored_contact

        self.email_service.dispatch_due(limit=20)
        delivery = self.email_service.delivery_result_for_contact(stored_contact["id"])
        final_status = ContactStatus.COMPLETED
        stored_contact = self.contacts.update(
            stored_contact["id"],
            status=final_status,
            delivery=delivery.model_dump(mode="json"),
            event_type="contact.completed",
            event_details={"delivery_status": delivery.status.value},
        ) or stored_contact

        self.metrics.record_contact(
            ai=ai.model_dump(mode="json"),
            delivery_status=delivery.status.value,
            completed=True,
        )

        return ContactResponse(
            contact_id=stored_contact["id"],
            status=stored_contact["status"],
            deduplicated=not created,
            ai=ai,
            delivery=delivery,
            request_id=request_id,
            created_at=stored_contact["created_at"],
        )

    def _safe_metadata(self, metadata: Dict[str, Any]) -> Dict[str, Any]:
        client_ip = metadata.get("client_ip", "unknown")
        return {
            "client_ip_hash": stable_hash(client_ip, self.app_secret),
            "user_agent": metadata.get("user_agent", ""),
            "origin": metadata.get("origin", ""),
        }
