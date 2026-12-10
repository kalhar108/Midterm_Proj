import asyncio
import logging
import time

log = logging.getLogger('pulse')

class Worker:
    def __init__(self, store, agent):
        self.store, self.agent = store, agent
        self.heartbeat = 0
        self.stopping = asyncio.Event()

    async def step(self):
        self.store.tick()
        job = self.store.claim()
        if not job:
            return False
        try:
            plan = await asyncio.wait_for(self.agent.plan(job['text'], self.store.rows('memory')), timeout=120)
            # Revalidate even injected/custom adapters before crossing the trust boundary.
            from .agent import validate
            self.store.finish(job, validate(plan))
        except asyncio.CancelledError:
            raise  # Startup recovery requeues this durable job.
        except Exception as error:
            log.exception('Job %s failed', job['id'])
            self.store.fail(job, str(error))
        return True

    async def run(self):
        while not self.stopping.is_set():
            self.heartbeat = time.time()
            try:
                await self.step()
            except Exception:
                log.exception('Worker iteration failed')
            try:
                await asyncio.wait_for(self.stopping.wait(), timeout=0.5)
            except asyncio.TimeoutError:
                pass
