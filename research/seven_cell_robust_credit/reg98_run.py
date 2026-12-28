"""Track appends and reloads separately from fresh Adam replays and exact maps."""
from collections import Counter
from time import process_time_ns as now
from pathlib import Path
import sys,json
import numpy as np
from lineage_source import check,digest,wire
from reg93_memory import key_digest,restore,encode
from reg93_run import reference
from reg93_edit import design
from reg94_gate import load,certificate,bounds
from reg95_core import train,gaps
from reg98_core import STAGES,FRESH,KNOWN,sample,matrix,update,state


def verify(model,group,fn):
    c=restore(model)
    check(c.supports=={key_digest(k):[s] for k,v,s in group})
    check(c.lineage_sources==sorted(s for k,v,s in group))
    check(c.read("unwritten")["abstain"]=="outside-written-support")
    x=matrix([key_digest(k) for k,v,s in group])
    check(np.array_equal(encode([k for k,v,s in group],64),x[:,:64]))
    scores=design(c,group)@np.vstack((c.B,c.b))
    gap=float(gaps(scores,np.array([c.catalog.index(v) for k,v,s in group])).min())
    old=new=0
    for i,(k,v,s) in enumerate(group):
        result=c.read(k)
        check(result["support_ids"]==[s])
        if result["abstain"] is None and result["value"]==v:
            if len(group)==24 or i<len(group)-8:
                old+=1
            else:
                new+=1
    gate=certificate(fn,c,group)
    hit,qualified,match=map(sum,zip(*(v for v in gate["counts"] if v),strict=True))
    return c,[old,new,hit,qualified,match,gate["mac"],gate["pairs"],gate["peak"],round(gap*1.e6)]


def passed(item,n):
    return item is not None and sum(item[:2])==n and item[2:5]==[n]*3 and item[-1]>0


def single(seed,fn,clock):
    rows=sample(seed)
    parent=restore(train(rows[:24],seed,8))
    original=parent.to_bytes()
    trial=other=parent
    records=[]
    pins=[]
    ok=True
    for i,n in enumerate(STAGES):
        all_rows=rows[:n]
        incoming=rows[n-8:n] if i else all_rows
        before=trial.to_bytes() if trial else None
        old=other.parameters_digest()
        order=("trial","adam","exact")
        rotate=(seed+i)%3
        m=None
        for name in order[rotate:]+order[:rotate]:
            if name=="adam" and not i:
                continue
            t=now()
            if name=="trial":
                if trial is not None:
                    m,stats=update(trial,incoming,seed,not i)
                else:
                    stats={"reason":"prior"}
            elif name=="adam":
                other=train(all_rows,seed,8,other)
            else:
                exact=reference(all_rows)
            clock["convert" if name=="trial" and not i else name]+=now()-t
        table=json.loads(exact)
        check(len(table)==n and all(table[k]==[v,[s]] for k,v,s in all_rows))
        if trial is not None:
            check(trial.to_bytes()==before)
        if m is not None:
            rec=m.training_receipt
            check(rec["state"]==state(m) and rec["parent_parameters"]==trial.parameters_digest())
            check(m.catalog[:len(trial.catalog)]==trial.catalog)
            check(np.array_equal(m.A[:,3:],trial.A[:,3:]) and np.array_equal(m.a[3:],trial.a[3:]))
            check(rec["examples_seen"]==len(incoming) and rec["rows"]==n)
            t=now()
            trial,x=verify(m,all_rows,fn)
            clock["trial_verify"]+=now()-t
            if not passed(x,n):
                trial=None
        else:
            trial=x=None
        if i:
            check(other.training_receipt["parent_parameters"]==old)
            check(other.training_receipt["examples_seen"]==400*n)
        t=now()
        other,y=verify(other,all_rows,fn)
        clock["adam_verify"]+=now()-t
        ok=ok and passed(x,n)
        pins.append([state(trial) if trial else None,state(other),digest(table)])
        records.append([n,stats,x,y])
    check(parent.to_bytes()==original)
    refused=False
    if trial is not None:
        before=trial.to_bytes()
        result,info=update(trial,rows[64:],seed)
        refused=result is None and info=={"reason":"capacity"} and trial.to_bytes()==before
        check(all(trial.read(k)["abstain"]=="outside-written-support" for k,v,s in rows[64:]))
    return [seed,int(ok and refused),int(refused),digest(pins),records]


def run(folder):
    handles=[]
    fn=load(folder,handles)
    out={"boundary":bounds(*fn)}
    clocks={}
    for key,seeds in (("known",KNOWN),("fresh",FRESH)):
        timing=Counter()
        results=[single(seed,fn,timing) for seed in seeds]
        for j in range(0,len(results),32):
            with Path(f"reg98_{key}{j//32}.json").open("xb") as f:
                f.write(wire(results[j:j+32]))
        out[key]=dict(n=len(results),passes=sum(r[1] for r in results),refused=sum(r[2] for r in results),
                      failed=[r[0] for r in results if not r[1]],source=digest(results))
        clocks[key]=dict(timing)
    with Path("reg98_timing.json").open("xb") as f:
        f.write(wire(clocks))
    return out


if __name__=="__main__":
    sys.stdout.buffer.write(wire(run(Path(sys.argv[1]))))
