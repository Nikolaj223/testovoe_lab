from typing import Any, Dict

from app.repositories.metrics_repository import MetricsRepository


class MetricsService:
    def __init__(self, metrics_repository: MetricsRepository):
        self.metrics_repository = metrics_repository

    def snapshot(self) -> Dict[str, Any]:
        return self.metrics_repository.snapshot()

