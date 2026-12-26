"""Live replay with an isolated oracle. Residual rounds never call the full-statistics verifier."""
from collections import Counter,defaultdict
from hashlib import sha256
import json
from pathlib import Path
import sys

from . import fabric as f
from ..student_teacher_cert import verify as ref
from ..student_teacher_evidence import rust as clock
from prefix import root

w,n,c,s,a,check=f.w,ref.n,ref.c,ref.s,ref.a,f.check
HERE=Path(__file__).parent
FILES=("__init__.py","PLAN.md","wire.py","fabric.py","measure.py","test_wire.py","test_fabric.py",
       "test_measure.py","../student_teacher_cert/results.json","../student_teacher_cert/oracle.json")
SLOTS=72


def identity():
    return {k:sha256((HERE/k).read_bytes()).hexdigest() for k in FILES}


def fixtures(columns,labels):
    owners={}
    local=defaultdict(bytearray)
    route=[]
    for k,(domain,_) in enumerate(labels):
        key=domain,columns[0][k].owner
        node=owners.setdefault(key,len(owners)+1)
        route.append(node)
        for src,records in columns.items():
            episode=records[k]
            check(key==(domain,episode.owner) and episode.source==src)
            pairs=s.t.b.pairs(episode)
            local[node].extend(w.FIXTURE.pack(k,src,len(pairs)))
            for v,y in pairs:
                check(len(v)==c.N)
                local[node].extend(bytes([*v,y]))
    check(Counter(domain for domain,owner in owners)==Counter(retail=19,air=5))
    check(len(owners)==w.DEVICES and len(route)==SLOTS)
    return {i:bytes(raw) for i,raw in local.items()},route


def schedule():
    for src in range(3):
        yield src,w.VOID,w.VOID
        for k in range(SLOTS):
            yield src,k,w.VOID
            for j in range(3):
                if j!=src:
                    yield src,k,j


def residual(h,b,q,offset):
    z=[x*w.S+y for x,y in zip(q,offset,strict=True)]
    return [sum(x*v for x,v in zip(row,z,strict=True))-w.S*w.Q*y for row,y in zip(h,b,strict=True)]


def compare_answer(packet,values):
    # No unrevealed source information. q, f, scale and the aggregate are the complete interface.
    z=w.weighted(packet)
    check(len(values)==len(z)==w.N)
    result=[x+4*y for x,y in zip(values,z,strict=True)]
    gap=min(2*min((v+w.S//2)%w.S,w.S-(v+w.S//2)%w.S) for v in z)
    return gap>0 and sum(v*v for v in result)<4*gap*gap,result


def expected(data):
    systems,order,tags=data
    packets=[]
    answers=[]
    for key,kind,(src,slot,donor) in zip(order,tags,schedule(),strict=True):
        h,b,context,q=systems[key]
        tag="base" if slot==w.VOID else "withdraw" if donor==w.VOID else "swap"
        check(tag==kind)
        offsets=c.generate(h,b,q,w.P)
        packet=c.encode(q,offsets,w.P)
        check(c.status(c.local(context,packet))==0)
        check(w.weighted(packet)==[w.S*x+y for x,y in zip(q,offsets,strict=True)])
        packets.append(packet)
        answers.append((sha256(context).hexdigest(),root(residual(h,b,q,offsets))))
    check(len(packets)==651)
    return packets,answers


def prepare(repo):
    files=identity()
    prior=json.loads((c.HERE/"results.json").read_bytes())
    check(ref.identity()==prior["files"] and prior["levels"][str(w.P)]=={"0":651})
    check(json.loads((c.HERE/"oracle.json").read_bytes())["summary"]["all"]["different"]==0)
    start=clock.now()
    data,setup=s.load(repo)
    stamp=clock.now()
    packets,answers=expected(data)
    generate=clock.timing(stamp)
    stamp=clock.now()
    cases,_,_=s.s.r.material(repo)
    blocks,route=fixtures(*s.s.matched(cases))
    times=clock.timing(stamp)
    check(identity()==files)
    ledger=dict(files=files,packets=sha256(b"".join(packets)).hexdigest(),
                answers=root(answers),versions=root(list(schedule())),
                fixture=root([sha256(blocks[k]).hexdigest() for k in sorted(blocks)]),
                paths=root(route),events=len(packets),model_bytes=sum(map(len,packets)),
                manifest_bytes=len(bytes(route)))
    return (blocks,route,packets,answers),ledger,dict(source=setup,reference=generate,
            fixtures=times,total=clock.timing(start))


def unpack(stats):
    h=[[0]*w.N for _ in range(w.N)]
    check(len(stats)==w.SIZE)
    pos=0
    for i in range(w.N):
        for j in range(i,w.N):
            h[i][j]=h[j][i]=stats[pos]
            pos+=1
        h[i][i]+=4
    b=stats[pos:]
    return h,b,c.context(h,b)


def evaluate(device,cache,meta,packet,values,cost):
    op,version,src,slot,donor,dest,fault=meta
    if op not in (w.COLD,w.CACHED):
        accepted,vector=ref.timed(cost,"decision",compare_answer,packet,values)
        check(accepted)
        return None,root(vector)
    stamp=a.tick()
    if op==w.CACHED:
        if dest:
            check(slot!=w.VOID)
            values=w.add(cache[src],values)
        else:
            check(slot==w.VOID)
            cache.clear()
            cache[src]=values
    h,b,ctx=unpack(values)
    frame=c.local(ctx,packet)
    cost.setdefault("parse",Counter()).update(a.elapsed(stamp))
    check(ref.timed(cost,"decision",n.verify,device,frame)==0)
    # Auxiliary direct control, separately timed, never invoked on the residual-only interface.
    direct=ref.timed(cost,"direct",ref.direct,h,b)
    p,biased,fraction=c.decode(packet)
    check(p==w.P and direct==tuple(x-c.LIMIT for x in biased))
    offsets=[x-w.S//2 for x in fraction]
    return sha256(ctx).hexdigest(),root(residual(h,b,direct,offsets))


def execute(device,tree,route,packets):
    events=list(schedule())
    answers=[]
    metrics=defaultdict(dict)
    transitions={}
    for op in (w.FORWARD,w.REVERSE,w.COLD,w.CACHED):
        cache={}
        order=range(len(events))
        if op==w.REVERSE:
            order=reversed(order)
        for k in order:
            src,slot,donor=events[k]
            dest=route[slot] if op==w.CACHED and slot!=w.VOID else 0
            meta=op,k+1,src,slot,donor,dest,0
            stats=metrics[w.category(meta)]
            payload=b"" if op in (w.COLD,w.CACHED) else packets[k]
            status,values,mask=ref.timed(stats,"exchange",tree.send,meta,payload)
            check(status=="ok")
            answers.append((op,k,evaluate(device,cache,meta,packets[k],values,stats)))
    # Inject one incomplete reply and one stale generation, then issue a fresh attempt for each.
    k=len(events)-1
    src,slot,donor=events[k]
    for op,fault,want in ((w.PARTIAL,24,"partial"),(w.FIX_PARTIAL,0,"ok"),
                          (w.STALE,1,"stale"),(w.FIX_STALE,0,"ok")):
        meta=op,k+1,src,slot,donor,0,fault
        stats=metrics[w.category(meta)]
        status,values,mask=ref.timed(stats,"exchange",tree.send,meta,packets[k])
        check(status==want)
        transitions[op]=dict(status=status,reports=mask.bit_count())
        if status=="ok":
            answers.append((op,k,evaluate(device,{},meta,packets[k],values,stats)))
    return answers,transitions,metrics


def check_answers(records,oracle):
    seen=Counter()
    for op,k,(system,vector) in records:
        target,answer=oracle[k]
        check(answer==vector)
        check(system==(target if op in (w.COLD,w.CACHED) else None))
        seen[op,k]+=1
    for op in (w.FORWARD,w.REVERSE,w.COLD,w.CACHED):
        check(all(seen[op,k]==1 for k in range(len(oracle))))
    check(seen[w.FIX_PARTIAL,len(oracle)-1]==seen[w.FIX_STALE,len(oracle)-1]==1)
    check(len(records)==4*len(oracle)+2)
    return root(records)


def run(chain,hepta,compiler,repo):
    start=clock.now()
    (blocks,route,packets,answers),ledger,times=prepare(repo)
    stamp=clock.now()
    with n.kernel(chain,hepta,compiler) as device:
        compile_cost=clock.timing(stamp)
        check(device.info==json.loads((c.HERE/"results.json").read_bytes())["kernel"])
        stamp=clock.now()
        tree=f.Tree(blocks)
        setup=clock.timing(stamp)
        try:
            stamp=clock.now()
            records,transitions,metrics=execute(device,tree,route,packets)
            run_cost=clock.timing(stamp)
            stamp=clock.now()
            bill,worker_cost=tree.finish()
            finish=clock.timing(stamp)
        except BaseException:
            tree.abort()
            raise
    digest=check_answers(records,answers)
    check(identity()==ledger["files"])
    report=dict(inputs=ledger,traffic=bill,checked=len(records),outputs=digest,
                disruptions=transitions,header=w.HEADER.size,levels=w.P,workers=w.DEVICES,
                cache_bytes_per_base=w.GRAM.size,levels_of_tree=(w.DEVICES+1).bit_length()-1,
                system_payload=w.GRAM.size,residual_payload=w.REMAINDER.size)
    timings=dict(prepare=times,build=compile_cost,spawn=setup,rounds=run_cost,finish=finish,
                 root=metrics,workers=worker_cost,total=clock.timing(start))
    return report,timings


if __name__=="__main__":
    check(len(sys.argv)==6)
    s.s.m.p.emit(*run(*map(Path,sys.argv[2:])),Path(sys.argv[1]))
