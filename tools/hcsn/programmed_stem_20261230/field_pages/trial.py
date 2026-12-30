"""Paired timing of immutable shard and contiguous row paths on the fixed graph and prediction stream."""
import sys,struct,gc,json,time,statistics
from pathlib import Path
from collections import defaultdict,Counter
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
from pages import Book,Kernel,Matrix,Shelf,OUT,entry
from control import build_local
from closed import bound
from check import check_stream,knowledge,load,pack,WORLDS,PIN

def summarize(values):
    return dict(median=statistics.median(values),min=min(values),max=max(values),samples=values)
def watch(f):
    w=time.perf_counter_ns()
    a=time.thread_time_ns()
    obj=f()
    b=time.thread_time_ns()
    z=time.perf_counter_ns()
    return obj,(b-a,z-w)
def pair(left,right,n,units):
    data=[[],[]]
    for k in range(n):
        order=(0,1) if k%2==0 else (1,0)
        for i in order:
            v,t=watch((left,right)[i])
            data[i].append(t)
            del v
    return {key:{clock:summarize([round(t[j]/units,5) for t in data[i]]) for j,clock in
              enumerate(('cpu','wall'))} for i,key in enumerate(('contiguous','shards'))}
def cost(books,drop,put,cycles=7):
    times=[defaultdict(list),defaultdict(list)]
    stats={}
    for k in range(cycles+1):
        gc.collect()
        gc.disable()
        try:
            for i in ((1,0) if k%2==0 else (0,1)):
                book=books[i]
                token=book.current()
                proposal,q=watch(lambda:book.propose(token,drop,put))
                (snap,log),u=watch(lambda:book.commit(token,drop,put,proposal))
                session,v=watch(lambda:book.bind(snap))
                prior,w=watch(lambda:book.undo(snap))
                assert book._get(prior) is book._get(token)
                assert session.matrix.n==book._get(prior).n
                if k:
                    for key,value in [('propose',q),('verify_and_write',u),('bind',v),('undo',w),
                                      ('edit_and_bind',[sum(x) for x in zip(q,u,v)])]:
                        times[i][key].append(value)
                    if i:stats=log
                del session
        finally:gc.enable()
    return stats,{kind:{name:{clock:summarize([round(t[j]/1e6,6) for t in items])
            for j,clock in enumerate(('cpu','wall'))} for name,items in times[i].items()}
            for i,kind in enumerate(('contiguous','shards'))}
def swap_cycle(book,drop,put,warm_session):
    start=book.current()
    series=[]
    for step in range(10):
        gone,add=(drop,put) if step%2==0 else (put,drop)
        def update():
            t=book.current()
            u,log=book.commit(t,gone,add,book.propose(t,gone,add))
            return u,log,book.bind(u)
        (snap,log,reader),costs=watch(update)
        assert reader.matrix.base is warm_session.matrix.base
        assert log['override_count']==(1693 if step%2==0 else 0)
        if step%2:assert all(p==bytes(14) for p in reader.matrix.parts)
        series.append(dict(generation=step+1,cpu_ms=costs[0]/1e6,wall_ms=costs[1]/1e6,
                           override_count=log['override_count'],borrowed_patch_bytes=log['borrowed_patch_bytes']))
    for k in range(10):book.undo(book.current())
    assert book._get(book.current()) is book._get(start)
    return series

def experiment(deps,folder,stream):
    check_stream(stream)
    compiler=Kernel(deps)
    oldfn,oldbuild=build_local(deps)
    names,graphs,_,affected=knowledge(folder)
    vocab={s:i for i,s in enumerate(names) if i}
    def coords(file):
        return {(vocab[a],p,vocab[b]) for a,p,b in load(folder,file)}
    initial=coords('kb.txt')
    parent=graphs[0]
    books=Shelf(oldfn,parent),Book(compiler,parent)
    assert books[1].admission==parent.audit()
    root_session=bound(books[1],books[1].current())
    cases={}
    sessions=[]
    pairs=[]
    for i,(name,reference) in enumerate(zip(WORLDS,graphs,strict=True)):
        row={}
        if i:
            alt=coords('kb_'+name+'.txt')
            drop,put=tuple(sorted(initial-alt)),tuple(sorted(alt-initial))
            log,row['edit_ms']=cost(books,drop,put)
            row['changes']=log
            assert log['changed_rows']==len(affected[name])
            if name=='swapped':seq=swap_cycle(books[1],drop,put,root_session)
        tokens=[]
        for j,book in enumerate(books):
            t=book.current()
            if i:
                plan=book.propose(t,drop,put)
                if j:assert plan==prior_plan
                prior_plan=plan
                t,meta=book.commit(t,drop,put,plan)
                if j:assert meta==log
            tokens.append(t)
        left,right=tokens
        old=books[0].bind(left)
        fresh=bound(books[1],right)
        assert old.matrix.compact()==books[1].materialize(right)==reference.compact()
        assert all(a is b for a,b in zip(fresh.matrix.base.buffers,parent.buffers,strict=True))
        if i:
            for b,t in zip(books,tokens):b.undo(t)
        # Validate retained readers throughout the frozen stream, including after logical undo.
        gc.collect()
        gc.disable()
        try:
            row['bind_us']=pair(lambda:books[0].bind(left),lambda:books[1].bind(right),101,1e3)
        finally:gc.enable()
        row.update(contiguous_graph_bytes=old.matrix.payload,shard_sizes=list(map(len,fresh.matrix.parts)),
                   live_override_count=sum(entry(p,0) for p in fresh.matrix.parts),
                   borrowed_base_bytes=sum(map(len,fresh.matrix.base.buffers)))
        sessions.append((old,fresh))
        pairs.append(tokens)
        cases[name]=row
    cover=Counter()
    selection=[[] for _ in cases]
    with stream.open('rb') as f:
        for n,line in enumerate(f):
            row=json.loads(line)
            for j,(original,reader) in enumerate(sessions):
                for mode,r in enumerate(row[j]):
                    root,_,program,truth=r[:4]
                    x=original.lookup(root,program)
                    y=reader.lookup(root,program)
                    assert y==x and [names[a] for a in y]==truth
                    assert original.trace()==reader.trace()
                    if len(selection[j])<4096:selection[j].append((root,program))
                    cover['matched']+=1
                    cover['members']+=len(y)
                    cover['nonempty_plan']+=bool(program)
                    if j:cover['after_undo']+=1
    assert cover['matched']==PIN['count']*8
    for j,(old,fresh) in enumerate(sessions):
        values=selection[j]
        assert len(values)==4096
        def reads(engine):
            fn=engine.lookup
            return sum(len(fn(root,plan)) for root,plan in values)
        assert reads(old)==reads(fresh)
        gc.collect()
        gc.disable()
        try:
            cases[WORLDS[j]]['lookup_us']=pair(lambda:reads(old),lambda:reads(fresh),7,1e3*len(values))
        finally:gc.enable()
    return dict(build=compiler.receipt,control=oldbuild,reference=PIN['log'],cases=cases,counts=cover,
                sequence=seq,sample_prefix=4096,scratch_bytes=OUT*8)
if __name__=='__main__':
    if not __debug__:raise RuntimeError('checks required')
    print(pack(experiment(*(Path(x).resolve() for x in sys.argv[1:]))).decode())
