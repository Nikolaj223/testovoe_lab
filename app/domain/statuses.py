from enum import Enum


class ContactStatus(str, Enum):
    RECEIVED = "received"
    AI_ANALYZED = "ai_analyzed"
    NOTIFICATIONS_QUEUED = "notifications_queued"
    COMPLETED = "completed"
    FAILED_RETRIABLE = "failed_retriable"
    FAILED_FINAL = "failed_final"


class Sentiment(str, Enum):
    POSITIVE = "positive"
    NEUTRAL = "neutral"
    NEGATIVE = "negative"
    URGENT = "urgent"


class ContactCategory(str, Enum):
    PROJECT = "project"
    BUG_REPORT = "bug_report"
    SUPPORT = "support"
    HIRING = "hiring"
    PARTNERSHIP = "partnership"
    SPAM = "spam"
    OTHER = "other"


class Priority(str, Enum):
    LOW = "low"
    NORMAL = "normal"
    HIGH = "high"
    URGENT = "urgent"


class DeliveryStatus(str, Enum):
    QUEUED = "queued"
    SENT = "sent"
    PARTIALLY_SENT = "partially_sent"
    RETRYING = "retrying"
    DISABLED = "disabled"
    FAILED_FINAL = "failed_final"


class OutboxStatus(str, Enum):
    QUEUED = "queued"
    PROCESSING = "processing"
    SENT = "sent"
    RETRYING = "retrying"
    FAILED_FINAL = "failed_final"


class OutboxType(str, Enum):
    OWNER_NOTIFICATION = "owner_notification"
    USER_COPY = "user_copy"

