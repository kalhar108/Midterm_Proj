# YouTube demonstration plan (8–10 minutes)

Record your screen and explain the implementation in your own words. Do not show `.env`, API credentials, or the token input value. Use a separate demo token if you publish footage. Complete a live Claude segment rather than presenting the deterministic offline fixture as AI.

## 0:00–0:45 — Introduce the problem

Suggested explanation: “This project is Pulse, an always-on personal agent harness. The model is one component. The server also needs an inbox, persistent timers, memory, permissions, and an outbox. I can close this browser and the server still processes work.”

Show the README feature mapping and dashboard. Identify whether this segment is running in demo or Claude mode.

## 0:45–1:45 — Inbox and memory

Submit `remember name=Kalhar`, then `remember preferred_language=Python`, then `recall`. Show the job ID, source, result, memory table, and audit events. Explain that the HTTP request returns after enqueueing and processing happens in the background.

## 1:45–2:45 — Persistent timer

Schedule `notify Review the final README` with a 10-second delay. Close the tab, wait more than 10 seconds, reopen and authenticate. Show the job's `timer` source and pending action. Explain why “scheduled” and “delivered” are distinct states.

## 2:45–3:45 — Permissions and outbox

Submit `notify This action should be denied`; deny it. Show that it never appears in Outbox. Approve the timer's message and show its outbox row. Acknowledge it. Explain that repeated approval cannot duplicate local delivery because of a unique action ID and an atomic transaction.

## 3:45–5:30 — Real coding SDK demonstration

Run Claude mode before this segment. Show the CLAUDE mode indicator. Submit:

“Create palindrome.py with is_palindrome that ignores punctuation, spaces, and case. Include five assertions under a main guard. Propose the complete file for approval. Do not execute it.”

Show the full generated proposal. Approve it, download it, and run it from your terminal. If the generated assertions fail, show the real result and ask for a corrected file; do not fabricate success. Explain that Claude uses the SDK, while the harness exclusively controls side effects. Code execution is deliberately a manual step outside the agent.

## 5:30–6:30 — Restart and durable state

Create a one-time timer with a 30-second delay. Stop the server (Ctrl+C or `docker compose stop pulse`), then start it again after the timer is due. Reconnect. Show preserved memory, jobs, actions, and the catch-up timer job. With Docker, use `docker compose start pulse` after a stop. Show that a denied action is still denied.

## 6:30–7:30 — Code walkthrough

Open these files at the relevant functions:
- `store.py`: `enqueue`, `tick`, `claim`, `finish`, `decide`.
- `worker.py`: timeout and bounded retry path.
- `agent.py`: provider interface, `tools=[]`, and plan validation.
- `main.py`: bearer authentication and lifecycle lock.

Explain why the model proposes an action and the owner approves it.

## 7:30–8:30 — Tests and limitations

Run `python -m unittest discover -s tests -v`. Briefly explain restart recovery, duplicate submission, and denial tests. Say that local delivery is transactionally idempotent, while a crash can repeat an SDK call. Mention single-worker scope, delayed timer polling during long calls, and local rather than email outbox delivery.

## 8:30–9:00 — Wrap up

Show the repository README and the submission checklist. Link the repository and any deployed site in the YouTube description. State what is implemented and what future changes would be needed for multiple users or external delivery.

## Recording checklist

- Readable font, visible cursor, clear audio, no secrets.
- Show all five required components plus a real coding SDK request.
- Demonstrate actual behavior rather than only slides.
- Upload as public or unlisted with instructor access.
- Test video and repository links in a signed-out browser.
- Put the real video URL in your README and submission page before submitting.
