import asyncio
import contextlib
import hmac
import os
import time
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Literal
from fastapi import FastAPI, HTTPException, Depends, Header
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from .agent import DemoAgent, ClaudeAgent
from .store import Store
from .worker import Worker

ROOT = Path(__file__).parent

class Message(BaseModel):
    text: str = Field(min_length=1, max_length=10000)
    idempotency_key: str | None = Field(default=None, max_length=120)

class Timer(BaseModel):
    text: str = Field(min_length=1, max_length=10000)
    delay_seconds: int = Field(ge=1, le=31536000)
    interval_seconds: int | None = Field(default=None, ge=5, le=31536000)

class Decision(BaseModel):
    decision: Literal['approve', 'deny']

class Memory(BaseModel):
    key: str = Field(min_length=1, max_length=80)
    value: str = Field(max_length=4000)


def create_app(db_path=None, token=None, agent=None, start_worker=True):
    secret = token or os.getenv('APP_TOKEN', '')
    if len(secret) < 16:
        raise RuntimeError('Set APP_TOKEN to a random string of at least 16 characters')
    mode = os.getenv('AGENT_MODE', 'demo')
    if mode not in {'demo', 'claude'}:
        raise RuntimeError('AGENT_MODE must be demo or claude')
    store = Store(db_path or os.getenv('DB_PATH', 'data/pulse.db'))
    worker = Worker(store, agent or (ClaudeAgent() if mode == 'claude' else DemoAgent()))

    @asynccontextmanager
    async def lifespan(app):
        # OS lock is released even after SIGKILL; prevent accidental double workers.
        lock = None
        task = None
        if start_worker:
            lock = open(store.path + '.lock', 'a+b')
            try:
                if os.name == 'nt':
                    import msvcrt
                    lock.seek(0); lock.write(b'0'); lock.flush(); lock.seek(0)
                    msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
                else:
                    import fcntl
                    fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except OSError:
                lock.close()
                raise RuntimeError('Another worker owns this database. Use --workers 1.')
            store.recover()
            task = asyncio.create_task(worker.run())
        try:
            yield
        finally:
            if task:
                worker.stopping.set()
                task.cancel()
                with contextlib.suppress(asyncio.CancelledError):
                    await task
            if lock:
                lock.close()

    app = FastAPI(title='Pulse — Always-on Agent Harness', version='1.0.0', lifespan=lifespan)
    app.state.store, app.state.worker = store, worker

    async def auth(authorization: str = Header(default='')):
        if not hmac.compare_digest(authorization, 'Bearer ' + secret):
            raise HTTPException(401, 'Invalid bearer token')

    secure = [Depends(auth)]

    @app.middleware('http')
    async def security_headers(request, call_next):
        response = await call_next(request)
        response.headers['X-Content-Type-Options'] = 'nosniff'
        response.headers['X-Frame-Options'] = 'DENY'
        response.headers['Content-Security-Policy'] = "default-src 'self'; script-src 'self'; style-src 'self'; object-src 'none'; frame-ancestors 'none'"
        response.headers['Cache-Control'] = 'no-store'
        return response

    @app.get('/')
    def home():
        return FileResponse(ROOT / 'static/index.html')

    @app.get('/healthz')
    def health():
        alive = not start_worker or (worker.heartbeat > 0 and time.time() - worker.heartbeat < 150)
        return Response(content='{"status":"' + ('ok' if alive else 'starting') + '"}',
                        status_code=200 if alive else 503, media_type='application/json')

    @app.get('/api/state', dependencies=secure)
    def state():
        return {'mode': mode, 'heartbeat': worker.heartbeat,
                **{table: store.rows(table) for table in ('jobs', 'timers', 'memory', 'actions', 'outbox', 'artifacts', 'audit')}}

    @app.post('/api/inbox', dependencies=secure, status_code=202)
    def inbox(message: Message):
        if not message.text.strip():
            raise HTTPException(422, 'Message cannot be blank')
        try:
            return {'id': store.enqueue(message.text.strip(), dedupe=message.idempotency_key)}
        except ValueError as error:
            raise HTTPException(409, str(error))

    @app.post('/api/timers', dependencies=secure, status_code=201)
    def timer(item: Timer):
        with store.connect() as db:
            row = db.execute('INSERT INTO timers(text,due,interval,created) VALUES(?,?,?,?)',
                             (item.text, time.time() + item.delay_seconds, item.interval_seconds, time.time()))
            store.audit(db, 'timer.created', {'timer_id': row.lastrowid})
            return {'id': row.lastrowid}

    @app.delete('/api/timers/{timer_id}', dependencies=secure)
    def cancel_timer(timer_id: int):
        with store.connect() as db:
            if not db.execute('UPDATE timers SET enabled=0 WHERE id=?', (timer_id,)).rowcount:
                raise HTTPException(404, 'Timer not found')
            store.audit(db, 'timer.cancelled', {'timer_id': timer_id})
        return {'cancelled': timer_id}

    @app.put('/api/memory', dependencies=secure)
    def save_memory(item: Memory):
        with store.connect() as db:
            db.execute('INSERT INTO memory VALUES(?,?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value,updated=excluded.updated',
                       (item.key, item.value, time.time()))
            store.audit(db, 'memory.saved', {'key': item.key})
        return {'saved': item.key}

    @app.delete('/api/memory/{key}', dependencies=secure)
    def delete_memory(key: str):
        with store.connect() as db:
            if not db.execute('DELETE FROM memory WHERE key=?', (key,)).rowcount:
                raise HTTPException(404, 'Memory not found')
            store.audit(db, 'memory.deleted', {'key': key})
        return {'deleted': key}

    @app.post('/api/actions/{action_id}/decision', dependencies=secure)
    def decide(action_id: int, item: Decision):
        try:
            return {'status': store.decide(action_id, item.decision == 'approve')}
        except KeyError:
            raise HTTPException(404, 'Action not found')
        except ValueError as error:
            raise HTTPException(409, str(error))

    @app.post('/api/outbox/{outbox_id}/ack', dependencies=secure)
    def acknowledge(outbox_id: int):
        with store.connect() as db:
            if not db.execute('UPDATE outbox SET acknowledged=COALESCE(acknowledged,?) WHERE id=?',
                              (time.time(), outbox_id)).rowcount:
                raise HTTPException(404, 'Message not found')
            store.audit(db, 'outbox.acknowledged', {'outbox_id': outbox_id})
        return {'acknowledged': outbox_id}

    @app.get('/api/artifacts/{artifact_id}', dependencies=secure)
    def artifact(artifact_id: int):
        with store.connect() as db:
            row = db.execute('SELECT * FROM artifacts WHERE id=?', (artifact_id,)).fetchone()
        if not row:
            raise HTTPException(404, 'Artifact not found')
        return Response(row['content'], media_type='application/octet-stream',
                        headers={'Content-Disposition': f'attachment; filename="{row["name"]}"'})

    @app.post('/api/jobs/{job_id}/retry', dependencies=secure)
    def retry(job_id: int):
        with store.connect() as db:
            if not db.execute("UPDATE jobs SET status='queued',attempts=0,available=?,error=NULL WHERE id=? AND status='failed'",
                              (time.time(), job_id)).rowcount:
                raise HTTPException(409, 'Only failed jobs can be retried')
            store.audit(db, 'job.retried', {'job_id': job_id})
        return {'queued': job_id}

    app.mount('/static', StaticFiles(directory=ROOT / 'static'), name='static')
    return app
