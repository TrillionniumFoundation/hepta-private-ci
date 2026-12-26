"""Produce ordered evidence, then discard the trial-level bits."""
from collections import Counter
from fractions import Fraction as F
from hashlib import sha256
from pathlib import Path
from statistics import median
from time import perf_counter_ns
import sys
import numpy as np
from ..trace import (act,extra,sample_edge,outcome,check,derive,seed_at,read,
                     frozen,dump,digest_keys)
from ..evaluate import locked_params
from .evidence import RULES,CELLS,TASKS,FRAME,wire,decode,report,decisions

LOC = Path(__file__).resolve().parent
GROUP = ("reference","alternative")
REPS = 128
SOURCES = ("PLAN.md","evidence.py","stream.py","future.py","test_regime.py")


def programs():
    return {k:sha256((LOC/k).read_bytes()).hexdigest() for k in SOURCES}


def execute(ctx,actor,public,state,w,choice,embedding,z,reference):
    # The reference is a fresh Oracle over the actor's fixed deployment tables.
    # Neither the selected environment nor its posterior enters this routine.
    check(choice in (4,5) and w.size==61)
    x=np.r_[embedding,extra(public,state)]
    proposal=float(actor.sigmoid(z+x@w))
    return proposal,reference.posterior(state)


def interaction(assets,law,public,w,rng,counts,clock):
    ctx,actor,own,_=assets
    state=ctx.initial(public)
    simulator=ctx.Oracle(public,law,actor.confusion)
    while True:
        choice,h,z,_=act(actor,ctx,public,state)
        counts["calls"]+=1
        if choice in (0,4,5):
            start=perf_counter_ns()
            reference=ctx.Oracle(public,own,actor.confusion)
            proposal,p=execute(ctx,actor,public,state,w,choice,h,z,reference)
            clock["forecast_ns"]+=perf_counter_ns()-start
            target=int(F(float(rng.random()))<F(simulator.posterior(state)))
            success=bool(choice-4==target)
            counts["success"]+=int(success)
            counts["submitted"]+=1
            return report(proposal,p,int(outcome(choice,success)))
        due=ctx.due_request(public,state,choice)
        event=None
        if due is not None:
            pred=simulator.belief(state)@simulator.transitions[state["tick"]]@simulator.emissions[due-1]
            f=public["failure_probability"]
            weights=[F(float(f)),*(F(float((1-f)*u)) for u in pred)]
            check(abs(float(sum(weights))-1)<1.e-11)
            j=sample_edge(weights,rng)
            event=dict(observation_tick=due)
            if j:
                event["observation"]=j-1
            else:
                event["failure"]=True
        state=ctx.successor(public,state,choice,event)


def stream(w,assets,law,weights,seed,tag):
    start=perf_counter_ns()
    counts,clock=Counter(),Counter()
    publics=w.sample(derive(seed,tag),TASKS,tag)
    rng=np.random.default_rng(derive(seed,tag+"/replies"))
    values=[interaction(assets,law,p,weights,rng,counts,clock) for p in publics]
    t=perf_counter_ns()
    raw=wire(values)
    hits=decisions(raw)
    clock["encode_consume_ns"]=perf_counter_ns()-t
    check(decode(raw)==values and len(raw)==2560)
    clock["wall_ns"]=perf_counter_ns()-start
    return dict(counts=dict(counts),tasks=digest_keys(publics),
                frame=sha256(raw).hexdigest(),hits=hits),dict(clock)


def shard(src,path,out,weights,j):
    check(0<=j<8)
    seed=seed_at(LOC/"history.txt")
    impl,model,assets,other=frozen(src,path,True)
    fit,models=locked_params(weights)
    check(seed!=fit["seed"] and seed!=seed_at(LOC.parent/"test.txt"))
    delta=models["d61_n16384_direct"]
    data={}
    clocks={}
    for k,law in zip(GROUP,(assets[2],other),strict=True):
        for i in range(j,REPS,8):
            tag=f"{k}/{i}"
            data[tag],clocks[tag]=stream(impl.w,assets,law,delta,seed,tag)
        print(k,j,flush=True)
    dump(out/f"history-{j}.json",dict(seed=seed,pins=programs(),data=data))
    dump(out/f"cost-{j}.json",clocks)


def collect(out):
    seed=seed_at(LOC/"history.txt")
    data,clocks={},{}
    for j in range(8):
        reports=read(out,f"history-{j}.json")
        check(reports["seed"]==seed and reports["pins"]==programs())
        data.update(reports["data"])
        clocks.update(read(out,f"cost-{j}.json"))
    check(len(data)==len(clocks)==REPS*2)
    check(len(set(r['tasks'] for r in data.values()))==REPS*2)
    result=dict(seed=seed,pins=programs(),logical_bytes=FRAME.size*TASKS,
                cases=REPS,production=False,network=False)
    times={}
    for k in GROUP:
        tags=[f"{k}/{i}" for i in range(REPS)]
        hits={r:[data[q]["hits"][r] for q in tags] for r in RULES}
        aggregates=sum((Counter(data[q]["counts"]) for q in tags),Counter())
        check(aggregates["submitted"]==REPS*TASKS)
        result[k]=dict(counts=dict(aggregates),positions=hits,
                       switches={r:sum(v>0 for v in a) for r,a in hits.items()},
                       frames=sha256("".join(data[q]["frame"] for q in tags).encode()).hexdigest(),
                       tasks=sha256("".join(data[q]["tasks"] for q in tags).encode()).hexdigest())
        times[k]={m:dict(sum_ns=sum(clocks[q][m] for q in tags),
                         median_ns=median(clocks[q][m] for q in tags)) for m in clocks[tags[0]]}
    dump(out/"history.json",result)
    dump(out/"cost.json",times)


if __name__=="__main__":
    if len(sys.argv)==2:
        collect(Path(sys.argv[1]))
    else:
        src,path,out,weights,j=sys.argv[1:]
        shard(*map(Path,(src,path,out,weights)),int(j))
