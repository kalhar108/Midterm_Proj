# Verification record

## Executed successfully

- `python -m unittest discover -s tests -v`: **20 tests passed**. Full output: [test-output.txt](test-output.txt).
- `python -m compileall -q app scripts tests`: passed.
- `node --check app/static/app.js`: passed.
- Installed `claude-agent-sdk` 0.2.190 separately and imported the actual SDK symbols used by the adapter. Constructed `ClaudeAgentOptions` with `tools=[]`, `setting_sources=[]`, one turn and budget; verified `ResultMessage.is_error` exists.
- End-to-end HTTP smoke test against a real Uvicorn subprocess: `scripts/demo.py` successfully enqueued four tasks, saved/recalled memory, approved a local notification and a code artifact, and scheduled a timer.
- Claude adapter contract check using actual SDK message classes and a mocked provider response: passed; confirms proposal parsing, not a live model call.
- FastAPI real application lifecycle processing is covered by a test, in addition to direct worker tests.

Direct Python versions in the test environment: FastAPI 0.141.1, Uvicorn 0.52.1, HTTPX 0.28.1, Pydantic 2.13.4, Starlette 1.6.0. The installed Starlette emitted a non-failing HTTPX deprecation warning; all tests passed. `requirements-tested.txt` records exact direct versions; transitive packages are not fully locked.

## Not claimed as tested

- Live paid Claude request: no user API credentials were supplied. Interface compatibility is not proof of provider authentication or generation quality.
- Docker image build / public server deployment: not executed here.
- Browser automation / visual rendering: attempted, but the available Chromium launcher lacked its executable, and the browser download was blocked (HTTP 403). The JavaScript syntax and static routes passed checks. Complete the browser walkthrough locally.
- Windows-specific worker file locking: supplied but not exercised in the Linux test environment.
- YouTube recording/upload and public submission links: user steps, not completed artifacts.

## Manual acceptance checklist

1. Run the server, authenticate, and submit `remember name=Kalhar`; verify memory.
2. Submit `recall`; verify the saved value appears.
3. Schedule a timer, close the tab, reopen after it is due, and inspect its queued job.
4. Deny a notification; confirm it never appears in the outbox.
5. Approve another notification; confirm one outbox item and acknowledge it.
6. Generate, approve, and download an artifact.
7. Switch to Claude mode and successfully generate a new, non-demo coding artifact.
8. Restart the server and verify memory, jobs, pending decisions, and timers persist.
9. Inspect the dashboard at desktop and mobile widths.
10. Run tests on the machine used for the recording.
