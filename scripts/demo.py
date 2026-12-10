"""Exercise a running server using the same endpoints as the dashboard."""
import json
import os
import time
import urllib.request
from pathlib import Path

root = Path(__file__).resolve().parents[1]
token = os.getenv('APP_TOKEN')
if not token and (root/'.env').exists():
    for line in (root/'.env').read_text().splitlines():
        if line.startswith('APP_TOKEN='):
            token = line.split('=',1)[1].strip().strip('"').strip("'")
base = os.getenv('PULSE_URL','http://127.0.0.1:8000')

def call(path, data=None):
    request=urllib.request.Request(base+'/api/'+path,
        data=json.dumps(data).encode() if data is not None else None,
        headers={'Authorization':'Bearer '+(token or ''),'Content-Type':'application/json'})
    with urllib.request.urlopen(request,timeout=10) as response:
        return json.load(response)

def wait_job(job_id):
    for _ in range(60):
        job=next(j for j in call('state')['jobs'] if j['id']==job_id)
        if job['status']=='completed':
            print(f"Job {job_id}: {job['result']}")
            return
        if job['status']=='failed':
            raise RuntimeError(job['error'])
        time.sleep(1)
    raise TimeoutError('Job did not finish')

for message in ['remember name=Kalhar','recall','notify Your agent is running','code greeting']:
    job_id=call('inbox',{'text':message})['id']
    wait_job(job_id)
    for action in call('state')['actions']:
        if action['job_id']==job_id and action['status']=='pending':
            print('Approving demonstration payload:',action['payload'])
            call(f"actions/{action['id']}/decision",{'decision':'approve'})
call('timers',{'text':'notify Timer fired successfully','delay_seconds':3})
print('Demo complete. Inspect the dashboard; the timer notification needs your approval.')
