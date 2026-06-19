import time
from dataclasses import dataclass
from typing import Any, Dict

from app.repositories.json_store import JsonFileStore


def _default_rate_limits() -> Dict[str, Any]:
    return {"keys": {}}


@dataclass(frozen=True)
class RateLimitDecision:
    allowed: bool
    remaining: int
    retry_after_seconds: int


class RateLimitRepository:
    def __init__(self, store: JsonFileStore):
        self.store = store

    def hit(self, key: str, limit: int, window_seconds: int) -> RateLimitDecision:
        now = time.time()
        cutoff = now - window_seconds

        def mutate(data: Dict[str, Any]) -> RateLimitDecision:
            keys = data.setdefault("keys", {})
            timestamps = [ts for ts in keys.get(key, []) if ts > cutoff]
            if len(timestamps) >= limit:
                retry_after = max(1, int(timestamps[0] + window_seconds - now))
                keys[key] = timestamps
                return RateLimitDecision(False, 0, retry_after)
            timestamps.append(now)
            keys[key] = timestamps
            return RateLimitDecision(True, max(0, limit - len(timestamps)), 0)

        return self.store.update(mutate)

