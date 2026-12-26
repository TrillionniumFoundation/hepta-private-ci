"""Fresh exact marginal accounting under a fitted-law, fixed routing rule."""
from collections import Counter
from hashlib import sha256
from time import process_time_ns
import numpy as np
from ..bias_overlap import keys,known
from ..causal.tree import compile_e6
from ..dominance.bounds import gates,resampled,interval,bounds
from ..dominance.replay import models,previous
from ..dominance.score import evaluations
from ..reproduce import read,require
from ..shared.train import parse,save
from ..writeback.study import check_prior
from .exposed import old_worlds
from .family import Family,route,solve_all,HERE
from .ledger import Ledger,attribution,LAST


def statistics(ledger,proxy,summary):
    boxes = ledger.totals()
    for j,rows in zip((0,LAST),ledger.rows,strict=True):
        require(boxes[j]==bounds(rows,summary),"primary aggregation")
    checks = gates(boxes[0],boxes[-1])
    rng = np.random.default_rng(20261225044)
    n = len(ledger.rows[0])
    intervals = []
    for _ in range(40):
        weights = rng.multinomial(n,np.full(n,1/n),size=100)/n
        a,b = (resampled(rows,weights) for rows in ledger.rows)
        intervals.append(b["J"]-a["J"])
    ci = np.quantile(np.concatenate(intervals),[.025,.975]).tolist()
    points = [interval(b,summary) for b in boxes]
    return dict(passed=all(checks.values()) and ci[0]>0,changes=ledger.changed,checks=checks,
                primary_J_interval=ci,primary_shifts=ledger.shifts,
                attribution=attribution([b["J"] for b in boxes],proxy)),points


def test(a,assets,actors,identity,clock):
    ctx,_,own,_,model,extra,_,impl,_ = assets
    engine = Family(ctx,actors)
    seed = bytes.fromhex((HERE/"seed.txt").read_text())
    require(len(seed)==16,"draw")
    public = impl.w.sample(int.from_bytes(seed,"big"),4096,"coalition")
    old = sum(known(impl,a.latest).values(),[])+previous(impl)+old_worlds(impl)
    overlap = check_prior(impl,a.ls,a.v2,a.v3,public)
    require(len(old)==1952 and overlap["previous"]==656,"previous")
    overlap["last_1952"] = len(keys(impl,public)&keys(impl,old))
    fitted,outside = Ledger(),Ledger()
    seal,decisions = sha256(),[]
    t = process_time_ns()
    for i,p in enumerate(public):
        trees = engine.trees(p)
        if i%128==0:
            for k in (0,LAST):
                require(compile_e6(ctx,actors[k],p)[:3]==trees[k],"actor audit")
        final,pmf = route(ctx,own,model,p,trees)
        b = final[0]
        choices = {j:x for j,x in enumerate(final) if x!=b}
        fitted.apply(b,choices,pmf,impl.w.summary)
        decisions.append((b,choices))
        seal.update(ctx.canonical([p,b,sorted(choices.items())]).encode())
        if (i+1)%512==0:
            print("selected",i+1,flush=True)
    clock["fitted"] = process_time_ns()-t
    print("seal",seal.hexdigest(),flush=True)
    t = process_time_ns()
    independent = impl.context.load_independent(extra,model["n_grid"])
    for p,(b,choices) in zip(public,decisions,strict=True):
        trees = {x:x for x in {b,*choices.values()}}
        pmf = evaluations(ctx,p,independent,model,trees)
        outside.apply(b,choices,pmf,impl.w.summary)
    require(fitted.changed==outside.changed,"route choice")
    clock["independent"] = process_time_ns()-t
    print("scored",flush=True)
    output,tables = {},{}
    for k,data in (("learned",fitted),("independent",outside)):
        t = process_time_ns()
        output[k],tables[k] = statistics(data,identity["proxy"],impl.w.summary)
        clock[k+"_report"] = process_time_ns()-t
    result = dict(primary=all(z["passed"] for z in output.values()),seed=seed.hex(),
                  counts=engine.allocations,trace=seal.hexdigest(),overlap=overlap,
                  actor_probes=64,law=output,adoptions=0,payments=0,
                  source={k:sha256((HERE/k).read_bytes()).hexdigest() for k in
                    ("checkpoints.json","exposed.json","family.py","ledger.py","exposed.py","run.py",
                     "PLAN.md","../dominance/score.py","../dominance/bounds.py","../shared/lock.json",
                     "../dominance/seed.txt","../../hia_online/rn64/learn/core.py")})
    return result,tables


if __name__=="__main__":
    args = parse()
    t = process_time_ns()
    with models(args) as (assets,_):
        actors,identity = solve_all(args,assets)
        require(identity==read(HERE,"checkpoints.json"),"immutable family")
        clock = Counter(rebuild=process_time_ns()-t)
        report,levels = test(args,assets,actors,identity,clock)
        save(args.out,"results.json",report)
        for law,table in levels.items():
            save(args.out,law+".json",table)
        save(args.out,"timing.json",dict(cpu_ns=clock))
