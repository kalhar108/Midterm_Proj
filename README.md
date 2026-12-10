# Pulse — Always-on Personal Agent Harness

**CMPE 297 · End-to-end project**  
An inbox, durable timers, persistent memory, explicit permissions, and a local outbox around the Claude Agent SDK. Includes an offline demonstration provider, browser dashboard, REST API, tests, Docker deployment, and a video walkthrough guide.

## Video: https://youtu.be/Dl2dVNsV6F8?is=6e4XM-0mHevTatTQ

## Start here

1. Run the offline version below to verify the complete harness without credentials.
2. Switch to Claude mode and demonstrate a real SDK coding request before submission.
3. Follow [the demo script](docs/DEMO_SCRIPT.md), record your own YouTube walkthrough, and complete [the submission checklist](docs/SUBMISSION_CHECKLIST.md).

The screenshot specifies a **Website URL** submission with artifacts and a detailed YouTube demo. This ZIP supplies the code and written artifacts, not a published repository, hosted service, or recorded video. No grade is guaranteed; no detailed point-by-point instructor rubric was supplied.

## Features mapped to the assignment

| Assignment component | Implementation | Observable demonstration |
|---|---|---|
| Always-on server agent | FastAPI lifecycle worker; Docker restart policy; OS singleton lock | Close browser, let timer become due, reopen |
| Inbox | SQLite job queue, bearer-authenticated API, idempotency keys | Submit a task, inspect queued/running/completed state |
| Timers | Persistent one-time/recurring schedules, cancellation, downtime coalescing | Schedule `notify Review project` for 10 seconds |
| Memory | SQLite key-value memory, edit/delete API, injected into agent context | Remember a name, restart server, recall it |
| Permissions | Strictly validated action proposals; human approve/deny | Deny one message and approve another |
| Outbox | Durable local delivery with acknowledgment | Approved message appears once; acknowledge it |
| Coding SDK | `ClaudeAgent` uses `claude_agent_sdk.query` | Generate a complete Python file, review, approve, download |
| All artifacts and demo | README, design report, API guide, tests, recording script | Link repository and YouTube video in submission |

## Quick start: Python (Windows, macOS, Linux)

Requires **Python 3.12+**. Open a terminal in the extracted `pulse` directory.

```bash
python -m venv .venv
```

Activate the environment:

```bash
# macOS / Linux
source .venv/bin/activate
# Windows PowerShell (use this instead)
.venv\Scripts\Activate.ps1
```

Install the no-key demonstration dependencies:

```bash
python -m pip install -r requirements-demo.txt
python -c "from pathlib import Path; import secrets; Path('.env').write_text('APP_TOKEN='+secrets.token_urlsafe(32)+'\nAGENT_MODE=demo\n')"
python scripts/run.py
```

The setup command creates a new `.env`; run it only once so you do not overwrite existing configuration. Open **http://127.0.0.1:8000**, copy the `APP_TOKEN` value from `.env` into the dashboard, and click **Connect**. The token stays in browser memory and is cleared on reload. Keep the terminal open; the agent runs independently of the browser.

Try these inbox messages one at a time:

```text
remember name=Kalhar
remember preferred_language=Python
recall
notify Review my agent harness before submission
code greeting
```

Approve the notification and file in **Permissions**. Download `greeting.py` under **Outbox → Approved artifacts**, then run the downloaded file with Python. In demo mode `code ...` always returns a fixed greeting example; it is not an LLM and does not interpret arbitrary coding requests.

Optional automated demo, in a second activated terminal:

```bash
python scripts/demo.py
```

This script submits four demo tasks and approves **only the actions created by those tasks**. It also schedules a timer whose proposal remains pending for manual review. Normal dashboard/API operation never auto-approves actions.

## Use the real Claude Agent SDK

```bash
python -m pip install -r requirements.txt
```

Edit `.env` (keep your existing random `APP_TOKEN`):

```dotenv
APP_TOKEN=your-existing-random-token
AGENT_MODE=claude
ANTHROPIC_API_KEY=your-anthropic-api-key
CLAUDE_MODEL=claude-sonnet-4-5
DB_PATH=data/pulse.db
```

Use an enabled model identifier for your Anthropic account if the default is unavailable. Restart `python scripts/run.py`. The dashboard must display **CLAUDE · live SDK**.

Example coding request:

> Create palindrome.py with an is_palindrome function that ignores spaces, punctuation, and case. Include five assertions under a main guard. Propose the complete file for approval. Do not execute it.

Review the full proposed code, approve it, download it, and run `python palindrome.py` yourself. Claude uses the actual coding SDK to generate the proposal. The SDK has **no executable tools** (`tools=[]`); the harness alone controls side effects. This is a deliberate minimal coding assistant, not an unrestricted autonomous terminal agent.

The integration uses one model turn and a $0.25 SDK budget per attempt, with a 120-second harness timeout. A job may have up to three attempts; provider billing may include retried attempts. No API key is bundled. Authentication, billing, model availability, and provider network access must be verified on your machine. Failed live calls remain visible and are never silently replaced by demo output.

## Docker: persistent server deployment

With Docker Engine/Desktop and Compose installed, create `.env` as above, then:

```bash
docker compose up --build -d
docker compose logs -f pulse
```

Open http://127.0.0.1:8000. SQLite lives in the named `pulse-data` volume. Docker runs as a non-root user, restarts the service after process failures, and checks `/healthz`.

```bash
docker compose restart pulse
docker compose down
```

`down` preserves data. **Do not use `down -v` unless you intend to erase the database.** Docker restart policies require the Docker daemon to be running. For a public VM, use the reverse-proxy procedure in [deployment](docs/DEPLOYMENT.md); do not expose the token-protected app over plain HTTP.

## Architecture

```mermaid
flowchart TD
    UI[Browser or API] --> Inbox[Durable inbox]
    Timers[Persistent timers] --> Inbox
    Inbox --> Worker[Background worker]
    Memory[SQLite memory] --> Worker
    Worker --> SDK[Demo or Claude SDK]
    SDK --> Validate[Validate plan]
    Validate --> Memory
    Validate --> Approval[Pending actions]
    Owner[Owner decision] --> Approval
    Approval -->|Approve| Delivery[Outbox or artifact]
    Approval -->|Deny| Denied[Terminal denial]
```

All state-changing harness operations use SQLite transactions. See [the design report](docs/DESIGN.md) for schema, state transitions, failures, security boundaries, and tradeoffs.

## Repository map

```text
app/main.py           FastAPI endpoints, auth, lifecycle, singleton worker lock
app/store.py          SQLite schema and atomic state transitions
app/worker.py         Timer polling, job processing, timeout and retry handling
app/agent.py          Demo provider, Claude SDK adapter, strict plan validation
app/static/           Responsive dashboard (HTML, CSS, JavaScript)
tests/                Behavioral unit/integration tests
scripts/run.py        Cross-platform local launcher
scripts/demo.py       HTTP demonstration of a running server
docs/                 Design, API, deployment, video script, submission checklist
Dockerfile            Non-root server image
compose.yaml          Persistent volume and restart policy
.github/workflows/    Automated CI test run
```

## Tests and verification

```bash
python -m unittest discover -s tests -v
```

No API key is needed. Tests cover authentication, input validation, deduplication, memory persistence, approvals/denials, artifact gating, timer scheduling/cancellation/coalescing, restart recovery, retries/dead letters, acknowledgment, static assets, and a real application lifecycle.

See [TEST_RESULTS.md](docs/TEST_RESULTS.md) for actual recorded verification and explicit untested areas. The package includes broad dependency bounds plus a tested-version record; it does not claim a fully locked transitive dependency graph.

## API examples

All `/api/*` endpoints require `Authorization: Bearer YOUR_APP_TOKEN`.

```bash
curl -X POST http://127.0.0.1:8000/api/inbox \
  -H 'Authorization: Bearer YOUR_APP_TOKEN' \
  -H 'Content-Type: application/json' \
  -d '{"text":"notify Project review is due","idempotency_key":"review-001"}'

curl http://127.0.0.1:8000/api/state \
  -H 'Authorization: Bearer YOUR_APP_TOKEN'
```

See [API.md](docs/API.md) for every route. OpenAPI documentation is available at `/docs` (its interactive assets need internet and may be blocked by the strict dashboard CSP); `/openapi.json` is the authoritative machine-readable specification.

## Troubleshooting

| Symptom | Resolution |
|---|---|
| APP_TOKEN error | Create `.env` with a random token of at least 16 characters; launch using `scripts/run.py` |
| Unauthorized | Paste only the value, not `APP_TOKEN=`; reconnect after restarting with a new token |
| Another worker owns database | Stop the previous process; use exactly one Uvicorn worker |
| No arbitrary code in demo mode | Set `AGENT_MODE=claude`, install SDK requirements, configure an API key, restart |
| Claude jobs fail | Inspect the job error; verify model access, account billing, credentials and network |
| Timer appears late | Jobs are processed sequentially; a live SDK call can delay timer polling up to the 120-second timeout |
| Artifact missing | It must be approved; denied actions are final |
| Browser reload asks for token | Intentional: no token is stored in localStorage or cookies |
| Old rows are not visible | Dashboard shows the most recent 200 rows per table; database retains full history |

## Attribution

Original implementation for the supplied assignment. Conceptual assignment references:
- https://github.com/avbiswas/neural-agent
- https://youtu.be/qk2WqjDtAEM

Those two reference pages could not be retrieved during preparation, so this project does not claim to reproduce their implementation or video contents. SDK integration was checked against the official [Claude Agent SDK Python repository](https://github.com/anthropics/claude-agent-sdk-python). No source code from the assignment reference repository was copied.
