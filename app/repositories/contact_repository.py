from copy import deepcopy
from typing import Any, Dict, List, Optional, Tuple

from app.domain.statuses import ContactStatus
from app.repositories.json_store import JsonFileStore
from app.schemas.contact import ContactCreate
from app.utils.ids import new_id
from app.utils.time import utc_now_iso


def _default_contacts() -> Dict[str, Any]:
    return {"items": [], "idempotency_index": {}}


class ContactRepository:
    def __init__(self, store: JsonFileStore):
        self.store = store

    def create_or_get(
        self,
        payload: ContactCreate,
        metadata: Dict[str, Any],
        idempotency_key_hash: Optional[str],
        request_id: str,
    ) -> Tuple[Dict[str, Any], bool]:
        now = utc_now_iso()

        def mutate(data: Dict[str, Any]) -> Tuple[Dict[str, Any], bool]:
            if idempotency_key_hash:
                existing_id = data.setdefault("idempotency_index", {}).get(idempotency_key_hash)
                if existing_id:
                    existing = self._find_in_data(data, existing_id)
                    if existing:
                        return deepcopy(existing), False

            contact = {
                "id": new_id("cnt"),
                "request_id": request_id,
                "idempotency_key_hash": idempotency_key_hash,
                "status": ContactStatus.RECEIVED.value,
                "payload": payload.model_dump(mode="json"),
                "metadata": metadata,
                "ai": None,
                "delivery": None,
                "events": [
                    {
                        "at": now,
                        "type": "contact.received",
                        "details": {"request_id": request_id},
                    }
                ],
                "created_at": now,
                "updated_at": now,
            }
            data.setdefault("items", []).append(contact)
            if idempotency_key_hash:
                data.setdefault("idempotency_index", {})[idempotency_key_hash] = contact["id"]
            return deepcopy(contact), True

        return self.store.update(mutate)

    def update(
        self,
        contact_id: str,
        status: Optional[ContactStatus] = None,
        ai: Optional[Dict[str, Any]] = None,
        delivery: Optional[Dict[str, Any]] = None,
        event_type: Optional[str] = None,
        event_details: Optional[Dict[str, Any]] = None,
    ) -> Optional[Dict[str, Any]]:
        now = utc_now_iso()

        def mutate(data: Dict[str, Any]) -> Optional[Dict[str, Any]]:
            contact = self._find_in_data(data, contact_id)
            if not contact:
                return None
            if status is not None:
                contact["status"] = status.value
            if ai is not None:
                contact["ai"] = ai
            if delivery is not None:
                contact["delivery"] = delivery
            if event_type is not None:
                contact.setdefault("events", []).append(
                    {
                        "at": now,
                        "type": event_type,
                        "details": event_details or {},
                    }
                )
            contact["updated_at"] = now
            return deepcopy(contact)

        return self.store.update(mutate)

    def get(self, contact_id: str) -> Optional[Dict[str, Any]]:
        data = self.store.read()
        contact = self._find_in_data(data, contact_id)
        return deepcopy(contact) if contact else None

    def list_all(self) -> List[Dict[str, Any]]:
        data = self.store.read()
        return deepcopy(data.get("items", []))

    @staticmethod
    def _find_in_data(data: Dict[str, Any], contact_id: str) -> Optional[Dict[str, Any]]:
        for item in data.get("items", []):
            if item.get("id") == contact_id:
                return item
        return None

