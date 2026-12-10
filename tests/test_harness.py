import asyncio
import tempfile
import time
import unittest
from pathlib import Path
from fastapi.testclient import TestClient
from app.agent import DemoAgent, validate
from app.main import create_app
from app.store import Store
from app.worker import Worker

TOKEN = 'test-token-with-enough-characters'

class HarnessTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.path = Path(self.temp.name) / 'test.db'
        self.app = create_app(self.path, TOKEN, start_worker=False)
        self.store = self.app.state.store
        self.client = TestClient(self.app)
        self.client.headers['Authorization'] = 'Bearer ' + TOKEN

    def tearDown(self):
        self.client.close()
        self.temp.cleanup()

    def enqueue(self, text):
        r = self.client.post('/api/inbox', json={'text': text})
        self.assertEqual(r.status_code, 202)
        return r.json()['id']

    def step(self):
        asyncio.run(self.app.state.worker.step())

    def test_auth_required(self):
        self.assertEqual(TestClient(self.app).get('/api/state').status_code, 401)

    def test_weak_token_rejected(self):
        with self.assertRaises(RuntimeError):
            create_app(self.path, 'short')

    def test_inbox_idempotency(self):
        data = {'text': 'recall', 'idempotency_key': 'same'}
        a = self.client.post('/api/inbox', json=data).json()
        self.assertEqual(a, self.client.post('/api/inbox', json=data).json())
        data['text'] = 'different'
        self.assertEqual(self.client.post('/api/inbox', json=data).status_code, 409)
        self.assertEqual(len(self.store.rows('jobs')), 1)

    def test_blank_message(self):
        self.assertEqual(self.client.post('/api/inbox', json={'text':'   '}).status_code,422)

    def test_memory_persists_and_is_recalled(self):
        self.enqueue('remember name=Kalhar'); self.step()
        self.assertEqual(Store(self.path).rows('memory')[0]['value'], 'Kalhar')
        self.enqueue('recall'); self.step()
        self.assertIn('name = Kalhar', self.store.rows('jobs')[0]['result'])

    def test_memory_delete(self):
        self.client.put('/api/memory',json={'key':'name','value':'Kalhar'})
        self.assertEqual(self.client.delete('/api/memory/name').status_code,200)
        self.assertEqual(self.store.rows('memory'),[])

    def test_approval_gates_delivery_and_is_idempotent(self):
        self.enqueue('notify hello'); self.step()
        self.assertEqual(self.store.rows('outbox'), [])
        action = self.store.rows('actions')[0]['id']
        for _ in range(2):
            self.assertEqual(self.client.post(f'/api/actions/{action}/decision',json={'decision':'approve'}).status_code,200)
        self.assertEqual(len(self.store.rows('outbox')),1)
        self.assertEqual(self.store.rows('outbox')[0]['body'],'hello')

    def test_denial_is_final(self):
        self.enqueue('notify never deliver'); self.step()
        self.store.decide(1,False)
        self.assertEqual(self.store.rows('outbox'),[])
        self.assertEqual(self.client.post('/api/actions/1/decision',json={'decision':'approve'}).status_code,409)

    def test_artifact_requires_approval_and_downloads(self):
        self.enqueue('code greeting'); self.step()
        self.assertEqual(self.client.get('/api/artifacts/1').status_code,404)
        self.store.decide(1,True)
        response=self.client.get('/api/artifacts/1')
        self.assertEqual(response.status_code,200)
        self.assertIn('attachment',response.headers['content-disposition'])
        compile(response.text,'greeting.py','exec')

    def test_unknown_action_rejected(self):
        with self.assertRaises(ValueError):
            validate({'reply':'x','actions':[{'kind':'shell','payload':{'cmd':'ls'}}]})

    def test_path_traversal_rejected(self):
        for name in ['../a.py','/tmp/a.py','a.exe','a.py\r\nX:1']:
            with self.assertRaises(ValueError):
                validate({'reply':'x','actions':[{'kind':'artifact','payload':{'name':name,'content':'x'}}]})

    def test_one_shot_timer_fires_once(self):
        self.client.post('/api/timers',json={'text':'recall','delay_seconds':1})
        self.store.tick(time.time()+10); self.store.tick(time.time()+20)
        self.assertEqual(len(self.store.rows('jobs')),1)
        self.assertEqual(self.store.rows('timers')[0]['enabled'],0)

    def test_recurring_timer_coalesces_downtime(self):
        self.client.post('/api/timers',json={'text':'recall','delay_seconds':1,'interval_seconds':5})
        future=time.time()+100
        self.store.tick(future)
        self.assertEqual(len(self.store.rows('jobs')),1)
        self.assertGreater(self.store.rows('timers')[0]['due'],future)
        self.store.tick(future)
        self.assertEqual(len(self.store.rows('jobs')),1)

    def test_cancelled_timer_does_not_fire(self):
        self.client.post('/api/timers',json={'text':'recall','delay_seconds':1})
        self.client.delete('/api/timers/1')
        self.store.tick(time.time()+100)
        self.assertEqual(self.store.rows('jobs'),[])

    def test_invalid_timer_interval(self):
        self.assertEqual(self.client.post('/api/timers',json={'text':'recall','delay_seconds':1,'interval_seconds':0}).status_code,422)

    def test_running_job_recovers_after_restart(self):
        self.enqueue('recall'); self.store.claim()
        restarted=Store(self.path); restarted.recover()
        asyncio.run(Worker(restarted,DemoAgent()).step())
        self.assertEqual(restarted.rows('jobs')[0]['status'],'completed')

    def test_retry_backoff_and_dead_letter(self):
        class Failing:
            async def plan(self,text,memory):
                raise RuntimeError('simulated outage')
        worker=Worker(self.store,Failing())
        self.enqueue('recall')
        for attempt in range(3):
            with self.assertLogs('pulse',level='ERROR'):
                asyncio.run(worker.step())
            job=self.store.rows('jobs')[0]
            self.assertEqual(job['attempts'],attempt+1)
            self.assertGreater(job['available'],time.time())
            with self.store.connect() as db:
                db.execute('UPDATE jobs SET available=0')
        self.assertEqual(job['status'],'failed')
        self.assertEqual(self.client.post('/api/jobs/1/retry').status_code,200)
        self.step()
        self.assertEqual(self.store.rows('jobs')[0]['status'],'completed')

    def test_outbox_acknowledgment(self):
        self.enqueue('notify message'); self.step(); self.store.decide(1,True)
        self.assertEqual(self.client.post('/api/outbox/1/ack').status_code,200)
        self.assertIsNotNone(self.store.rows('outbox')[0]['acknowledged'])

    def test_security_headers_and_static_assets(self):
        r=self.client.get('/')
        self.assertEqual(r.status_code,200)
        self.assertIn("script-src 'self'",r.headers['content-security-policy'])
        self.assertEqual(self.client.get('/static/app.js').status_code,200)

    def test_live_lifespan_runs_worker(self):
        app=create_app(Path(self.temp.name)/'live.db',TOKEN)
        with TestClient(app) as client:
            client.headers['Authorization']='Bearer '+TOKEN
            client.post('/api/inbox',json={'text':'recall'})
            for _ in range(30):
                state=client.get('/api/state').json()
                if state['jobs'][0]['status']=='completed':
                    break
                time.sleep(0.1)
            self.assertEqual(state['jobs'][0]['status'],'completed')
            self.assertEqual(client.get('/healthz').status_code,200)

if __name__ == '__main__':
    unittest.main()
