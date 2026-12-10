# Deployment and operations

## Local or private server

Use `docker compose up --build -d`. The host binding is deliberately localhost-only. The single service includes HTTP handling and one background worker. Never use multiple replicas or Uvicorn workers against the same database. The OS lock rejects a duplicate worker.

## Public VM with HTTPS

1. Obtain a Linux VM with Docker/Compose, a domain, and HTTPS reverse proxy such as Caddy.
2. Copy the project to the VM. Create `.env` privately and use a fresh random owner token.
3. Start the existing Compose service. Keep port 8000 bound to `127.0.0.1` as supplied.
4. Point your domain DNS at the VM. Permit inbound 80/443 for HTTPS; do not open 8000 publicly.
5. Run Caddy on the host with a configuration equivalent to:

```caddyfile
agent.example.com {
    reverse_proxy 127.0.0.1:8000
}
```

Replace the example domain. If Caddy itself runs in Docker, loopback refers to that container; instead put it on the same Docker network and proxy to `pulse:8000`. Configure HTTPS using the reverse proxy's documentation for your host.

6. Visit the HTTPS dashboard and authenticate. Verify `/healthz`, a task, a timer, an approval, and a container restart.
7. Give the instructor the public project/repository URL and video. Send service credentials privately only if live owner access is required; an owner token permits changing data and approving actions.

This archive does not provision a VM, purchase a domain, publish a site, or invent a public URL.

## Health, logs, and backup

- `/healthz`: 200 if worker heartbeat is recent; 503 if startup/stale. It is liveness, not a promise that provider credentials work.
- `docker compose logs -f pulse`: startup and worker exception logs. Errors also appear in authenticated job/audit records.
- Named volume `pulse-data`: database durability across container recreation.
- Before upgrades, back up with SQLite's online backup API rather than copying only the `.db` file while WAL writes are active:

```bash
docker compose exec pulse python -c "import sqlite3; s=sqlite3.connect('/app/data/pulse.db'); d=sqlite3.connect('/app/data/backup.db'); s.backup(d); d.close(); s.close()"
```

Copy the resulting backup out of the volume to private durable storage using your Docker/host administration workflow. To restore, stop the service, replace its database from the backup, remove stale WAL/SHM companions while stopped, preserve the service user's ownership, and start it again. Backups contain personal memory and message contents.

## Operational limits

One owner, one process, one local disk. There is no horizontal autoscaling, migration framework beyond initial schema creation, encrypted-at-rest storage, or long-term retention job. A host without a persistent disk will lose data on replacement. Use secrets management, rate limiting, monitored storage, and explicit schema migrations before broader production use.
