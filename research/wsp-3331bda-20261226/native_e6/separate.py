"""Follow-up evaluation of the fixed unequal bias edit."""
import argparse
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
from pathlib import Path
import json
import time
import study as s
import envelope as env

EVAL=(510213756,2048)


def plan(p):
    g=s.g
    _,plans,_=g.plan(p)
    memo=s.inventory(p)
    counts=Counter()
    cache={}
    for key,(_,state,row) in memo.items():
        if row is None:
            continue
        k,safe,a,b=row
        result,q=s.choose(SELECTED,p,state)
        cache[key]=result
        counts["rows"]+=1
        counts["safe_switch"]+=safe and result==b
        counts["unsafe_change"]+=not safe and result!=a
        counts["different_continuation"]+=result not in (a,b)
    # Reuse two score slots. The original deterministic and full reductions
    # are not compared under these names.
    for slot in ("unguarded","deterministic"):
        chosen={}
        def visit(state):
            key=g.context.canonical(state)
            if key in chosen:
                return
            if key not in cache:
                cache[key]=s.choose(SELECTED,p,state)[0]
            a=cache[key]
            if slot=="deterministic":
                closed=memo[key][0]
                if a not in g.TERMINAL or closed!={a}:
                    a=plans["e6"][key]
            chosen[key]=a
            if a not in g.TERMINAL:
                for child in g.children(p,state,a):
                    visit(child)
        visit(s.ctx.initial(p))
        plans[slot]=chosen
    return p,plans,counts


def main():
    global SELECTED
    parser=argparse.ArgumentParser()
    parser.add_argument("--native",type=Path,required=True)
    parser.add_argument("--evidence",type=Path,required=True)
    args=parser.parse_args()
    s.load(args.native,args.evidence)
    g=s.g
    t=time.perf_counter()
    frozen=json.loads((s.HERE/"envelope.json").read_bytes())
    assert frozen["source_sha256"]==sha256(Path(env.__file__).read_bytes()).hexdigest()
    v=frozen["plan"]["minimizer"]
    assert v==[3,0,1477]
    SELECTED,receipt=env.actor(v)
    assert receipt==frozen["receipts"]["selected"]
    test=g.worlds.sample(*EVAL,"bias-test")
    previous=[(g.SEED,g.N),(g.ex.SEEDS["train"],g.ex.TRAIN_N),(g.ex.SEEDS["test"],g.ex.TEST_N),
              s.FIT,s.TEST]
    prior=[p for seed,n in previous for p in g.worlds.sample(seed,n,"prior")]
    key=lambda p:g.context.canonical({k:p[k] for k in g.worlds.DOMAIN})
    assert len(set(map(key,test)))==len(test)
    assert not set(map(key,prior)).intersection(map(key,test))
    with ProcessPoolExecutor(3) as pool:
        plans=list(pool.map(plan,test,chunksize=16))
    seal=sha256()
    counts=Counter()
    for p,actions,record in plans:
        seal.update((g.context.canonical([p,actions])+"\n").encode())
        counts.update(record)
    with ProcessPoolExecutor(3,initializer=g.eval_init) as pool:
        scored=list(pool.map(g.score,plans,chunksize=16))
    metrics,checks,_=g.analyze([r for r,_ in scored])
    for tab in (metrics,checks):
        for w in tab.values():
            w["selected"]=w.pop("unguarded")
            w["selected_guarded"]=w.pop("deterministic")
    reasons=["unpriced_search_and_validation"]
    if counts["unsafe_change"]:
        reasons.append("unsafe_change")
    for law in g.ex.LAWS:
        if checks[law]["selected"]["mean_drop"]:
            reasons.append(law+"_mean_decline")
        delta=metrics[law]["selected"]["delta"]
        if delta["pooled_CVaR95"]>0:
            reasons.append(law+"_worse_tail")
        if delta["J"]<=0:
            reasons.append(law+"_no_objective_improvement")
    delta=s.np.zeros((3,49))
    delta[:,48]=-s.np.array(v)/s.SCALE
    artifact,r=g.codec.apply(g.E6,delta,s.F(5,8))
    assert r==receipt and g.codec.restore(artifact,g.E6,r)==g.E6
    print(json.dumps(dict(metrics=metrics,checks=checks,counts=counts,
               test=EVAL,policy_sha256=seal.hexdigest(),selected=v,receipt=receipt,
               restored=True,rejection_reasons=reasons,production_adopted=False,
               score_cpu_seconds=sum(t for _,t in scored),wall_seconds=time.perf_counter()-t,
               source_sha256=sha256(Path(__file__).read_bytes()).hexdigest(),
               protocol_sha256=sha256((s.HERE/"TRIPLE_PROTOCOL.md").read_bytes()).hexdigest()),
               sort_keys=True,indent=2,allow_nan=False))


if __name__=="__main__":
    main()
