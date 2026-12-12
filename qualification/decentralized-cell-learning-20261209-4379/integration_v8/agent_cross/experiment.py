"""One-step supervision on separate hosts. Compose opaque transitions on held-out goals."""
from hosts import *
from world import HOSTS,task_set,specialist,rule,expand,distance,coords
from tempfile import TemporaryDirectory
from time import perf_counter_ns
from collections import Counter
import gc
need(sha256((D/'PLAN.json').read_bytes()).hexdigest()=='d9b638ba1aae291e5f534d034ae94c619df7ccbef3cfade43a5a8018228e5327','plan')
need(sha256((D/'requirements.txt').read_bytes()).hexdigest()=='85f0abe6a201a2914fdfbbea34f4b172860f8a3e988180dfff54f767bcf071a2','packages')

async def collect(root,h,name):
    src=Source(root,h,name,True)
    roles=OPS[:2] if h=='O' else OPS[2:]
    counters=Counter()
    raw=[]
    for s in range(N):
        for j,k in enumerate(roles):
            y=step(s,k)
            o=Observation(h,name+'-'+str(2*s+j),s,y,lambda x,t:specialist(h,x,t),src)
            await submit(o)
            need(o.accepted and o.value==y,'training supervisor')
            counters.update(o.events)
            raw.append(o.marker)
    cut=src.store.current()
    need(len(cut.rows)==32 and all(r.verified for r in cut.rows),'training support')
    data=src.store.path.read_bytes()
    need(all(s.encode() not in data for s in raw),'identifier persisted')
    return src,dict(counters)

def pool_record(fitted):
    g=fitted.graph()
    mem=fitted.memory()
    need(g==mem,'head transition support')
    return dict(rows=len(fitted.cut.rows),supported_edges=len(g),empirical_map_equal=True,
        digest=fitted.head['expected_head_digest'] if fitted.head else None)

def summarize(episodes):
    counts=Counter(tasks=0,success=0,reads=0,paid=0,optimal=0,mixed=0,mixed_success=0,
                   exact_steps=0,svc_switches=0,detected_loops=0,host_O=0,host_L=0)
    hist=Counter()
    traces=[]
    for (a,b),path,roles in episodes:
        done=path[-1][1]==b if path else False
        length=distance(a,b)
        src=coords(a)
        tgt=coords(b)
        mixed=all(x!=y for x,y in zip(src,tgt))
        counts.update(tasks=1,success=int(done),reads=len(path),paid=len(path) if done else 5,
                      optimal=length,mixed=int(mixed),mixed_success=int(mixed and done),
                      exact_steps=int(done and len(path)==length),svc_switches=max(0,len(roles)-1),
                      detected_loops=int(len({a,*[s for k,s in path]})<len(path)+1),
                      host_O=roles.count('O'),host_L=roles.count('L'))
        hist[str(length)]=hist[str(length)]+int(done)
        traces.append((a,b,path))
        need(not done or len(path)>=length,'geometric lower bound')
    return dict(**counts,hits_by_minimum=dict(hist),path_digest=digest(traces),
                paid_ratio=counts['paid']/counts['optimal'])

def simulated(tasks,actor):
    result=[]
    for a,b in tasks:
        s=a
        path=[]
        for _ in range(4):
            k=actor(s,b)
            if k is None:break
            y=step(s,k)
            need(direct(s,y)==k,'simulator transition')
            path.append((k,y))
            s=y
            if s==b:break
        result.append(((a,b),path,[]))
    return summarize(result)

async def native(tasks,actor,first):
    async def one(index,pair):
        a,b=pair
        s=a
        path=[]
        roles=[]
        for i in range(4):
            if actor(s,b) is None:break
            h=HOSTS[(HOSTS.index(first)+i)%2]
            o=Observation(h,'evaluation-'+str(index)+'-'+str(i),s,b,actor)
            await submit(o)
            need(not o.live and o.events['pause']==o.events['approve']==o.events['tool']==1 and
                 not o.failure and direct(s,o.value)==o.code,'native step')
            path.append((o.code,o.value))
            roles.append(h)
            s=o.value
            if s==b:break
        return ((a,b),path,roles)
    episodes=[]
    for start in range(0,len(tasks),4):
        episodes.extend(await asyncio.gather(*(one(i,tasks[i]) for i in range(start,min(start+4,len(tasks))))))
    return summarize(episodes)

def route(g):
    def choose(s,t):return expand(g,s,t)
    return choose

def direct_actor(g):
    def choose(s,t):
        return next((op for op in OPS if g.get((s,op))==t),None)
    return choose

def greedy(g):
    def choose(s,t):
        acts=[a for a in OPS if (s,a) in g]
        return min(acts,key=lambda a:abs(g[s,a]-t),default=None)
    return choose

def arbitrary(s,t):return OPS[int(digest(['untrained',s,t]),16)%4]

def reject_stale(fit):
    try:fit.guard()
    except Inadmissible:return True
    raise AssertionError('stale source admitted')

def expected_graph(fit):
    # Verify training support only. No reference transitions are used in routing.
    g=fit.graph()
    need(g==fit.memory(),'head decoding')
    return g

async def exercise(root):
    tools=provenance()
    started=perf_counter_ns()
    tasks=task_set()
    need(len(tasks)==176,'task universe')
    o,obs_o=await collect(root,'O','horizontal')
    l,obs_l=await collect(root,'L','vertical')
    so,sl,both=Pool([o]),Pool([l]),Pool([o,l])
    heads={k:pool_record(v) for k,v in [('O',so),('L',sl),('combined',both)]}
    g=expected_graph(both)
    need(not any((s,t) in tasks for (s,k),t in g.items()),'task overlap')
    go,gl=expected_graph(so),expected_graph(sl)
    actors={'O_only':route(go),'L_only':route(gl),'joint':route(g),
            'one_step_head':direct_actor(g),'one_step_memory':direct_actor(both.memory()),
            'memory_search':route(both.memory()),'greedy':greedy(g),'untrained':arbitrary,
            'coordinate_rule':rule}
    base={name:simulated(tasks,a) for name,a in actors.items()}
    print('simulator',[(k,x['success'],x['reads']) for k,x in base.items()],flush=True)
    refs={}
    times={}
    async def run(name,actor,first,control,fit):
        fit.guard()
        t=perf_counter_ns()
        x=await native(tasks,actor,first)
        times[name]=perf_counter_ns()-t
        fit.guard()
        need(x['path_digest']==base[control]['path_digest'],'native replay')
        refs[name]=x
        print(name,x['success'],x['reads'],x['svc_switches'],flush=True)
        gc.collect()
    await run('joint_O_first',actors['joint'],'O','joint',both)
    await run('joint_L_first',actors['joint'],'L','joint',both)
    await run('strong_rule',rule,'O','coordinate_rule',both)
    need(base['joint']['path_digest']==base['memory_search']['path_digest'],'symbolic equivalence')
    l.withdraw()
    reject_stale(both)
    clipped=Pool([o,l])
    need(clipped.head==so.head,'withdraw L')
    heads['withdraw_L']=pool_record(clipped)
    await run('withdraw_L_O_only',route(expected_graph(clipped)),'L','O_only',clipped)
    revived,new_l=await collect(root,'L','vertical-second')
    renewed=Pool([o,l,revived])
    need(renewed.head==both.head,'fresh demonstrations')
    heads['renew_L']=pool_record(renewed)
    await run('renew_L',route(expected_graph(renewed)),'L','joint',renewed)
    o.withdraw()
    reject_stale(renewed)
    reduced=Pool([o,l,revived])
    need(reduced.head==sl.head,'withdraw O')
    heads['withdraw_O']=pool_record(reduced)
    await run('withdraw_O_L_only',route(expected_graph(reduced)),'O','L_only',reduced)
    revived.withdraw()
    reject_stale(reduced)
    empty=Pool([o,l,revived])
    heads['empty']=pool_record(empty)
    need(not empty.graph() and not NETWORK,'empty withdrawal or network')
    need(all(x['success']==176 for k,x in refs.items() if k.startswith('joint')),'combined')
    result=dict(versions=tools,teacher_callbacks=dict(horizontal=obs_o,vertical=obs_l,renew=new_l),
          heads=heads,simulator=base,native=refs,stale_pools_rejected=3,
          total_native_evaluation_calls=sum(z['reads'] for z in refs.values()),
          network_attempts=dict(NETWORK))
    return result,dict(total_ns=perf_counter_ns()-started,native_panel_ns=times)

async def main():
    with TemporaryDirectory(prefix='cross-framework-') as root:
        obj,t=await exercise(Path(root))
    if sys.argv[1:]==['--record']:
        for k,v in [('RESULT',obj),('TIMING',t)]:
            (D/(k+'.json')).write_text(json.dumps(v,indent=1,sort_keys=True)+'\n')
    else:need(obj==json.loads((D/'RESULT.json').read_text()),'recorded result drift')

if __name__=='__main__':asyncio.run(main())
