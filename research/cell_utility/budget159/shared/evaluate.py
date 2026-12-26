"""Run unguarded original checkpoints first. Account for gated fallback separately."""
from collections import Counter
from fractions import Fraction as F
from hashlib import sha256
import tempfile
from pathlib import Path
from ..bias_overlap import keys,known
from ..causal.study import replay_tree
from ..causal.tree import cut,expand
from ..measure import bootstrap,passes,LAWS
from ..reproduce import require,read
from ..writeback.study import check_prior,timed
from .fit import safe
from .train import HERE,parse,save,train


def evaluate(a,assets,clock):
    ctx,actor,own,enum,model,extra,actors,impl,training = assets
    w = impl.w
    seed = bytes.fromhex((HERE/"seed.txt").read_text())
    require(len(seed)==16,"seed")
    public = w.sample(int.from_bytes(seed,"big"),256,"shared")
    prior = check_prior(impl,a.ls,a.v2,a.v3,public)
    old = sum(known(impl,a.latest).values(),[])
    prior["last_672"] = len(keys(impl,public)&keys(impl,old))
    prior["training"] = len(keys(impl,public)&keys(impl,training))
    programs = dict(e6=actor,**actors)
    stats = {k:Counter() for k in actors}
    plans,seal = [],sha256()
    for pub in public:
        trees = {}
        for k,policy in programs.items():
            trees[k],n = timed(clock,"trace_"+k,expand,ctx,policy,pub)
        trees["cut"] = cut(trees["e6"])
        for k in actors:
            ok = timed(clock,"gate_"+k,safe,trees["e6"],trees[k])
            changed = trees[k]!=trees["e6"]
            stats[k]["attempted"] += int(changed)
            stats[k]["fallback"] += int(not ok)
            stats[k]["verified_change"] += int(ok and changed)
            trees[k+"_safe"] = trees[k] if ok else trees["e6"]
        plans.append(trees)
        seal.update(impl.context.canonical([pub,trees]).encode())
    print("all decisions sealed",seal.hexdigest(),flush=True)
    independent = impl.context.load_independent(extra,model["n_grid"])
    counts = Counter()
    outcomes = {law:{k:[] for k in plans[0]} for law in LAWS}
    for i,(pub,trees) in enumerate(zip(public,plans,strict=True)):
        world = timed(clock,"world",w.prepare,ctx,actor,own,enum,pub,model,F(1),counts,False)
        _,law,post,_ = w.graph(ctx,actor,independent,enum,pub,model,world["states"])
        actions = dict(e6=w.actions(world,None,"e6"))
        for k,edited in actors.items():
            actions[k] = timed(clock,"full_actions",impl.real_actor.actions,world,edited,counts)
        for name,option in zip(LAWS,(None,(law,post)),strict=True):
            args = option or (world["law"],world["posterior"])
            out = outcomes[name]
            for k,t in trees.items():
                if k.endswith("_safe"):
                    source = k[:-5] if t==trees[k[:-5]] else "e6"
                    row = out[source][-1]
                else:
                    ref = actions.get(k)
                    row,_,_ = replay_tree(w,world,t,*args,ref)
                    if ref is not None:
                        require(row==w.evaluate(world,ref,option),"full evaluation")
                out[k].append(row)
                if k.endswith("_safe") or k=="cut":
                    base = out["e6"][-1]
                    require(row["calls"]<=base["calls"] and row["fees"]<=base["fees"] and
                            row["completion"]==base["completion"] and row["mean"]>=base["mean"],"unsafe")
        if i%16==15:
            print("checked",i+1,flush=True)
    metrics = {}
    for law,group in outcomes.items():
        exact = {k:w.pool(rows,F(1)) for k,rows in group.items()}
        scores = {k:{n:float(v) for n,v in rec.items()} for k,rec in exact.items()}
        wins = {k:{key:sum(r["mean"]<s["mean"] if key=="worse" else r["mean"]>s["mean"]
                          for r,s in zip(seq,group["e6"],strict=True)) for key in ("worse","better")}
                for k,seq in group.items()}
        compare = {}
        for suffix in ("","_safe"):
            target = "cells8"+suffix
            delta = {k:bootstrap(group[k],group[target]) for k in ("e6","adam"+suffix,"bias_g2"+suffix,
                     "cells1"+suffix,"cells2"+suffix,"cells4"+suffix,"mean_local"+suffix,"mean_active"+suffix,"cut")}
            gates = passes(exact[target],exact["e6"])
            compare[target] = dict(gates=gates,delta=delta,passed=all(gates.values()) and delta["e6"]["J"][0]>0)
        metrics[law] = dict(point=scores,mean_change=wins,comparison=compare)
    return dict(raw=all(m["comparison"]["cells8"]["passed"] for m in metrics.values()),
                guarded=all(m["comparison"]["cells8_safe"]["passed"] for m in metrics.values()),
                seed=seed.hex(),prior=prior,statistics=stats,reference=counts,metrics=metrics,
                trace=seal.hexdigest(),test_updates=0,adoptions=0)


if __name__=="__main__":
    args = parse()
    with tempfile.TemporaryDirectory(dir=args.out) as tmp:
        lock,timers,assets = train(args,Path(tmp))
        require(lock==read(HERE,"lock.json"),"checkpoint lock")
        clock = Counter()
        result = timed(clock,"all",evaluate,args,assets,clock)
    save(args.out,"results.json",result)
    save(args.out,"timing.json",dict(cpu_ns=clock,retrain_cpu_ns=timers))
