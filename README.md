# Payment Processing Service

Сервис обработки платежей через внешнего провайдера.

## Запуск

```bash
docker compose up --build
```

Сервис будет доступен на `http://localhost:8080`.

## API Endpoints

| Метод | Маршрут | Описание |
|-------|---------|----------|
| `GET` | `/health` | Проверка готовности |
| `POST` | `/operations` | Создание операции |
| `POST` | `/operations/{id}/submit` | Отправка на обработку |
| `POST` | `/receipts` | Приём callback-квитанции |
| `GET` | `/operations/{id}` | Получить статус операции |
| `GET` | `/operations/{id}/events` | История переходов |

## Тестовый сценарий

### 1. Создание операции

```bash
curl -X POST http://localhost:8080/operations \
  -H "Content-Type: application/json" \
  -d '{
    "operationId": "test-001",
    "amount": "1000.00",
    "currency": "RUB",
    "description": "Тестовый платёж"
  }'
```

Ответ (201):
```json
{
  "operationId": "test-001",
  "amount": "1000.00",
  "currency": "RUB",
  "description": "Тестовый платёж",
  "status": "CREATED",
  "providerPaymentId": null
}
```

### 2. Отправка на обработку

```bash
curl -X POST http://localhost:8080/operations/test-001/submit
```

Ответ (202):
```json
{
  "operationId": "test-001",
  "amount": "1000.00",
  "currency": "RUB",
  "description": "Тестовый платёж",
  "status": "PROCESSING",
  "providerPaymentId": null
}
```

### 3. Проверка статуса

```bash
curl http://localhost:8080/operations/test-001
```

### 4. Проверка истории

```bash
curl http://localhost:8080/operations/test-001/events
```

### 5. Повторная отправка (идемпотентность)

```bash
curl -X POST http://localhost:8080/operations/test-001/submit
```

Ответ (200) - текущее состояние без создания нового намерения.

## Обработка квитанций

Квитанции приходят автоматически от симулятора провайдера. Формат:

```json
{
  "providerPaymentId": "uuid",
  "operationId": "test-001",
  "result": "COMPLETED",
  "message": "Payment completed",
  "occurredAt": "2026-07-15T12:00:00Z"
}
```

## Проверка восстановления после перезапуска

1. Создайте операцию и отправьте на обработку
2. Остановите сервис: `docker compose stop candidate-service`
3. Запустите снова: `docker compose start candidate-service`
4. Проверьте, что операция продолжает обрабатываться

## Проверка идемпотентности

```bash
# Создание дубликата
curl -X POST http://localhost:8080/operations \
  -H "Content-Type: application/json" \
  -d '{
    "operationId": "test-001",
    "amount": "1000.00",
    "currency": "RUB"
  }'
# Ответ: 409 Conflict
```

## Архитектура

- **Python 3.14** - последняя версия Python
- **FastAPI** - асинхронный веб-фреймворк
- **SQLite** - постоянное хранилище с WAL-режимом
- **httpx** - асинхронный HTTP-клиент с retry-логикой
- **Фоновые задачи** - обработка вызовов провайдера

### Ключевые принципы

1. **Идемпотентность**: `Idempotency-Key` для вызовов провайдера
2. **Атомарность**: переходы состояний в одной транзакции
3. **Восстановление**: автоматический поиск незавершённых операций при старте
4. **Устойчивость**: retry с exponential backoff и jitter
