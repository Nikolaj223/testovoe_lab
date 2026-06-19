# Developer Landing API

Backend-сервис для лендинг-презентации разработчика: контактная форма, REST API, AI-анализ обращения, email-уведомления, rate limiting, файловое хранение, OpenAPI-документация и небольшой frontend-demo клиент.

## Стек

- Python 3.9+
- FastAPI, Pydantic, Uvicorn
- httpx для AI API
- JSON-файлы как storage: контакты, rate limits, metrics, outbox
- SMTP или file-mail transport для email-уведомлений
- Swagger/OpenAPI: `/docs`, `/redoc`, `/openapi.json`

## Быстрый запуск

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
cp .env.example .env
uvicorn app.main:app --reload
```

Проверка:

```bash
curl http://127.0.0.1:8000/api/health
```

Frontend-demo:

```bash
python3 -m http.server 3000 -d frontend
```

Открыть: `http://127.0.0.1:3000`.

## Переменные окружения

Основные настройки лежат в `.env.example`.

- `OPENAI_API_KEY` - ключ OpenAI. Если пустой, сервис использует heuristic fallback и продолжает работать.
- `OPENAI_MODEL` - модель для AI-анализа, по умолчанию `gpt-4o-mini`.
- `MAIL_TRANSPORT` - `file`, `smtp` или `disabled`.
- `OWNER_EMAIL` - куда отправлять письмо владельцу сайта.
- `ADMIN_TOKEN` - если задан, защищает `/api/metrics` и `/api/admin/*`.
- `RATE_LIMIT_REQUESTS`, `RATE_LIMIT_WINDOW_SECONDS` - антиспам-лимиты.
- `CORS_ORIGINS` - список origin фронтенда через запятую.

## API

### POST `/api/contact`

Полный цикл: request id -> validation -> rate limit -> idempotency -> AI -> email outbox -> response.

```bash
curl -X POST http://127.0.0.1:8000/api/contact \
  -H "Content-Type: application/json" \
  -H "Idempotency-Key: demo-contact-1" \
  -d '{
    "name": "Nikolay Ivanov",
    "phone": "+79991234567",
    "email": "nikolay@example.com",
    "comment": "Хочу обсудить backend-интеграцию с AI и очередями.",
    "source_page": "/"
  }'
```

Успешный ответ:

```json
{
  "contact_id": "cnt_...",
  "status": "completed",
  "deduplicated": false,
  "ai": {
    "sentiment": "neutral",
    "category": "project",
    "priority": "normal",
    "confidence": 0.62,
    "summary": "Пользователь хочет обсудить проект или backend-задачу.",
    "suggested_reply": "...",
    "provider": "heuristic",
    "fallback_used": true,
    "error": "AI provider is not configured"
  },
  "delivery": {
    "status": "sent",
    "queued_events": 0,
    "sent_events": 2,
    "failed_events": 0
  },
  "request_id": "req_...",
  "created_at": "..."
}
```

Ошибки возвращаются в едином формате:

```json
{
  "error": {
    "code": "validation_error",
    "message": "Request payload is invalid",
    "details": {},
    "request_id": "req_..."
  }
}
```

### GET `/api/health`

Проверяет состояние сервиса, storage, AI mode и mail transport.

### GET `/api/metrics`

Возвращает статистику обращений, AI fallback, категории, delivery status. Если `ADMIN_TOKEN` задан, нужен заголовок `X-Admin-Token`.

### POST `/api/admin/outbox/dispatch`

Ручной запуск отправки email outbox. Нужен `X-Admin-Token`, если настроен `ADMIN_TOKEN`.

## Архитектура

Слои:

- `app/api/v1` - controllers/routers.
- `app/services` - бизнес-логика: contact flow, AI, email, rate limit, metrics.
- `app/repositories` - файловое хранение с lock-файлами и atomic write.
- `app/schemas` - Pydantic validation и response models.
- `app/core` - config, logging, middleware, global error handler.
- `app/domain` - статусы и enum-ы.

Производственные паттерны, добавленные сверх минимума:

- `X-Request-ID` на каждый запрос.
- Idempotency-Key для защиты от повторной отправки формы.
- Outbox pattern для email: API не теряет обращение, если SMTP временно недоступен.
- Разделены статусы обращения (`received`, `ai_analyzed`, `completed`) и статусы доставки email (`queued`, `sent`, `retrying`).
- Файловые locks и atomic replace для JSON storage.
- PII-safe request logs: IP/email не пишутся в request log в открытом виде.
- Honeypot field `company_website` для простого антибот-сигнала.

## AI-интеграция

AI используется на backend для:

- анализа тональности;
- классификации обращения;
- определения приоритета;
- генерации короткого ответа пользователю.

Если `OPENAI_API_KEY` не задан или API недоступен, срабатывает fallback-классификатор по правилам. Контакт все равно сохраняется, письма ставятся в outbox, API отвечает успешно.

Системный prompt лежит в `app/services/ai_service.py` как `AI_SYSTEM_PROMPT`.

## Хранение данных

- `data/contacts.json` - обращения и их workflow events.
- `data/outbox.json` - email outbox.
- `data/rate_limits.json` - rate limit windows.
- `data/metrics.json` - агрегированная статистика.
- `data/logs/requests.log` - все HTTP-запросы в JSONL.
- `data/logs/app.log` - application logs.
- `data/mailbox/*.eml` - письма при `MAIL_TRANSPORT=file`.

## Тесты

```bash
pytest
```

Покрывается основной flow, idempotency, validation error shape и rate limiting.

## Деплой

Docker:

```bash
docker build -t developer-landing-api .
docker run --env-file .env -p 8000:8000 developer-landing-api
```

Render: можно использовать `render.yaml`. Для production стоит заменить файловое хранение на PostgreSQL/Redis, но для условий тестового JSON storage выбран осознанно: он проще деплоится, прозрачен для ревью и закрывает требование без лишней инфраструктуры.

## Что сделано с помощью AI

AI использовался как pair-programming помощник:

- разложить требования вакансии на backend checklist;
- предложить слоистую структуру проекта;
- сгенерировать черновики prompt-а для AI-классификации;
- проверить edge cases: rate limit, idempotency, outbox retry, graceful fallback.

Вручную были приняты и отредактированы архитектурные решения: хранение PII, разделение статусов, формат ошибок, fallback-поведение, тесты и документация.

## Честный опыт и почему такие решения

У меня нет прямого production-опыта именно с LATAM P2P rails вроде PIX/SPEI/Nequi. При этом есть близкий financial-processing опыт: cashback, комиссии, статусы транзакций, on-chain confirmations, очереди, webhook/event-flow, PostgreSQL/Redis, Web3/lending risk-state. Поэтому в этом проекте я показал похожие инженерные принципы без ложных заявлений: idempotency, outbox, retry, раздельные статусы, audit events, безопасные логи и graceful degradation.

Дополнительная senior-заметка: [docs/SENIOR_NOTES.md](docs/SENIOR_NOTES.md).

