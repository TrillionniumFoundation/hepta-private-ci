"""Post hoc delayed feedback replay of locked forecasts. No current target enters the pool."""
from pathlib import Path
from collections import Counter
from hashlib import sha256
import base64
import json
import sys
import zlib

from reg64_score import calendar,read,check,wire,digest,commitments,rebuild,rnd,PIN
from reg67_pool import Pool,U,W,load

NAMES=("gate","rate_same","markov_same","reset","never","always","half","last")


def schedule(log,clock):
    # None means that the lane is idle. A previous result is consumable only after its update.
    pending=[]
    steps=[]
    events=[]
    for rid,details in log:
        now=clock[rid]["created_at"]
        completed=[]
        for lane,last in enumerate(pending):
            if last is not None and clock[last]["updated_at"]<now:
                completed.append((lane,last))
                pending[lane]=None
        if None not in pending:
            pending.append(None)
        lane=pending.index(None)
        pending[lane]=rid
        steps.append((rid,completed,lane))
        events.append([rid,lane,completed])
    # Each running interval is closed at its updated_at. Equal seconds still overlap.
    peak=max(sum(clock[other]["created_at"]<=clock[rid]["created_at"]<=clock[other]["updated_at"]
                 for other,_ in log) for rid,_ in log)
    check(peak==len(pending))
    return steps,[(i,r) for i,r in enumerate(pending) if r is not None],peak,digest(events)


def simulate(log,clock,outcomes,fns):
    steps,tail,peak,pin=schedule(log,clock)
    learners=[Pool(fns,NAMES) for _ in range(peak)]
    ids=[None]*peak
    history=[]
    cost=0
    def finish(available):
        for j,old in available:
            check(ids[j]==old)
            learners[j].observe(int(outcomes[old]=="success"))
            ids[j]=None
    for (target,record),(rid,available,j) in zip(log,steps,strict=True):
        check(target==rid)
        finish(available)
        check(ids[j] is None)
        s=record["methods"]
        scores={name:rnd(s[name][0],U) for name in NAMES}
        check(max(s[n][1] for n in NAMES)==s["gate"][1])
        q=learners[j].propose(scores)
        ids[j]=rid
        cost+=s["gate"][1]
        history.append([rid,j,q,digest(scores)])
    finish(tail)
    check(all(v is None for v in ids))
    check(sum(m.round for m in learners)==len(log))
    losses=[sum(m.loss[i] for m in learners) for i in range(1+len(NAMES))]
    check(losses[0]==sum((v-int(outcomes[r]=="success")*U)**2 for r,_,v,_ in history))
    unit=len(log)*U**2
    den=10**12
    return dict(n=len(log),peak=peak,load=[m.round for m in learners],input_groups=cost,
                lanes=pin,trace=digest(history),last_q16=history[-1][2],first_q16=history[0][2],
                weights=[m.weights for m in learners],scale=den,total_ticks=losses,
                brier={n:rnd(den*v,unit) for n,v in zip(("mix",*NAMES),losses,strict=True)},
                paid=rnd(den*(losses[0]+cost*3*(1<<14)),unit))


def main(folder):
    clock=calendar()
    index={r["id"]:r for r in clock}
    ys=read("reg64_outcomes.json")
    check(digest(ys)==read("reg64_receipt.json")["conclusion_vector_sha256"])
    table=zlib.decompress(base64.b64decode(read("reg63_table.json")["data"],validate=True))
    check(sha256(table).hexdigest()==PIN)
    records=rebuild(clock,ys,table)
    check(commitments(records)==read("reg64_lock.json"))
    outcomes={r["id"]:y for r,y in zip(clock,ys,strict=True)}
    fns=load(folder)
    out={}
    for workflow,v in records.items():
        out[workflow]=simulate(v,index,outcomes,fns)
        # Counterfactual terminal label: a lane has no opportunity to send a later forecast.
        rid=v[-1][0]
        alternative={**outcomes,rid:"success" if outcomes[rid]!="success" else "failure"}
        other=simulate(v,index,alternative,fns)
        check(other["trace"]==out[workflow]["trace"] and other["weights"]!=out[workflow]["weights"])
    return out


if __name__=="__main__":
    sys.stdout.buffer.write(wire(main(Path(sys.argv[1]))))
