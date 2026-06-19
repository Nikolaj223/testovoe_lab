# API Examples

## Contact

```bash
curl -X POST http://127.0.0.1:8000/api/contact \
  -H "Content-Type: application/json" \
  -H "Idempotency-Key: demo-contact-1" \
  -d '{
    "name": "Nikolay Ivanov",
    "phone": "+79991234567",
    "email": "nikolay@example.com",
    "comment": "Срочно нужна помощь с production API и webhook retry.",
    "source_page": "/"
  }'
```

## Health

```bash
curl http://127.0.0.1:8000/api/health
```

## Metrics

```bash
curl http://127.0.0.1:8000/api/metrics \
  -H "X-Admin-Token: $ADMIN_TOKEN"
```

## Dispatch Outbox

```bash
curl -X POST http://127.0.0.1:8000/api/admin/outbox/dispatch \
  -H "X-Admin-Token: $ADMIN_TOKEN"
```

