"""Verify a shared opt-out while two real Runner instances still await tool completion."""
import asyncio,json,tempfile,sys
from pathlib import Path
from run import Activity,untouched,take
from engine import Session,Case,verify_source,NETWORK
from learning import D,need

class Held(Session):
    def __init__(self,*args):
        super().__init__(*args)
        self.enter=asyncio.Event()
        self.release=asyncio.Event()
    async def tool(self,ctx,k,n,value):
        y=await super().tool(ctx,k,n,value)
        # An artificial pause after the local computation and before the SDK tool-end callback.
        self.enter.set()
        await self.release.wait()
        return y

async def exercise():
    verify_source()
    with tempfile.TemporaryDirectory(prefix='sdk-concurrent-') as td:
        a=Activity(Path(td)/'active.sqlite')
        grant=a.permit('B')
        delayed=[Held(a.store,Case(80+j,'B',n),grant,a.tracker) for j,n in enumerate((6,8))]
        await asyncio.gather(*(s.pause() for s in delayed))
        for s in delayed:s.decide()
        jobs=[asyncio.create_task(s.resume()) for s in delayed]
        try:
            await asyncio.wait_for(asyncio.gather(*(s.enter.wait() for s in delayed)),timeout=10)
            mid=take(a.store,delayed)
            need(mid==dict(visible=2,verified=0,approved=2,starts=2,ends=0),'delayed state')
            # A third and fourth session finish while the original two calls remain pending.
            early=await a.batch([Case(1,'A',2),Case(2,'B',9)])
            need(early['snapshot']['rows']==2,'other decisions')
            before=await a.student()
            need(not any(j.done() for j in jobs),'barrier lost')
            clipped=a.withdraw('B')
            need(all(not s.h.live and not s.h.links for s in delayed),'sibling consent propagation')
            after=await a.student()
            need(not any(j.done() for j in jobs),'not concurrent')
            checkpoint=a.store.current()
        finally:
            for s in reversed(delayed):s.release.set()
            await asyncio.gather(*reversed(jobs))
        for s in delayed:s.h.seal()
        need(checkpoint==a.store.current(),'late callback changed withdrawn state')
        finished=take(a.store,delayed)
        need(finished['ends']==2 and finished['visible']==0,'late result filter')
        need(before['correct']==4 and after['correct']==2,'withdraw effect')
        fresh=Activity(Path(td)/'cold.sqlite')
        await fresh.batch([Case(1,'A',2)])
        need(fresh.cell.head==a.cell.head and fresh.cell.rows==a.cell.rows,'clean replay')
        need(untouched(a.path,a.tracker) and untouched(fresh.path,fresh.tracker),'privacy')
        need(not NETWORK,'network')
        return dict(held=mid,held_after_release=finished,unrelated_and_sibling_head=early['snapshot'],
                    student_before=before,withdrawn=clipped,student_after=after,
                    simultaneous_paused_runners=len(delayed),all_late_writes=0,
                    independent_clean_equal=True,network_events=dict(NETWORK))

async def main():
    first=await exercise()
    n=5 if sys.argv[1:]==['--record'] else 1
    for _ in range(n-1):need(first==await exercise(),'interleave regression')
    p=D/'INTERLEAVE.json'
    if n>1:p.write_text(json.dumps(first,sort_keys=True,indent=1)+'\n')
    else:need(first==json.loads(p.read_text()),'frozen replay drift')
    print('ok concurrent runs',n,first['held'],first['held_after_release'])

if __name__=='__main__':asyncio.run(main())
