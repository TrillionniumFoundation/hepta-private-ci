"""Same sealed original scenarios, English only. Repeated, matched-information timings.
This supplement is scoped to the tiny per-world (at most three trace) inventories.
"""
from pathlib import Path
import sys,os,time,json,tempfile
from collections import Counter
from hashlib import sha256
from contextlib import redirect_stdout
from io import StringIO
from types import MappingProxyType as lock
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
import mq_local as base
from mq_local import check,reader,number,direct,total,allkeys,payload,commit

ROUNDS=3
MAIN='00e9749e097bde08da1b32246082269b3e9ae4007e8bb29ebdcd2e99811e9f43'
RECEIPT='de3fde280102bc5ab0c23492ca7c2fbc3a9e4e63183f2a1db2ee72677b771a1b'

def flatten(qs,traces,known):
    """Same immutable traces, inverse postings and certified memo, no layer chain.
    The optional operational stats are returned by the external meter instead.
    """
    postings={}
    for j,t in traces.items():
        for i,(p,x,y) in enumerate(t):
            slots=postings.setdefault((p,x),{})
            slots[j]=slots.get(j,())+(i,)
    return base.Paths(qs,lock(traces),lock({k:lock(v) for k,v in postings.items()}),lock(known),None)

def cold_rebuild(cache,delta,read):
    known=dict(cache.known);known.update(delta)
    return flatten(cache.queries,direct(cache.queries,read,memo=known),known)

def flat_repair(cache,delta,read):
    # English pack size <=3, copied flat maps avoid deep overlays.
    known=dict(cache.known);known.update(delta)
    first={}
    for k in delta:
        for j,t in cache.watch.get(k,{}).items():
            if j not in first or first[j]>t[0]:first[j]=t[0]
    out=dict(cache.traces)
    for j,start in first.items():
        _,rs=cache.queries[j]
        old=cache.traces[j];x=old[start][1]
        tr=list(old[:start])
        for i in range(start,len(rs)):
            p=rs[i];k=(p,x)
            if k not in known:known[k]=read(p,x)
            y=known[k]
            if i<len(old) and old[i][1]==x and old[i][2]==y:tr.append(old[i])
            else:tr.append((p,x,y))
            if y is None:break
            x=y
        out[j]=tuple(tr)
    return flatten(cache.queries,out,known)

def same_index(index,ref):
    check(dict(index.traces)==dict(ref.traces),'trace')
    check(dict(index.known)==dict(ref.known),'memo')
    check(set(index.watch)==set(ref.watch),'posting keys')
    for k in ref.watch:
        check(dict(index.watch[k])==dict(ref.watch[k]),'postings')

def run(scripts,source,folder,elf):
    t0=time.perf_counter_ns();p0=time.process_time_ns()
    check(base.file(ROOT/'mq_local.py')==MAIN,'replay source')
    raw=(ROOT/'mq_local_receipt.json').read_bytes()
    check(base.sha(raw)==RECEIPT,'prior receipt')
    original=json.loads(raw)
    seal,graph,names,cases=base.prepare(scripts,source,folder,elf)
    mem=base.mem
    engine=base.hia.CarryNative(elf)
    check(engine.backend=='hia-direct-native-linux-x86_64','native')
    meter=base.Meter(engine)
    parent,_=meter.measure('common/build',lambda:mem.Parent(graph,engine))
    check(parent.start==seal['parent'],'parent')
    def preflight():
        table={}
        for k,targets in graph.items():
            y=parent.get(k)
            check(y==mem.single(targets) and y is not None,'explicit parent')
            table[k[1],number(k[0])]=number(y)
        return table
    prior,n=meter.measure('common/catalog',preflight)
    check(n==len(prior)==3784,'parent cardinality')
    # The closed reader is legal only when omitted keys are certified zero pairs.
    # Validate every unoccupied field in every resident parent page.
    def certify_sparse():
        gaps=0
        for (p,b),page in parent.pages.items():
            for j in range(10):
                if (p,b*10+j) not in prior:
                    check(page[2*j:2*j+2]==(0,0),'unknown occupied field')
                    gaps+=1
        check(mem.ZERO==(0,)*20,'missing page')
        return gaps
    gaps,_=meter.measure('common/closed_support',certify_sparse)
    dig=[sha256() for _ in range(3)]
    count=Counter()
    for i,(queries,control,edits,literals,finger,expected) in enumerate(cases):
        q={k:v for k,v in queries.items() if v is not None}
        def build():
            c=mem.Cell(parent)
            for k,v in edits.items():c.assign(k,v)
            return c
        c,_=meter.measure('common/assign',build)
        neighbors,n=meter.measure('common/verify',c.verify)
        check(n==len(edits) and c.fingerprint()==finger,'child lock')
        rp=reader(parent);rc=reader(c)
        def delta_rows():
            z={(p,number(s)):number(o) for (s,p),o in edits.items()}
            check(all(prior.get(k)!=v for k,v in z.items()),'delta')
            return z
        delta,_=meter.measure('common/delta',delta_rows)
        old,_=meter.measure('common/parent_index',lambda:base.Paths.capture(q,rp))
        full,_=meter.measure('control/full',lambda:direct(q,rc))
        keys=allkeys(full)
        # No cross-arm data sharing. Each arm sees exactly its registered parent metadata.
        oldkeys=old.known.keys()
        required=keys-delta.keys()-oldkeys
        unknown=required-prior.keys()
        check(all(prior.get(k) is not None for k in oldkeys),'loaded parent invariant')
        def closed(p,x):
            # All declared writes are preverified. All other slots inherit a
            # validated read or a verified absence from a closed parent.
            return prior.get((p,x))
        def warm(p,x):
            return prior[p,x] if (p,x) in prior else rc(p,x)
        recipes=[
          ('memo',lambda:direct(q,rc,memo=dict(delta),prior=old.known),len(required)),
          ('rebuild',lambda:cold_rebuild(old,delta,rc),len(required)),
          ('local_flat',lambda:flat_repair(old,delta,rc),len(required)),
          ('local_persistent',lambda:old.repair(delta,rc)[0],len(required)),
          ('warm_rebuild',lambda:cold_rebuild(old,delta,warm),len(unknown)),
          ('warm_local',lambda:flat_repair(old,delta,warm),len(unknown)),
          ('closed_rebuild',lambda:cold_rebuild(old,delta,closed),0),
          ('closed_local',lambda:flat_repair(old,delta,closed),0),
          ('closed_only',lambda:direct(q,closed,memo=dict(delta)),0)]
        for run in range(ROUNDS):
            samples={}
            shift=(i+run*4)%len(recipes)
            for name,fn,need in recipes[shift:]+recipes[:shift]:
                value,n=meter.measure(str(run)+'/'+name,fn)
                check(need==n,'expected native')
                samples[name]=value
            for name,y in samples.items():
                if name in ('memo','closed_only'):check(y==full,'no index baseline')
                else:
                    check(dict(y.traces)==full,'full records')
                    same_index(y,samples['local_persistent'])
            for j,task in queries.items():
                if task is None:
                    commit(dig[run],None)
                    continue
                t=samples['closed_local'].traces[j]
                commit(dig[run],payload(task,t,c))
                check(base.render(task,t,2,names,literals)==expected[0][j][2],'sealed output')
        count.update(shared_old_keys=len(oldkeys),child_records=total(full),required=len(required),
            unknown=len(unknown),worlds=1,writes=len(edits),neighbors=neighbors,
            parent_reused=sum(1 for j in q if old.traces[j]==full[j]))
        def retire():
            c.close()
            try:c.get(next(iter(edits)))
            except ValueError:pass
            else:raise ValueError('retired')
            check(all(parent.get(k)==mem.single(graph.get(k,())) for k in edits),'restore')
        meter.measure('common/restore',retire)
    check(parent.fingerprint()==parent.start,'parent immutable')
    check(engine.calls==sum(v['native'] for v in meter.count.values()),'calls')
    claims=[x.hexdigest() for x in dig]
    check(all(x==original['evidence']['english'][0] for x in claims),'joint evidence')
    return dict(protocol='mq_original_flat_index_v1',rounds=ROUNDS,source=base.SOURCE,seal=base.PIN,
                engine_calls=engine.calls,measurements=dict(meter.count),summary=dict(count),
                trajectory_sha256=claims,main_receipt=RECEIPT,empty_parent_slots=gaps,
                all_wall_ns=time.perf_counter_ns()-t0,all_cpu_ns=time.process_time_ns()-p0)

if __name__=='__main__':
    os.environ['TMPDIR']=str(ROOT);tempfile.tempdir=str(ROOT)
    try:
        with redirect_stdout(StringIO()):result=run(*map(Path,sys.argv[1:]))
    except Exception as exc:
        trace=exc.__traceback__;lines=[]
        while trace:
            lines.append((Path(trace.tb_frame.f_code.co_filename).name,trace.tb_lineno))
            trace=trace.tb_next
        print(json.dumps(dict(error=type(exc).__name__,locations=lines)),file=sys.stderr)
        raise SystemExit(2) from None
    print(json.dumps(result,sort_keys=True,indent=1))
