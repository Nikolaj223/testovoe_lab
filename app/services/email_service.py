import logging
import smtplib
from email.message import EmailMessage
from pathlib import Path
from typing import Any, Dict, List

from app.core.config import Settings
from app.core.security import mask_email, mask_phone, sanitize_for_email
from app.domain.statuses import DeliveryStatus
from app.repositories.outbox_repository import OutboxRepository
from app.schemas.contact import AIInsight, DeliveryResult


logger = logging.getLogger("app")


class EmailService:
    def __init__(self, settings: Settings, outbox_repository: OutboxRepository):
        self.settings = settings
        self.outbox_repository = outbox_repository

    def queue_contact_notifications(self, contact: Dict[str, Any], ai: AIInsight) -> List[Dict[str, Any]]:
        payload = contact["payload"]
        owner_body = self._owner_body(contact, ai)
        user_body = self._user_body(payload, ai)
        events = [
            OutboxRepository.owner_event(
                self.settings.owner_email,
                f"New contact: {payload['name']} [{ai.category.value}]",
                owner_body,
            ),
            OutboxRepository.user_copy_event(
                payload["email"],
                "Ваше обращение получено",
                user_body,
            ),
        ]
        return self.outbox_repository.add_email_events(contact["id"], events)

    def dispatch_due(self, limit: int = 20) -> Dict[str, int]:
        if self.settings.mail_transport == "disabled":
            return {"sent": 0, "failed": 0}
        reserved = self.outbox_repository.reserve_due(limit=limit)
        sent = 0
        failed = 0
        for event in reserved:
            try:
                self._send_event(event)
                self.outbox_repository.mark_sent(event["id"])
                sent += 1
            except Exception as exc:  # noqa: BLE001 - outbox failures must not break API writes
                logger.warning("Email outbox event failed event_id=%s error=%s", event.get("id"), exc)
                self.outbox_repository.mark_failed(event["id"], str(exc))
                failed += 1
        return {"sent": sent, "failed": failed}

    def delivery_result_for_contact(self, contact_id: str) -> DeliveryResult:
        if self.settings.mail_transport == "disabled":
            return DeliveryResult(
                status=DeliveryStatus.DISABLED,
                queued_events=0,
                sent_events=0,
                failed_events=0,
            )
        summary = self.outbox_repository.summary_for_contact(contact_id)
        if summary["failed"] > 0:
            status = DeliveryStatus.FAILED_FINAL
        elif summary["queued"] > 0 and summary["sent"] > 0:
            status = DeliveryStatus.PARTIALLY_SENT
        elif summary["queued"] > 0:
            status = DeliveryStatus.QUEUED
        else:
            status = DeliveryStatus.SENT
        return DeliveryResult(
            status=status,
            queued_events=summary["queued"],
            sent_events=summary["sent"],
            failed_events=summary["failed"],
        )

    def _send_event(self, event: Dict[str, Any]) -> None:
        payload = event["payload"]
        if self.settings.mail_transport == "file":
            self._write_email_file(event["id"], payload)
            return
        if self.settings.mail_transport == "smtp":
            self._send_smtp(payload)
            return
        raise ValueError(f"Unsupported MAIL_TRANSPORT={self.settings.mail_transport}")

    def _write_email_file(self, event_id: str, payload: Dict[str, str]) -> None:
        self.settings.mailbox_dir.mkdir(parents=True, exist_ok=True)
        path = Path(self.settings.mailbox_dir) / f"{event_id}.eml"
        message = self._build_message(payload)
        path.write_text(message.as_string(), encoding="utf-8")

    def _send_smtp(self, payload: Dict[str, str]) -> None:
        message = self._build_message(payload)
        if not self.settings.smtp_host:
            raise ValueError("SMTP_HOST is required for smtp transport")
        with smtplib.SMTP(self.settings.smtp_host, self.settings.smtp_port, timeout=10) as smtp:
            if self.settings.smtp_use_tls:
                smtp.starttls()
            if self.settings.smtp_username and self.settings.smtp_password:
                smtp.login(self.settings.smtp_username, self.settings.smtp_password)
            smtp.send_message(message)

    def _build_message(self, payload: Dict[str, str]) -> EmailMessage:
        message = EmailMessage()
        message["From"] = self.settings.mail_from
        message["To"] = payload["to"]
        message["Subject"] = payload["subject"]
        message.set_content(payload["body"])
        return message

    def _owner_body(self, contact: Dict[str, Any], ai: AIInsight) -> str:
        payload = contact["payload"]
        return "\n".join(
            [
                "New contact form submission",
                "",
                f"Contact ID: {contact['id']}",
                f"Request ID: {contact['request_id']}",
                f"Name: {sanitize_for_email(payload['name'])}",
                f"Email: {mask_email(payload['email'])}",
                f"Phone: {mask_phone(payload['phone'])}",
                f"Source page: {payload.get('source_page') or '-'}",
                "",
                f"AI category: {ai.category.value}",
                f"AI sentiment: {ai.sentiment.value}",
                f"AI priority: {ai.priority.value}",
                f"AI confidence: {ai.confidence}",
                f"AI fallback used: {ai.fallback_used}",
                f"AI summary: {ai.summary}",
                "",
                "Comment:",
                sanitize_for_email(payload["comment"]),
            ]
        )

    def _user_body(self, payload: Dict[str, Any], ai: AIInsight) -> str:
        return "\n".join(
            [
                f"Здравствуйте, {sanitize_for_email(payload['name'])}.",
                "",
                ai.suggested_reply,
                "",
                "Кратко по вашему обращению:",
                ai.summary,
                "",
                "Это автоматическое подтверждение. На письмо можно ответить, если нужно добавить детали.",
            ]
        )

