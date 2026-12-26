"""Check exact length equality, raw fee savings and paired gains at both evaluation resolutions."""
from collections import Counter
from fractions import Fraction as F
from hashlib import sha256
from pathlib import Path
from time import process_time_ns
import numpy as np

from ...dominance.bounds import resampled
from ...dominance.replay import models
from ...reproduce import require,read
from ...shared.train import parse,save
from ..coupled import assess
from ..schedule import profiles,compare
from ..study import HERE as OLD,exposed,fresh,compile_one,measure,keys,known,previous,first,old_worlds,check_prior
from .guard import choose

HERE = Path(__file__).parent


def new(impl,a,ex,prior):
    seen = sum(known(impl,a.latest).values(),[])+previous(impl)+old_worlds(impl)+first(impl)+ex+prior
    for k in ("admission","selection","portfolio"):
        seen.extend(impl.w.sample(int((HERE.parent.parent/k/"seed.txt").read_text(),16),4096,k))
    seed = (HERE/"seed.txt").read_text().strip()
    require(len(bytes.fromhex(seed))==16,"seed")
    worlds = impl.w.sample(int(seed,16),4096,"duration")
    r = check_prior(impl,a.ls,a.v2,a.v3,worlds)
    r["extra"] = len(seen)
    r["common"] += len(keys(impl,seen)&keys(impl,worlds))
    require(r==dict(previous=656,extra=22432,unique=4096,common=0),"complete conditions")
    return worlds,dict(overlap=r,seed=seed)


def report(items,summary,verify):
    out = measure(items,summary,True)
    pre,post = ([r[k] for r in items] for k in ("swap","proposed"))
    require(all(x["calls"]==y["calls"] for x,y in zip(pre,post,strict=True)),"call equality")
    out["changes"]["no_strict_mean_gain"] = sum(a is not b and a["mean"]<=b["mean"]
                                               for a,b in zip(post,pre,strict=True))
    if not verify:
        n = len(items)
        rng = np.random.Generator(np.random.PCG64(202612261219))
        changes = []
        for _ in range(8):
            w = rng.multinomial(n,np.full(n,1/n),size=500)/n
            changes.extend(resampled(post,w)["J"]-resampled(pre,w)["J"])
        out["paired"] = np.quantile(changes,[.025/4,1-.025/4]).tolist()
        out["passed"] = all(out["checks"].values()) and out["paired"][0]>0
    return out


def panel(assets,worlds,previous_result,clock):
    ctx,actor,own,_,model,extra,_,impl,_ = assets
    accepted,paths = Counter(),Counter()
    counts = {k:Counter() for k in ("parent","parent_cut","swap","used")}
    work = []
    before,after = sha256(),sha256()
    for p in worlds:
        t = process_time_ns()
        z = compile_one(ctx,actor,p,counts,Counter(),False)
        before.update(ctx.canonical([p,z]).encode())
        clock["original"] += process_time_ns()-t
        t = process_time_ns()
        reason,z["proposed"] = choose(ctx,p,z["swap"],z["proposed"])
        clock["guard"] += process_time_ns()-t
        accepted[reason] += 1
        if reason=="used":
            a,b = [profiles(ctx,p,z[k]) for k in ("swap","proposed")]
            paths.update(compare(a,b))
        after.update(ctx.canonical([p,z]).encode())
        work.append(z)
    if previous_result:
        lock = read(OLD,previous_result)
        require(before.hexdigest()==lock["trace"] and counts==lock["counts"],"old schedule")
    print("fixed",len(work),accepted,flush=True)
    scores = {}
    for mode in ("learned","independent"):
        t = process_time_ns()
        law = own if mode=="learned" else impl.context.load_independent(extra,model["n_grid"])
        items = [assess(ctx,p,law,model,z) for p,z in zip(worlds,work,strict=True)]
        scores[mode] = both = {}
        for kind,raw in zip(("separate","coupled"),zip(*items,strict=True),strict=True):
            both[kind] = report(raw,impl.w.summary,bool(previous_result))
            require(both[kind]["changes"]["changed"]==accepted["used"],"edits")
            print(mode,kind,both[kind]["checks"],flush=True)
        clock[mode] += process_time_ns()-t
    result = dict(worlds=len(worlds),reasons=accepted,paths=paths,trace=after.hexdigest(),law=scores,
                  previous=before.hexdigest(),fallback_charge=counts["used"]["fallback"])
    if previous_result is None:
        result["passed"] = all(q["passed"] for s in scores.values() for q in s.values())
    return result


def run(verify):
    a = parse()
    clock = Counter()
    source = {k:sha256((HERE/k).read_bytes()).hexdigest() for k in (
        "PLAN.md","PROOF.md","study.py","run.py","guard.py","test_guard.py","../coupled.py",
        "../study.py","../schedule.py","../results.json","../exposed.json")}
    with models(a) as (assets,_):
        impl = assets[-2]
        ex,_ = exposed(impl,a)
        prior,_ = fresh(impl,a)
        if verify:
            results = [panel(assets,z,k,clock) for z,k in ((ex,"exposed.json"),(prior,"results.json"))]
            save(a.out,"exposed.json",dict(source=source,panels=results))
        else:
            require(read(HERE,"exposed.json")["source"]==source,"source")
            worlds,record = new(impl,a,ex,prior)
            save(a.out,"results.json",dict(record,**panel(assets,worlds,None,clock),
                                           source=source,adoptions=0,payments=0))
        save(a.out,"time.json",clock)


if __name__=="__main__":
    run(True)
