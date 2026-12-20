"""Controlled shared-service tests. One producer, five followers, one admissible target at most."""
from hosts import *
from world import HOSTS
from tempfile import TemporaryDirectory

async def group(root,label,leader='O',fail=False,revoke=None,cancel=False,distort=False):
    folder=root/label
    folder.mkdir()
    h=[leader]+(['L','O','L','O','L'] if leader=='O' else ['O','L','O','L','O'])
    service=Service(count=len(h),fail=fail,hold=True)
    chosen='alpha'
    sessions=[]
    for j,k in enumerate(h):
        src=Source(folder,k,str(j),True)
        o=Observation(k,str(j),3,step(3,chosen),lambda s,t:chosen,src,service,
                      distort=distort and j==0)
        sessions.append(o)
    tasks=[asyncio.create_task(submit(sessions[0]))]
    await asyncio.wait_for(service.first.wait(),10)
    tasks.extend(asyncio.create_task(submit(o)) for o in sessions[1:])
    await asyncio.wait_for(service.ready.wait(),10)
    need(len(service.queue)==6 and service.queue[0]==sessions[0].rid,'leader ordering')
    need(not any(t.done() for t in tasks),'waiting group')
    if revoke is not None:sessions[revoke].source.withdraw()
    if cancel:
        index=h.index('O',1)
        tasks[index].cancel()
        try:await tasks[index]
        except asyncio.CancelledError:pass
        else:raise AssertionError('waiter did not cancel')
        sessions[index].source.withdraw()
        need(not service.task.done(),'shared work cancelled')
    service.gate.set()
    results=await asyncio.gather(*tasks,return_exceptions=True)
    for r in results:
        if cancel and isinstance(r,asyncio.CancelledError):continue
        if isinstance(r,BaseException):raise r
    need(service.executions==1,'multiple underlying calls')
    rows=[r for o in sessions for r in o.source.store.current().rows]
    n=sum(r.verified for r in rows)
    expected=int(not (fail or revoke==0 or distort))
    need(n==expected and service.certified==(sessions[0].rid if expected else None),'authority')
    need(not any(o.accepted for o in sessions[1:]),'waiter credit')
    by={}
    for host in HOSTS:
        part=[o for o in sessions if o.host==host]
        by[host]=dict(requests=len(part),completed=sum(o.events['returned'] for o in part),
                      failures=sum(o.events['failed'] for o in part),credited=sum(o.accepted for o in part))
    if fail:need(sum(z['failures'] for z in by.values())==len(h),'propagate failure')
    return dict(producer=leader,physical=service.executions,remaining_proposals=len(rows),
                credited=n,cancelled=int(cancel),by_host=by)

async def exercise():
    verify_source()
    with TemporaryDirectory(prefix='coalesced-') as d:
        root=Path(d)
        evidence={}
        for tag,kw in [('both_fail',dict(fail=True)),('retry_new_attempt',{}),('L_first',dict(leader='L')),
                ('producer_withdrawn',dict(revoke=0)),('follower_withdrawn',dict(revoke=1)),
                ('follower_cancelled',dict(cancel=True)),('producer_misreport',dict(distort=True))]:
            evidence[tag]=await group(root,tag,**kw)
        for host in HOSTS:
            for mode in ('no_consent','rejected','wrong_target'):
                src=Source(root,host,mode,mode!='no_consent')
                prev=src.store.current()
                o=Observation(host,mode,3,step(3,'beta' if mode=='wrong_target' else 'alpha'),
                         lambda s,t:'alpha',src,approve=mode!='rejected')
                await submit(o)
                view=src.store.current()
                need(not any(r.verified for r in view.rows),'forbidden credit')
                if mode=='no_consent':need(prev==view,'no consent writing')
                if mode=='rejected':need(o.service.executions==0,'tool refusal')
                evidence[host+'_'+mode]=dict(events=o.seq,proposals=len(view.rows),credited=0)
        need(not NETWORK,'offline')
        return evidence

if __name__=='__main__':
    z=asyncio.run(exercise())
    if sys.argv[1:]==['--record']:
        (D/'WAITERS.json').write_text(json.dumps(z,indent=1,sort_keys=True)+'\n')
    else:need(z==json.loads((D/'WAITERS.json').read_text()),'waiter replay')
    print('ok',[(k,v['credited']) for k,v in z.items()])
