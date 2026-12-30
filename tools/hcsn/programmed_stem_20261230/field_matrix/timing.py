"""Same frozen unmarked queries for every backend, deterministic order, paired warm measurements."""
from pathlib import Path
import sys,time,statistics,gc,json,resource,platform
from collections import defaultdict
from types import SimpleNamespace
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
from check import check_stream,PIN,knowledge,WORLDS,pack,Graph,load
from matrix import Session,encode,build,Matrix,OUT
from theta import SessionTheta,TWORDS

def stats(values):
    return dict(min=min(values),median=statistics.median(values),max=max(values),samples=values)

def deep(data,seen=None):
    if seen is None:seen=set()
    code=id(data)
    if code in seen:return 0
    seen.add(code)
    n=sys.getsizeof(data)
    if isinstance(data,dict):return n+sum(deep(k,seen)+deep(v,seen) for k,v in data.items())
    if isinstance(data,(tuple,list,set,frozenset)):return n+sum(deep(x,seen) for x in data)
    return n

def mixed(rows,ref,plain,timed,labels,repeats):
    # Same starting address and path. No memoization. The answer strings are used only for verification.
    jobs=[(a or 0,encode(p)) for a,p in rows]
    for a,p in rows:
        old=ref.lookup(a,p)
        for kernel in (plain,timed):
            assert tuple(labels[x] for x in kernel.lookup(a,p))==old
    def python():
        n=0
        f=ref.lookup
        for a,p in rows:n+=len(f(a,p))
        return n
    def complete(session):
        n=0
        f=session.lookup
        for a,p in rows:n+=len(tuple(labels[v] for v in f(a,p)))
        return n
    def core(session):
        n=0
        fn,args,w=session.fn,session.arguments,session.work
        for a,code in jobs:
            if fn(*args,a,code):raise ValueError('native status')
            n+=w[0]
        return n
    calls={'sets_labels':python,'hia_labels':lambda:complete(plain),'theta_labels':lambda:complete(timed),
           'hia_abi_count':lambda:core(plain),'theta_abi_count':lambda:core(timed)}
    total=python()
    for f in calls.values():assert f()==total
    t=defaultdict(list)
    wall=defaultdict(list)
    keys=list(calls)
    gc.collect()
    gc.disable()
    for i in range(repeats):
        k=i%len(keys)
        for j in keys[k:]+keys[:k]:
            a=time.perf_counter_ns()
            b=time.thread_time_ns()
            n=calls[j]()
            c=time.thread_time_ns()
            d=time.perf_counter_ns()
            assert total==n
            t[j].append(round((c-b)/len(rows),1))
            wall[j].append(round((d-a)/len(rows),1))
    gc.enable()
    return dict(calls=len(rows),total_members=total,cpu_ns={k:stats(v) for k,v in t.items()},
                wall_ns={k:stats(v) for k,v in wall.items()})

def writes(folder,idx,base,graphs,f):
    result={}
    def coords(key):return {(idx[a],p,idx[b]) for a,p,b in load(folder,key)}
    initial=coords('kb.txt')
    for index,w in enumerate(WORLDS[1:],1):
        target=coords('kb_'+w+'.txt')
        removed=tuple(sorted(initial-target))
        added=tuple(sorted(target-initial))
        child,changed=base.patch(removed,added)
        assert child.fingerprint==graphs[index].fingerprint
        samples=defaultdict(list)
        for _ in range(5):
            gc.collect()
            gc.disable()
            a=time.thread_time_ns()
            x,h=base.patch(removed,added)
            b=time.thread_time_ns()
            admit=Session(f,x)
            c=time.thread_time_ns()
            full=Matrix.compile(base.n,target)
            d=time.thread_time_ns()
            gc.enable()
            assert h==changed and x.fingerprint==child.fingerprint
            assert full.fingerprint==x.compact().fingerprint
            for key,val in [('patch',b-a),('session_and_audit',c-b),('rebuild',d-c)]:
                samples[key].append(round(val/1e6,4))
            del x,admit,full
        result[w]=dict(cpu_ms={k:stats(v) for k,v in samples.items()},changed_rows=len(changed),
                 touched_sources=len({a for a,r in changed}),added=len(added),removed=len(removed),
                 appended_bytes=child.payload-base.payload,snapshot=child.payload,
                 retained_with_parent=child.payload+base.payload)
    return result
def main(deps,folder,stream):
    check_stream(stream)
    f,_=build(deps)
    t,_=build(deps,True)
    labels,graphs,_,_=knowledge(folder)
    p=graphs[0]
    plain=Session(f,p)
    clock=SessionTheta(t,p)
    idx={v:i for i,v in enumerate(labels) if i}
    ref=Graph(SimpleNamespace(labels=labels),[(idx[a],r,idx[b]) for a,r,b in load(folder,'kb.txt')])
    assert ref.id==PIN['parent']
    jobs=[]
    import hashlib
    with stream.open('rb') as fh:
        for line in fh:
            root,_,plan=json.loads(line)[0][0][:3]
            jobs.append((root,tuple(plan)))
    assert len(jobs)==PIN['count']
    by_hops={'all':mixed(jobs,ref,plain,clock,labels,7)}
    for n in (1,2,3):
        by_hops[str(n)]=mixed([z for z in jobs if len(z[1])==n],ref,plain,clock,labels,5)
    edits=writes(folder,idx,p,graphs,f)
    memory=dict(python_edge_recursive_bytes=deep(ref.edge),shared_labels_recursive_bytes=deep(labels),
                hia_weight_payload=p.payload,hia_bytes_objects=deep(p.buffers),basic_scratch=OUT*8,
                theta_scratch=TWORDS*8,process_peak_linux_KiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    print(pack(dict(machine=platform.machine(),python=platform.python_version(),metrics=by_hops,memory=memory,
                    update=edits,order_sha=hashlib.sha256(pack(jobs)).hexdigest())).decode())
if __name__=='__main__':
    if not __debug__:raise RuntimeError('keep assertions')
    main(*map(lambda y:Path(y).resolve(),sys.argv[1:]))
