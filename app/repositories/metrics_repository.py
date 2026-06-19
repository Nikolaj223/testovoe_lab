from typing import Any, Dict

from app.repositories.json_store import JsonFileStore
from app.utils.time import utc_now_iso


def _default_metrics() -> Dict[str, Any]:
    return {
        "contacts_total": 0,
        "contacts_completed": 0,
        "rate_limited_total": 0,
        "ai_fallback_total": 0,
        "by_sentiment": {},
        "by_category": {},
        "delivery": {},
        "updated_at": None,
    }


class MetricsRepository:
    def __init__(self, store: JsonFileStore):
        self.store = store

    def record_contact(self, ai: Dict[str, Any], delivery_status: str, completed: bool) -> None:
        def mutate(data: Dict[str, Any]) -> None:
            data["contacts_total"] = int(data.get("contacts_total", 0)) + 1
            if completed:
                data["contacts_completed"] = int(data.get("contacts_completed", 0)) + 1
            if ai.get("fallback_used"):
                data["ai_fallback_total"] = int(data.get("ai_fallback_total", 0)) + 1
            self._inc(data.setdefault("by_sentiment", {}), ai.get("sentiment", "unknown"))
            self._inc(data.setdefault("by_category", {}), ai.get("category", "unknown"))
            self._inc(data.setdefault("delivery", {}), delivery_status)
            data["updated_at"] = utc_now_iso()

        self.store.update(mutate)

    def record_rate_limited(self) -> None:
        def mutate(data: Dict[str, Any]) -> None:
            data["rate_limited_total"] = int(data.get("rate_limited_total", 0)) + 1
            data["updated_at"] = utc_now_iso()

        self.store.update(mutate)

    def snapshot(self) -> Dict[str, Any]:
        data = self.store.read()
        default = _default_metrics()
        default.update(data)
        return default

    @staticmethod
    def _inc(bucket: Dict[str, int], key: str) -> None:
        bucket[key] = int(bucket.get(key, 0)) + 1

