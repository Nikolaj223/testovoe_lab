from copy import deepcopy
from datetime import timedelta
from typing import Any, Dict, List

from app.domain.statuses import OutboxStatus, OutboxType
from app.repositories.json_store import JsonFileStore
from app.utils.ids import new_id
from app.utils.time import utc_now, utc_now_iso


def _default_outbox() -> Dict[str, Any]:
    return {"items": []}


class OutboxRepository:
    def __init__(self, store: JsonFileStore, max_attempts: int, retry_seconds: int):
        self.store = store
        self.max_attempts = max_attempts
        self.retry_seconds = retry_seconds

    def add_email_events(self, contact_id: str, events: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        now = utc_now_iso()

        def mutate(data: Dict[str, Any]) -> List[Dict[str, Any]]:
            created = []
            for event in events:
                item = {
                    "id": new_id("evt"),
                    "contact_id": contact_id,
                    "type": event["type"],
                    "status": OutboxStatus.QUEUED.value,
                    "attempts": 0,
                    "max_attempts": self.max_attempts,
                    "next_attempt_at": now,
                    "last_error": None,
                    "payload": event["payload"],
                    "created_at": now,
                    "updated_at": now,
                }
                data.setdefault("items", []).append(item)
                created.append(deepcopy(item))
            return created

        return self.store.update(mutate)

    def reserve_due(self, limit: int = 20) -> List[Dict[str, Any]]:
        now = utc_now_iso()

        def mutate(data: Dict[str, Any]) -> List[Dict[str, Any]]:
            reserved = []
            for item in data.setdefault("items", []):
                if len(reserved) >= limit:
                    break
                if item.get("status") not in {OutboxStatus.QUEUED.value, OutboxStatus.RETRYING.value}:
                    continue
                if item.get("next_attempt_at", now) > now:
                    continue
                item["status"] = OutboxStatus.PROCESSING.value
                item["attempts"] = int(item.get("attempts", 0)) + 1
                item["updated_at"] = now
                reserved.append(deepcopy(item))
            return reserved

        return self.store.update(mutate)

    def mark_sent(self, event_id: str) -> None:
        now = utc_now_iso()

        def mutate(data: Dict[str, Any]) -> None:
            item = self._find(data, event_id)
            if item:
                item["status"] = OutboxStatus.SENT.value
                item["last_error"] = None
                item["updated_at"] = now

        self.store.update(mutate)

    def mark_failed(self, event_id: str, error: str) -> None:
        now_dt = utc_now()
        now = now_dt.isoformat().replace("+00:00", "Z")
        next_attempt = (now_dt + timedelta(seconds=self.retry_seconds)).isoformat().replace("+00:00", "Z")

        def mutate(data: Dict[str, Any]) -> None:
            item = self._find(data, event_id)
            if not item:
                return
            attempts = int(item.get("attempts", 0))
            max_attempts = int(item.get("max_attempts", self.max_attempts))
            item["status"] = (
                OutboxStatus.FAILED_FINAL.value
                if attempts >= max_attempts
                else OutboxStatus.RETRYING.value
            )
            item["last_error"] = error[:500]
            item["next_attempt_at"] = next_attempt
            item["updated_at"] = now

        self.store.update(mutate)

    def summary_for_contact(self, contact_id: str) -> Dict[str, int]:
        data = self.store.read()
        summary = {"queued": 0, "sent": 0, "failed": 0}
        for item in data.get("items", []):
            if item.get("contact_id") != contact_id:
                continue
            status = item.get("status")
            if status == OutboxStatus.SENT.value:
                summary["sent"] += 1
            elif status == OutboxStatus.FAILED_FINAL.value:
                summary["failed"] += 1
            else:
                summary["queued"] += 1
        return summary

    def stats(self) -> Dict[str, int]:
        data = self.store.read()
        stats: Dict[str, int] = {}
        for item in data.get("items", []):
            status = item.get("status", "unknown")
            stats[status] = stats.get(status, 0) + 1
        return stats

    @staticmethod
    def owner_event(to_email: str, subject: str, body: str) -> Dict[str, Any]:
        return {
            "type": OutboxType.OWNER_NOTIFICATION.value,
            "payload": {"to": to_email, "subject": subject, "body": body},
        }

    @staticmethod
    def user_copy_event(to_email: str, subject: str, body: str) -> Dict[str, Any]:
        return {
            "type": OutboxType.USER_COPY.value,
            "payload": {"to": to_email, "subject": subject, "body": body},
        }

    @staticmethod
    def _find(data: Dict[str, Any], event_id: str) -> Dict[str, Any]:
        for item in data.get("items", []):
            if item.get("id") == event_id:
                return item
        return {}

