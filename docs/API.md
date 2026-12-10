# REST API

Base: `http://127.0.0.1:8000`. Send `Authorization: Bearer <APP_TOKEN>` on every `/api/` call and `Content-Type: application/json` on JSON requests. The owner token has full permission to approve and manage state.

| Method | Route | Body / behavior |
|---|---|---|
| GET | `/` | Public static dashboard shell, no private data |
| GET | `/healthz` | Public liveness, 200 healthy or 503 starting/stale |
| GET | `/api/state` | Latest 200 rows of each table, mode and worker heartbeat |
| POST | `/api/inbox` | `{"text":"recall","idempotency_key":"optional-unique-key"}` → 202 with job ID |
| POST | `/api/timers` | `{"text":"notify hello","delay_seconds":10,"interval_seconds":60}` → 201; omit interval for one-shot |
| DELETE | `/api/timers/{id}` | Disable future firings; does not cancel an already queued job |
| PUT | `/api/memory` | `{"key":"name","value":"Kalhar"}` → upsert |
| DELETE | `/api/memory/{key}` | Forget a fact; URL-encode the key |
| POST | `/api/actions/{id}/decision` | `{"decision":"approve"}` or `{"decision":"deny"}` |
| POST | `/api/outbox/{id}/ack` | Mark delivered message acknowledged; no body |
| GET | `/api/artifacts/{id}` | Download approved artifact; no pre-approval download |
| POST | `/api/jobs/{id}/retry` | Requeue a failed job; no body |

Errors: 401 invalid/missing token; 404 unknown resource; 409 conflicting idempotency key, reversed decision, or retry of non-failed job; 422 invalid input. Reusing the same inbox idempotency key and identical normalized text returns the original ID. Keys are retained as long as job records remain.

State contains serialized `actions.payload` and `audit.details` JSON strings. Parse these fields if using an API client. Unix timestamps are UTC seconds. `outbox.acknowledged` is null until read. `artifacts.content` is present in the owner state response as well as the download endpoint.

## Example permission flow

1. POST inbox `{"text":"notify Check your demo"}`.
2. Poll `/api/state` until the job completes.
3. Read the matching action's exact payload and ID.
4. POST `{"decision":"approve"}` to that action's decision route.
5. GET state and find the corresponding outbox row.
6. POST its acknowledgment route.

A completed job means planning has finished. It does not mean its proposed actions have been approved or delivered.
