# Design report: Pulse

## Problem and scope

A normal chat program stops doing useful work when the request ends. Pulse separates incoming work, durable state, agent reasoning, human authorization, and delivery. Its process can accept requests continuously and enqueue scheduled work even with no browser connected. The owner uses a dashboard to inspect and control it.

This is a minimal single-owner service. It demonstrates the five required harness components around an interchangeable coding SDK, without requiring email accounts, a queue server, or a vector database.

## Data model

| Table | Purpose | Important invariant |
|---|---|---|
| jobs | Inbox and execution history | Unique optional dedupe key; at most one claim at a time |
| timers | One-shot and repeating schedules | Firing and next due time commit together |
| memory | Explicit persistent preferences/facts | Unique key; current value replaces earlier value |
| actions | Immutable proposed action payload | Only pending may transition to approved or denied |
| outbox | Locally delivered messages | Unique action_id prevents duplicate delivery |
| artifacts | Approved code/text files | Unique action_id; content stored in DB, never executed |
| audit | Recorded state transitions | Application appends events with UTC timestamps |

SQLite WAL permits concurrent reads while a transaction writes. Connections enable foreign keys and a 15-second busy timeout. Parameterized queries protect user data; table identifiers come only from an internal allowlist.

## Job lifecycle

`queued → running → completed`, or `running → queued` on a retryable failure, then `running → failed` after the third failure. Manual retry of failed work resets the attempt counter. Backoff delays are 2 and 4 seconds before the second and third attempts; the final failed record retains a future availability value but is not claimable. The worker imposes a 120-second per-attempt timeout.

A process-wide OS file lock prevents two service workers from using the same database concurrently. The lock is released by the OS even after a crash. Startup requeues unfinished running jobs. SQLite commits either the complete plan (memory, action proposals, job result, audit) or none of it.

The SDK call itself is outside the transaction. A crash after the provider responds but before commit can repeat a paid model call. This is at-least-once reasoning, with unique/transactional **local delivery** per approved action. It is not exactly-once provider execution.

## Timers

All due times are UTC epoch seconds. Every worker iteration scans enabled due timers, creates inbox jobs, and advances or disables timers in one immediate transaction. A timer firing has an internal idempotency key derived from its ID and scheduled due time. Recurring timers that missed many occurrences during downtime generate one catch-up job, then advance to the next future occurrence on the original cadence. This avoids an unbounded notification storm.

The worker is sequential. A long-running SDK call delays timer polling; due jobs fire on the next iteration rather than being discarded. Production systems needing tight timer latency should separate scheduling and execution into independently supervised workers with leases.

## Memory

User-requested facts are stored as key/value pairs, and up to 200 recent entries are passed to every agent request. The owner can create, overwrite, inspect, or forget entries. There is no hidden vector database or implied semantic recall. In demo mode only `remember key=value` writes memory. In Claude mode a system instruction restricts automatic memory writes to explicit user requests; this is a model behavior instruction, not a cryptographic guarantee. Memory can also be managed directly through authenticated API operations.

## Permission boundary

The provider returns structured data with a reply, optional memory updates, and zero or one `notify` and `artifact` action each. Validation rejects unknown actions, repeated kinds, oversized content, unsafe filenames, and malformed structures. The Claude SDK has an empty toolset and does not inherit project/user settings. The model therefore cannot run a shell, modify host files, or send a message directly.

Every notification/artifact proposal is stored pending. An authenticated owner reviews the exact content and makes a final decision. Approval inserts delivery and changes the decision in a single transaction. Denial never inserts delivery. Repeating an identical decision is idempotent; reversing a decision returns HTTP 409.

Artifacts are stored as text in SQLite and downloaded as attachments. Even HTML is served as application/octet-stream. Content is never rendered as executable markup in the dashboard. DOM content uses textContent, not innerHTML. Downloading code does not mean the code is safe to execute; the owner reviews and runs it separately.

## Outbox semantics

The outbox itself is the delivery channel: delivery means “visible to the owner in the authenticated dashboard/API,” not “email sent.” Acknowledgment records that a message was read. No SMTP, Slack, or third-party connector is implicitly invoked. For future external channels, add a dispatcher with remote idempotency and retry handling; a local database transaction cannot make a remote send exactly once by itself.

## Security and limitations

- Bearer token required for data operations; constant-time comparison. One shared owner role, no multi-user authorization.
- API secrets remain in `.env` or runtime environment; the ZIP has no credentials. HTTPS required outside localhost.
- CSP, frame denial, no-sniff, and no-store headers; frontend renders untrusted text safely.
- No CORS allowance. Browsers do not automatically attach the bearer token, limiting conventional cookie-based CSRF.
- Bound input sizes, agent timeout, bounded attempts, one-turn provider configuration, and provider budget.
- SQLite and audit history are not encrypted or tamper-proof against an administrator. Protect the volume and backups.
- No automatic data retention or request rate limiter. Keep access restricted; add proxy rate limiting for public deployments.
- No shell execution, external messaging, code execution sandbox, calendar integration, vector search, or horizontal scaling.
- The dashboard returns up to 200 rows per table. Large deployments need pagination, context retrieval, and retention.

## Why this design

SQLite provides durable coordination with low operational cost. A shared provider interface makes an offline deterministic test possible without hiding live API failures. A local outbox makes permission semantics observable without third-party credentials. Storing proposed files in the database removes host-path writes from the model's authority. These choices prioritize a clear, demonstrable harness over a large integration surface.
