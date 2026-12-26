"""Compare prior-information limits at a fixed depth. Separate setup, planning and replay."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import sys

from . import probe as p,witness
from ..student_teacher_coldtree import exclude as e

r,t,b,d,x,check=e.r,e.t,e.b,e.d,e.x,e.check
live,clock,w=t.live,r.clock,t.w
HERE=Path(__file__).parent
FILES=("__init__.py","PLAN.md","run.py","probe.py","witness.py","test_run.py","test_probe.py",
       "test_witness.py","../student_teacher_coldtree/selection.json",
       "../student_teacher_coldtree/exclude.py","../student_teacher_coldtree/fit_runtime.json",
       "../student_teacher_treeroute/live.py","../student_teacher_treeroute/dynamic.py",
       "../student_teacher_treecert/wire.py")
BASE=tuple((v,src) for v,(src,slot,_) in enumerate(t.prior.schedule(),1) if slot==w.VOID)


def hashes():
    return {k:sha256((HERE/k).read_bytes()).hexdigest() for k in FILES}


def choose(scores,direction):
    # All the information used for the two sorts is explicit in this signature.
    check(set(scores)==set(p.IDS) and direction in (-1,1) and min(scores.values())>0)
    order=tuple(sorted(p.IDS,key=lambda i:(b.depth(i),direction*scores[i],i)))
    check(r.profile(order)==r.profile(p.IDS))
    return order


def report_prices(blocks,workers):
    timings={}
    posted={}
    known={i:sum(live.fee(workers[i].bases[src]) for src in range(3)) for i in p.IDS}
    for level,mode in (("quote",p.LENGTH),("full",p.RECORD)):
        posted[level]={}
        for star,route in ((False,"tree"),(True,"star")):
            stamp=clock.now()
            raw,amount,cpu=p.collect(blocks,star,mode)
            timings[level+"/"+route]=dict(total=clock.timing(stamp),peer_cpu=cpu)
            posted[level][route]=amount
            if mode==p.LENGTH:
                check(amount==sum(30+2*len(p.subtree(i,star)) for i in p.IDS) and raw==known)
                if not star:
                    observed=raw
            else:
                check(len(raw)==3*w.DEVICES)
                check(all(tuple(workers[k].bases[j])==raw[k,j] for k,j in raw))
                check(amount==sum(sum(known[j] for j in p.subtree(i,star)) for i in p.IDS))
    return observed,posted,timings


def digest(values):
    return sha256(t.prior.unpack(values)[-1]).hexdigest()


def audit(epoch,orders,logs,workers):
    order=orders[epoch]
    where=(0,*order)
    wanted=Counter()
    data=0
    for version,src in BASE:
        systems={}
        for k in reversed(p.IDS):
            stats=workers[where[k]].bases[src]
            for child in w.children(k):
                stats=w.add(stats,systems[child])
            systems[k]=stats
            rate=live.fee(stats)
            a,i=where[w.parent(k)],where[k]
            wanted[a,w.CACHED,version,i,1,w.HEADER.size]+=1
            wanted[i,w.CACHED,version,a,0,rate-w.HEADER.size]+=1
            data+=rate
    final=(epoch+1==len(orders))
    for a,i in live.required(order,0):
        if final:
            wanted[a,0,0,i,1,w.HEADER.size]+=1
        else:
            wanted[a,d.MOVE,epoch+1,i,1,w.HEADER.size+w.DEVICES]+=1
            wanted[i,d.MOVE,epoch+1,a,0,w.HEADER.size]+=1
    check(set(logs)==set(where) and all(len(logs[k])==len(orders) for k in where))
    actual=Counter((i,*row) for i in where for row in logs[i][epoch])
    check(actual==wanted and max(wanted.values())==1)
    total=sum(frame[-1] for frame in actual)
    check(total==data+(w.HEADER.size*w.DEVICES if final else t.MOVE))
    check(data==x.cold(workers,order,range(3)))
    return data


def measure(blocks,workers,controls,truth):
    chosen=list(dict.fromkeys(controls.values()))
    check(chosen[0]==p.IDS and all(r.profile(v)==r.profile(p.IDS) for v in chosen))
    orders=chosen+[p.IDS] if len(chosen)>1 else chosen
    stamp=clock.now()
    device=live.l.Live(blocks)
    times=dict(boot=clock.timing(stamp))
    try:
        for epoch,order in enumerate(orders):
            timings={}
            if epoch:
                live.ref.timed(timings,"move",device.move,order)
            for version,src in BASE:
                stats=live.ref.timed(timings,"base",device.read,version,(src,w.VOID,w.VOID),0)
                check(digest(stats)==truth[version-1])
            times[str(epoch)]=timings
        stamp=clock.now()
        logs,workers_time=device.finish()
        times["stop"]=clock.timing(stamp)
        times["workers"]=workers_time
    except BaseException:
        device.abort()
        raise
    charges=[audit(j,orders,logs,workers) for j,_ in enumerate(orders)]
    check(charges[0]==charges[-1])
    index={k:chosen.index(v) for k,v in controls.items()}
    ledger=dict(index=index,base=charges,moves=(len(orders)-1)*t.MOVE,
                transitions=len(orders)-1,teardown=w.DEVICES*w.HEADER.size,
                bootstrap=w.DEVICES+sum(map(len,blocks.values())),versions=len(orders)*len(BASE),
                frames=(len(orders)*len(BASE)*2+2*len(orders)-1)*w.DEVICES)
    return {k:charges[j] for k,j in index.items()},ledger,times


def threshold(delta,amount):
    # Strict improvement at integer repeat counts.
    return None if delta<=0 else amount//delta+1


def break_even(delta,retrieval,move):
    control=2*move
    return dict(setup=retrieval,enter=delta-retrieval-move,once=delta-retrieval-control,
                retain=threshold(delta,retrieval+control),return_each=threshold(delta-control,retrieval),
                repeat_unchanged=delta-control,recollect=delta-control-retrieval)


def cost_table(controls,charges,posted):
    table={}
    for name,order in controls.items():
        savings=charges["original"]-charges[name]
        move=t.MOVE if order!=p.IDS else 0
        label=name.split("_")[0]
        fees=posted.get(label,{"tree":0,"star":0})
        table[name]=dict(root=t.root(order),change=move,cold=charges[name],saving=savings,
                         routes={k:break_even(savings,v,move) for k,v in fees.items()})
    return table


def run(repo,scratch):
    files=hashes()
    stamp=clock.now()
    blocks,workers,slots,_,_,options=e.material(repo,scratch)
    (_,truth,_),_=t.prior.s.load(repo)
    preparation=clock.timing(stamp)
    observed,posted,probes=report_prices(blocks,workers)
    decisions={}
    controls={"original":p.IDS}
    for name,scores in (("slots",Counter(slots)),("quote",observed)):
        for side,k in (("asc",1),("desc",-1)):
            tag=name+"_"+side
            start=clock.now()
            controls[tag]=choose(scores,k)
            decisions[tag]=clock.timing(start)
    controls["full"]=options[0]
    previous=json.loads((r.HERE/"selection.json").read_bytes())["results"]["0"]
    start=clock.now()
    charges,ledger,live_times=measure(blocks,workers,controls,truth)
    replay=clock.timing(start)
    check(charges["original"]==previous["original"][0])
    check(previous["cold"]==charges["full"]==min(charges.values()))
    witness_result=witness.witness()
    table=cost_table(controls,charges,posted)
    check(files==hashes())
    observations=dict(quote_values=len(observed),owner_records=3*len(observed),
                       protocol=posted,bootstrap_each=sum(map(len,blocks.values())),
                       telemetry_each=p.TRACE.size*w.DEVICES,runs=4,roster=len(slots))
    return dict(files=files,probe=observations,controls=table,live=ledger,
                witness=witness_result),dict(material=preparation,probes=probes,decisions=decisions,
                replay=replay,live=live_times,total=clock.timing(stamp))


if __name__=="__main__":
    check(len(sys.argv)==4)
    t.s.m.p.emit(*run(*map(Path,sys.argv[2:])),Path(sys.argv[1]))
