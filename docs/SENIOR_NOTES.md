# Senior Backend Notes

Эта заметка не притворяется, что проект является платежной системой. Она показывает, как я бы рассуждал о более рискованном financial-processing домене и какие похожие решения уже заложены в тестовый API.

## Что уже показано в проекте

- FSM обращения: `received -> ai_analyzed -> notifications_queued -> completed`.
- Отдельный FSM outbox: `queued -> processing -> sent/retrying/failed_final`.
- Idempotency-Key против повторной отправки формы.
- Outbox вместо смешивания бизнес-статуса и статуса callback/email delivery.
- Lock вокруг файлового storage как локальный аналог критической секции.
- Request logs, audit events, metrics и fallback при недоступности AI.

## Если переносить мышление на платежный домен

Payment status и callback/postback status нельзя смешивать. Платеж может быть `paid_confirmed`, а postback merchant-у при этом еще `queued/retrying/failed_final`.

Нормальный FSM платежа:

`created -> requisite_issued -> waiting_payment -> incoming_seen -> matching_review -> paid_confirmed -> merchant_credited -> completed`

Отдельные ветки:

- `expired` - истекло время оплаты;
- `dispute` - есть конфликт matching/evidence;
- `failed_retriable` - временная ошибка внешней операции;
- `failed_final` - финальная ошибка без автоматического retry.

Побочные эффекты должны идти через ledger/outbox: confirmation создает ledger entry, merchant credit создает отдельную проводку, postback уходит из outbox с retry и idempotency.

## Выдача реквизитов

Для PIX/CLABE/phone нужен не один общий `bank_transfer`, а rail-specific правила:

- активность дропа и device online/offline;
- дневные и месячные лимиты;
- cooldown/draining/blocked;
- история dispute/unmatched;
- запрет двух открытых заявок одной суммы на одном реквизите;
- защита параллельной выдачи через transaction lock, unique index или `SELECT ... FOR UPDATE SKIP LOCKED`.

Идентификатор реквизита хранится как `identifier_hash`, `display_mask`, optional encrypted full identifier и `details JSONB` для rail-specific полей: PIX chave type, SPEI CLABE/clave de rastreo, wallet phone.

## Матчинг поступлений

Raw push сохраняется всегда. Parser достает сумму, валюту, банк, отправителя, rail, маску реквизита и внешние идентификаторы.

Matcher ищет заявку по сумме, реквизиту, времени, rail и статусу:

- один кандидат - auto-confirm;
- несколько кандидатов - `matching_review` или `dispute`;
- для PIX учитывать `txid/endToEndId`;
- для SPEI учитывать `clave de rastreo` и CEP/Banxico;
- для Nequi/Yape/Daviplata осторожнее с неполными metadata.

Чек или скриншот - это evidence, но не факт денег. Оператор должен видеть raw push, заявку, реквизит, похожие events, evidence, OCR/metadata и историю matching.

## Реальные гонки и закрытие

- Двойной push: два одинаковых банковских события могут дважды подтвердить платеж. Закрытие: idempotency по external event id, unique index, ledger guard.
- Двойная выдача реквизита: два запроса получают один и тот же slot. Закрытие: DB lock, unique constraint на open payment amount+requisite, `FOR UPDATE SKIP LOCKED`.
- Expired + late push: платеж истек, но деньги пришли позже. Закрытие: отдельный статус `incoming_seen`/`matching_review`, ручной policy, нельзя молча терять raw push.
- Два worker-а берут одну задачу: двойной callback или email. Закрытие: outbox reservation, processing lock, attempts, idempotent receiver.
- Callback retry: merchant может получить дубль. Закрытие: event id, signature, retry policy, separate callback status.

## Ротация и распределение

Статусы реквизита: `active`, `cooldown`, `draining`, `blocked`.

Инициаторы: limit worker, risk worker, heartbeat monitor, matcher, оператор. Уже выданные заявки в `draining` не отменяются автоматически: новые выдачи прекращаются, старые ждут оплаты/expiry/dispute.

Распределение трафика по дропам строится через score: лимиты, warm-up новых, weighted distribution прогретых, auto cooldown/draining/block при росте риска.

## Как говорить про опыт честно

Формулировка:

> Прямого production-опыта именно с LATAM P2P rails у меня не было, поэтому я не буду делать вид, что запускал PIX/SPEI в проде. Но у меня есть близкий опыт financial-processing: статусы транзакций, комиссии/cashback, on-chain confirmations, очереди, webhook/event-flow, PostgreSQL/Redis и risk-state в Web3/lending. Поэтому основные риски мне понятны: idempotency, race conditions, ledger consistency, retries, audit trail и разделение бизнес-статусов от статусов доставки событий.

