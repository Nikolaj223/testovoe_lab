from app.core.errors import RateLimitExceeded
from app.core.security import stable_hash
from app.repositories.metrics_repository import MetricsRepository
from app.repositories.rate_limit_repository import RateLimitRepository


class RateLimiter:
    def __init__(
        self,
        repository: RateLimitRepository,
        metrics_repository: MetricsRepository,
        secret: str,
        limit: int,
        window_seconds: int,
    ):
        self.repository = repository
        self.metrics_repository = metrics_repository
        self.secret = secret
        self.limit = limit
        self.window_seconds = window_seconds

    def check_ip(self, ip: str) -> None:
        self._check(f"ip:{stable_hash(ip, self.secret)}")

    def check_email(self, email: str) -> None:
        self._check(f"email:{stable_hash(email.lower(), self.secret)}")

    def _check(self, key: str) -> None:
        decision = self.repository.hit(key, self.limit, self.window_seconds)
        if decision.allowed:
            return
        self.metrics_repository.record_rate_limited()
        raise RateLimitExceeded(
            details={
                "retry_after_seconds": decision.retry_after_seconds,
                "limit": self.limit,
                "window_seconds": self.window_seconds,
            },
            headers={"Retry-After": str(decision.retry_after_seconds)},
        )

