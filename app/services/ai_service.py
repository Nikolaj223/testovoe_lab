import json
import logging
from typing import Any, Dict, Optional

import httpx

from app.core.config import Settings
from app.domain.statuses import ContactCategory, Priority, Sentiment
from app.schemas.contact import AIInsight, ContactCreate


logger = logging.getLogger("app")


AI_SYSTEM_PROMPT = """
You are an assistant inside a backend API for a developer landing page.
Analyze a contact form message. Return compact JSON only.
Fields:
- sentiment: positive | neutral | negative | urgent
- category: project | bug_report | support | hiring | partnership | spam | other
- priority: low | normal | high | urgent
- confidence: number from 0 to 1
- summary: one short Russian sentence
- suggested_reply: polite Russian answer, 2-3 sentences
Rules:
- Do not invent facts.
- If the text looks like spam, set category=spam and priority=low.
- If the user asks for urgent production help, use priority=urgent.
"""


class AIService:
    def __init__(self, settings: Settings):
        self.settings = settings

    async def analyze(self, payload: ContactCreate) -> AIInsight:
        if payload.company_website:
            return self._fallback(payload, provider="honeypot", error="honeypot field is not empty")
        if self.settings.ai_provider == "openai" and self.settings.openai_api_key:
            return await self._analyze_with_openai(payload)
        return self._fallback(payload, provider="heuristic", error="AI provider is not configured")

    async def _analyze_with_openai(self, payload: ContactCreate) -> AIInsight:
        request_json = {
            "model": self.settings.openai_model,
            "input": [
                {"role": "system", "content": AI_SYSTEM_PROMPT.strip()},
                {"role": "user", "content": json.dumps(payload.model_dump(mode="json"), ensure_ascii=False)},
            ],
            "text": {
                "format": {
                    "type": "json_schema",
                    "name": "contact_ai_analysis",
                    "strict": True,
                    "schema": {
                        "type": "object",
                        "additionalProperties": False,
                        "required": [
                            "sentiment",
                            "category",
                            "priority",
                            "confidence",
                            "summary",
                            "suggested_reply",
                        ],
                        "properties": {
                            "sentiment": {"type": "string", "enum": [item.value for item in Sentiment]},
                            "category": {"type": "string", "enum": [item.value for item in ContactCategory]},
                            "priority": {"type": "string", "enum": [item.value for item in Priority]},
                            "confidence": {"type": "number", "minimum": 0, "maximum": 1},
                            "summary": {"type": "string", "maxLength": 240},
                            "suggested_reply": {"type": "string", "maxLength": 700},
                        },
                    },
                }
            },
            "max_output_tokens": self.settings.ai_max_output_tokens,
        }
        try:
            async with httpx.AsyncClient(timeout=self.settings.ai_timeout_seconds) as client:
                response = await client.post(
                    f"{self.settings.openai_base_url.rstrip('/')}/responses",
                    headers={
                        "Authorization": f"Bearer {self.settings.openai_api_key}",
                        "Content-Type": "application/json",
                    },
                    json=request_json,
                )
                response.raise_for_status()
            text = self._extract_response_text(response.json())
            parsed = json.loads(text)
            return AIInsight(**parsed, provider="openai", fallback_used=False, error=None)
        except Exception as exc:  # noqa: BLE001 - graceful fallback is a requirement here
            logger.warning("AI provider failed; fallback is used: %s", exc)
            return self._fallback(payload, provider="heuristic", error=str(exc))

    def _fallback(self, payload: ContactCreate, provider: str, error: Optional[str]) -> AIInsight:
        comment = payload.comment.lower()
        urgent_words = {"срочно", "urgent", "asap", "горит", "production", "продакшен", "авария"}
        negative_words = {"ошибка", "bug", "сломалось", "не работает", "problem", "проблема"}
        hiring_words = {"вакансия", "работа", "job", "interview", "найм", "резюме"}
        partnership_words = {"партнер", "partnership", "интеграция", "collaboration"}
        spam_words = {"casino", "crypto profit", "виагра", "loan now", "free money"}

        if any(word in comment for word in spam_words) or payload.company_website:
            category = ContactCategory.SPAM
            sentiment = Sentiment.NEUTRAL
            priority = Priority.LOW
            summary = "Сообщение похоже на спам или автоматическую отправку."
        elif any(word in comment for word in urgent_words):
            category = ContactCategory.SUPPORT
            sentiment = Sentiment.URGENT
            priority = Priority.URGENT
            summary = "Пользователь сообщает о срочной задаче или проблеме."
        elif any(word in comment for word in negative_words):
            category = ContactCategory.BUG_REPORT
            sentiment = Sentiment.NEGATIVE
            priority = Priority.HIGH
            summary = "Пользователь описывает проблему, которую нужно разобрать."
        elif any(word in comment for word in hiring_words):
            category = ContactCategory.HIRING
            sentiment = Sentiment.POSITIVE
            priority = Priority.NORMAL
            summary = "Сообщение связано с наймом или обсуждением работы."
        elif any(word in comment for word in partnership_words):
            category = ContactCategory.PARTNERSHIP
            sentiment = Sentiment.POSITIVE
            priority = Priority.NORMAL
            summary = "Пользователь интересуется интеграцией или сотрудничеством."
        else:
            category = ContactCategory.PROJECT
            sentiment = Sentiment.NEUTRAL
            priority = Priority.NORMAL
            summary = "Пользователь хочет обсудить проект или backend-задачу."

        suggested_reply = (
            f"{payload.name}, спасибо за обращение. Я получил сообщение и изучу детали. "
            "Если вопрос срочный, отвечу в приоритетном порядке; если нужны уточнения, задам их в ответном письме."
        )
        return AIInsight(
            sentiment=sentiment,
            category=category,
            priority=priority,
            confidence=0.62 if category != ContactCategory.SPAM else 0.75,
            summary=summary,
            suggested_reply=suggested_reply,
            provider=provider,
            fallback_used=True,
            error=error,
        )

    @staticmethod
    def _extract_response_text(data: Dict[str, Any]) -> str:
        if isinstance(data.get("output_text"), str):
            return data["output_text"]
        for item in data.get("output", []):
            for content in item.get("content", []):
                if isinstance(content, dict) and isinstance(content.get("text"), str):
                    return content["text"]
        raise ValueError("OpenAI response did not contain output text")

