"""Only fitted transition law and frozen classifiers are available to the router."""
from collections import Counter
from fractions import Fraction as F
from hashlib import sha256
import numpy as np
from ..bias_overlap import keys,known
from ..causal.tree import compile_e6,END
from ..reproduce import require,read
from ..shared.train import parse,save
from ..writeback.study import check_prior,timed
from .bounds import bounds,interval,resampled,gates
from .replay import HERE,models,previous
from .score import evaluations,preferred,eligible

ARMS = ("cells8","cells1","mean_local","bias_g2","adam")
TARGET = "cells8"


def terminal(ctx,actor,p):
    state = ctx.initial(p)
    q = actor.predict(p,state)["q"]
    return max((j for j in END if ctx.legal(p,state)[j]),key=q.__getitem__),()


def choose(w,rows):
    b,x = rows["base"],rows[TARGET]
    routes = {k:k if preferred(b,y) else "base" for k,y in rows.items() if k!="base"}
    routes["base"] = "base"
    routes["always"] = TARGET
    routes["mean_only"] = TARGET if eligible(b,x) else "base"
    improve = x["calls"]<=b["calls"] and w.pool([x],F(1))["J"]>w.pool([b],F(1))["J"]
    routes["local_J"] = TARGET if improve else "base"
    return routes


def prepare(ctx,actor,own,model,actors,w,panel,clock):
    choices,seal,plans,used = [],sha256(),[],Counter()
    trained = {k:actors[k] for k in ARMS}
    for i,p in enumerate(panel):
        trees = {}
        for k,v in dict(base=actor,**trained).items():
            trees[k] = timed(clock,"build_"+k,compile_e6,ctx,v,p)[2]
        trees["immediate"] = timed(clock,"terminal",terminal,ctx,actor,p)
        pmfs = timed(clock,"fitted_pmf",evaluations,ctx,p,own,model,trees)
        routes = timed(clock,"compare",choose,w,pmfs)
        seal.update(ctx.canonical([p,trees,routes]).encode())
        choices.append({k:pmfs[h] for k,h in routes.items()})
        plans.append({k:trees[h] for k,h in routes.items()})
        for k,v in routes.items():
            used[k] += int(trees[v]!=trees["base"])
        if i%256==255:
            print("planned",i+1,flush=True)
    return choices,plans,used,seal.hexdigest()


def shifts(w,y,ref):
    diff = []
    for x,b in zip(y,ref,strict=True):
        p,q = w.pool([x],F(1)),w.pool([b],F(1))
        diff.append({k:p[k]-q[k] for k in ("mean","calls","pooled_CVaR95","J")})
    return {k:dict(down=sum(z[k]<0 for z in diff),up=sum(z[k]>0 for z in diff),
                   smallest=float(min(z[k] for z in diff)),largest=float(max(z[k] for z in diff)))
            for k in diff[0]}


def compare(w,outcomes):
    n = len(outcomes)
    rng = np.random.default_rng(20261225044)
    weights = rng.multinomial(n,np.full(n,1/n),size=4000)/n
    rows = {k:[r[k] for r in outcomes] for k in outcomes[0]}
    intervals = {k:bounds(q,w.summary) for k,q in rows.items()}
    point = {k:interval(box,w.summary) for k,box in intervals.items()}
    boot = {k:resampled(q,weights) for k,q in rows.items()}
    def contrast(a,b):
        return {k:np.quantile(arr-boot[b][k],[.025,.975]).tolist() for k,arr in boot[a].items()}
    against = {k:contrast(TARGET,k) for k in rows if k!=TARGET}
    base = {k:contrast(k,"base") for k in rows if k!="base"}
    checks = {k:gates(intervals["base"],intervals[k]) for k in base}
    return dict(points=point,from_base=base,primary_minus=against,checks=checks,
                shifts={k:shifts(w,y,rows["base"]) for k,y in rows.items() if k!="base"},
                passed=all(checks[TARGET].values()) and against["base"]["J"][0]>0)


def study(a,assets,clock):
    ctx,actor,own,_,model,extra,actors,impl,_ = assets
    w = impl.w
    raw = bytes.fromhex((HERE/"seed.txt").read_text())
    require(len(raw)==16,"seed")
    panel = w.sample(int.from_bytes(raw,"big"),1024,"dominance")
    overlap = check_prior(impl,a.ls,a.v2,a.v3,panel)
    old = sum(known(impl,a.latest).values(),[])+previous(impl)
    overlap["last_928"] = len(keys(impl,panel)&keys(impl,old))
    require(len(old)==928 and overlap["previous"]==656,"registered panels")
    fitted,plans,used,seal = timed(clock,"all_routes",prepare,ctx,actor,own,model,actors,w,panel,clock)
    print("all choices fixed",seal,flush=True)
    independent = impl.context.load_independent(extra,model["n_grid"])
    test = [timed(clock,"independent_pmf",evaluations,ctx,p,independent,model,trees)
            for p,trees in zip(panel,plans,strict=True)]
    checks = {k:timed(clock,"report_"+k,compare,w,values)
              for k,values in (("learned",fitted),("independent",test))}
    return dict(passed=all(m["passed"] for m in checks.values()),primary=TARGET,law=checks,
                changed=used,seed=raw.hex(),overlap=overlap,trace=seal,updates=0,adoptions=0,
                source={k:sha256((HERE/k).read_bytes()).hexdigest() for k in
                        ("PLAN.md","bounds.py","score.py","run.py","replay.py","../shared/lock.json",
                         "../shared/seed.txt","../shared/train.py","../causal/tree.py","exposed.json")})


if __name__=="__main__":
    args = parse()
    with models(args) as (assets,fit_ns):
        clock = Counter()
        result = timed(clock,"all",study,args,assets,clock)
        save(args.out,"results.json",result)
        save(args.out,"timing.json",dict(cpu_ns=clock,fit_cpu_ns=fit_ns))
