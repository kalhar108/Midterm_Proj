# Submission checklist

The supplied assignment screenshot asks for an always-on harness with inbox, timers, memory, permissions, outbox, a coding SDK, all artifacts, and a detailed YouTube demonstration. The submission type is Website URL. The following is a coverage checklist, not an invented grading rubric.

## Included in the package

- [x] Complete backend and browser dashboard source
- [x] Durable inbox with idempotency support
- [x] One-time and recurring timers, cancellation, catch-up after downtime
- [x] Persistent memory with inspect/edit/delete
- [x] Permission review, approve and deny
- [x] Local persistent outbox and acknowledgments
- [x] Claude Agent SDK adapter and clearly labeled offline provider
- [x] Runnable artifact-generation workflow
- [x] Automated tests and CI configuration
- [x] Docker setup and deployment instructions
- [x] README, design report, API reference, video script

## Complete before submitting

- [ ] Run the project on your machine.
- [ ] Configure a real Claude key/model and verify a successful coding request.
- [ ] Run tests and retain your actual output.
- [ ] Understand the state transitions and security decisions well enough to explain them.
- [ ] Add your course section, student details, and any instructor-required attribution.
- [ ] Publish the source to a GitHub repository with `.env` and runtime data excluded.
- [ ] Record and upload your detailed YouTube video using DEMO_SCRIPT.md.
- [ ] Add the actual video URL to the top of your repository README.
- [ ] If a hosted agent is expected, deploy using a persistent volume and verify restart behavior.
- [ ] Provide instructor access without exposing an owner token publicly.
- [ ] Submit the repository/project website URL with links to artifacts and video.
- [ ] Verify every link outside your signed-in session.

## Suggested submission text

“Pulse is an always-on personal agent harness built with Python, FastAPI, SQLite, and the Claude Agent SDK. It includes a persistent inbox, one-time and recurring timers, memory, explicit approval/denial controls, and a durable local outbox. The repository includes the complete source, setup instructions, architecture, tests, and deployment configuration. The video demonstrates the workflow, real SDK code generation, permissions, and restart recovery.”

Append your real repository URL, YouTube URL, and optional hosted-app URL. Do not submit placeholder links.
