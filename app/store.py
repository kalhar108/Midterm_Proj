"""Small transactional repository. All times are Unix seconds in UTC."""
import json
import sqlite3
import time
from contextlib import contextmanager
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS jobs (
 id INTEGER PRIMARY KEY, text TEXT NOT NULL, source TEXT NOT NULL,
 dedupe TEXT UNIQUE, status TEXT NOT NULL DEFAULT 'queued', attempts INTEGER DEFAULT 0,
 available REAL NOT NULL, created REAL NOT NULL, error TEXT, result TEXT);
CREATE TABLE IF NOT EXISTS memory (key TEXT PRIMARY KEY, value TEXT NOT NULL, updated REAL NOT NULL);
CREATE TABLE IF NOT EXISTS timers (
 id INTEGER PRIMARY KEY, text TEXT NOT NULL, due REAL NOT NULL, interval REAL,
 enabled INTEGER NOT NULL DEFAULT 1, created REAL NOT NULL);
CREATE TABLE IF NOT EXISTS actions (
 id INTEGER PRIMARY KEY, job_id INTEGER NOT NULL REFERENCES jobs(id), kind TEXT NOT NULL,
 payload TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'pending', created REAL NOT NULL,
 decided REAL, UNIQUE(job_id, kind));
CREATE TABLE IF NOT EXISTS outbox (
 id INTEGER PRIMARY KEY, action_id INTEGER NOT NULL UNIQUE REFERENCES actions(id),
 body TEXT NOT NULL, created REAL NOT NULL, acknowledged REAL);
CREATE TABLE IF NOT EXISTS artifacts (
 id INTEGER PRIMARY KEY, action_id INTEGER NOT NULL UNIQUE REFERENCES actions(id),
 name TEXT NOT NULL, content TEXT NOT NULL, created REAL NOT NULL);
CREATE TABLE IF NOT EXISTS audit (
 id INTEGER PRIMARY KEY, event TEXT NOT NULL, details TEXT NOT NULL, created REAL NOT NULL);
CREATE INDEX IF NOT EXISTS job_ready ON jobs(status, available);
CREATE INDEX IF NOT EXISTS timer_due ON timers(enabled, due);
"""

class Store:
    def __init__(self, path):
        self.path = str(path)
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        with self.connect() as db:
            db.executescript(SCHEMA)

    @contextmanager
    def connect(self):
        db = sqlite3.connect(self.path, timeout=15)
        db.row_factory = sqlite3.Row
        db.execute('PRAGMA journal_mode=WAL')
        db.execute('PRAGMA foreign_keys=ON')
        try:
            with db:
                yield db
        finally:
            db.close()

    @staticmethod
    def audit(db, event, details):
        db.execute('INSERT INTO audit(event,details,created) VALUES(?,?,?)',
                   (event, json.dumps(details), time.time()))

    def enqueue(self, text, source='web', dedupe=None):
        with self.connect() as db:
            db.execute('BEGIN IMMEDIATE')
            old = db.execute('SELECT * FROM jobs WHERE dedupe=?', (dedupe,)).fetchone()
            if old:
                if old['text'] != text:
                    raise ValueError('Idempotency key already used for different text')
                return old['id']
            now = time.time()
            job = db.execute('INSERT INTO jobs(text,source,dedupe,available,created) VALUES(?,?,?,?,?)',
                             (text, source, dedupe, now, now)).lastrowid
            self.audit(db, 'job.enqueued', {'job_id': job, 'source': source})
            return job

    def recover(self):
        with self.connect() as db:
            count = db.execute("UPDATE jobs SET status='queued',available=? WHERE status='running'",
                               (time.time(),)).rowcount
            self.audit(db, 'worker.started', {'recovered': count})

    def tick(self, now=None):
        now = time.time() if now is None else now
        with self.connect() as db:
            db.execute('BEGIN IMMEDIATE')
            for timer in db.execute('SELECT * FROM timers WHERE enabled=1 AND due<=?', (now,)).fetchall():
                key = f"timer:{timer['id']}:{timer['due']}"
                db.execute('INSERT OR IGNORE INTO jobs(text,source,dedupe,available,created) VALUES(?,?,?,?,?)',
                           (timer['text'], 'timer', key, now, now))
                if timer['interval']:
                    # Coalesce missed intervals into one event, retain the original cadence.
                    steps = int((now - timer['due']) // timer['interval']) + 1
                    db.execute('UPDATE timers SET due=? WHERE id=?',
                               (timer['due'] + steps * timer['interval'], timer['id']))
                else:
                    db.execute('UPDATE timers SET enabled=0 WHERE id=?', (timer['id'],))
                self.audit(db, 'timer.fired', {'timer_id': timer['id']})

    def claim(self):
        with self.connect() as db:
            db.execute('BEGIN IMMEDIATE')
            row = db.execute("SELECT * FROM jobs WHERE status='queued' AND available<=? ORDER BY id LIMIT 1",
                             (time.time(),)).fetchone()
            if not row:
                return None
            db.execute("UPDATE jobs SET status='running',attempts=attempts+1 WHERE id=?", (row['id'],))
            return dict(row) | {'attempts': row['attempts'] + 1}

    def fail(self, job, error):
        with self.connect() as db:
            state = 'failed' if job['attempts'] >= 3 else 'queued'
            db.execute('UPDATE jobs SET status=?,error=?,available=? WHERE id=?',
                       (state, error[:1000], time.time() + 2 ** job['attempts'], job['id']))
            self.audit(db, 'job.' + state, {'job_id': job['id'], 'error': error[:1000]})

    def finish(self, job, plan):
        with self.connect() as db:
            db.execute('BEGIN IMMEDIATE')
            for item in plan['memory']:
                db.execute('INSERT INTO memory VALUES(?,?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value,updated=excluded.updated',
                           (item['key'], item['value'], time.time()))
                self.audit(db, 'memory.saved', {'key': item['key']})
            for action in plan['actions']:
                db.execute('INSERT OR IGNORE INTO actions(job_id,kind,payload,created) VALUES(?,?,?,?)',
                           (job['id'], action['kind'], json.dumps(action['payload']), time.time()))
            db.execute("UPDATE jobs SET status='completed',result=?,error=NULL WHERE id=?",
                       (plan['reply'], job['id']))
            self.audit(db, 'job.completed', {'job_id': job['id']})

    def decide(self, action_id, approve):
        with self.connect() as db:
            db.execute('BEGIN IMMEDIATE')
            action = db.execute('SELECT * FROM actions WHERE id=?', (action_id,)).fetchone()
            if not action:
                raise KeyError(action_id)
            target = 'approved' if approve else 'denied'
            if action['status'] == target:
                return target
            if action['status'] != 'pending':
                raise ValueError('Decision is final; submit a new request')
            data = json.loads(action['payload'])
            if approve:
                if action['kind'] == 'notify':
                    db.execute('INSERT INTO outbox(action_id,body,created) VALUES(?,?,?)',
                               (action_id, data['body'], time.time()))
                elif action['kind'] == 'artifact':
                    db.execute('INSERT INTO artifacts(action_id,name,content,created) VALUES(?,?,?,?)',
                               (action_id, data['name'], data['content'], time.time()))
            db.execute('UPDATE actions SET status=?,decided=? WHERE id=?', (target, time.time(), action_id))
            self.audit(db, 'action.' + target, {'action_id': action_id, 'kind': action['kind']})
            return target

    def rows(self, table):
        if table not in {'jobs', 'memory', 'timers', 'actions', 'outbox', 'artifacts', 'audit'}:
            raise ValueError('Unknown table')
        with self.connect() as db:
            order = 'updated' if table == 'memory' else 'id'
            return [dict(r) for r in db.execute(f'SELECT * FROM {table} ORDER BY {order} DESC LIMIT 200')]
