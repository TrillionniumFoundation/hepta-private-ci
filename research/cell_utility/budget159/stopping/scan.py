"""All changing intervals, with exact finite bounds on the pooled distribution."""
from collections import Counter
from fractions import Fraction as F
from hashlib import sha256
from time import process_time_ns
import numpy as np

from ..causal.tree import cut,expand
from ..dominance.bounds import bounds,gates,interval
from ..dominance.replay import models
from ..dominance.score import evaluations
from ..reproduce import read,require
from ..shared.train import material,parse,save
from .events import distance,scalar
from .forest import HERE,collect

KEYS = ("mean","calls","pooled_CVaR95","J")


def compare(base,x):
    state = gates(base,x)
    for k,metric in (("calls","calls"),("mean","mean"),("risk","pooled_CVaR95"),("J","J")):
        lo,hi = x[metric]
        a,b = base[metric]
        if not state[k]:
            if k in ("calls","risk"):
                require(lo>b,"unresolved "+k)
            elif k=="mean":
                require(hi<a,"unresolved mean")
            else:
                require(hi<=a,"unresolved J")
    return state


def best(pairs):
    k,x = max(pairs,key=lambda t:(t[1]["J"][0],-t[0]))
    for j,y in pairs:
        if j!=k:
            require(x["J"][0]>y["J"][1] or x["J"][0]==x["J"][1]==y["J"][0]==y["J"][1] and k<j,
                    "unresolved maximum")
    return k


def restore(a,assets,k):
    ctx,actor,_,_,_,_,_,impl,_ = assets
    raw = a.checkpoint.read_bytes()
    delta = np.zeros((3,49))
    delta[:,48] = -scalar(k)
    radius = F(read(a.v3,"PROTOCOL.json")["radius"])
    who,rec = material(impl,ctx,raw,delta,radius)
    initial = actor.network["b2"][:3]
    require(F(rec["squared"])==distance(initial,scalar(k)),"squared")
    require((initial-scalar(k)).tobytes()==who.network["b2"][:3].tobytes(),"saved words")
    return who,rec


def sweep(a,assets,clock):
    ctx,_,own,_,model,_,_,impl,worlds = assets
    summary = impl.w.summary
    t = process_time_ns()
    forest,start,events = collect(a,assets)
    clock["capture"] = process_time_ns()-t
    require(forest==read(HERE,"forest.json"),"parent forest")
    def grade(i,x):
        return evaluations(ctx,worlds[i],own,model,{0:x})[0]
    t = process_time_ns()
    rows = [grade(i,v) for i,v in enumerate(start)]
    clock["base"] = process_time_ns()-t
    baseline = bounds(rows,summary)
    stats = Counter()
    digest = sha256()
    all_scores = {0:baseline}
    eligible = {}
    for k in sorted(events):
        t = process_time_ns()
        for i,v in events[k]:
            rows[i] = grade(i,v)
        clock["new_rows"] += process_time_ns()-t
        t = process_time_ns()
        box = bounds(rows,summary)
        checks = compare(baseline,box)
        stats.update(checks)
        all_scores[k] = box
        if all(checks.values()):
            eligible[k] = box
        digest.update(str((k,[box[key] for key in KEYS])).encode("ascii"))
        clock["bounds"] += process_time_ns()-t
    keys = dict(parent=0,free=best(list(all_scores.items())),
                primary=best(list(eligible.items())) if eligible else 0)
    t = process_time_ns()
    models_out = {}
    for k in sorted(set(keys.values())):
        trees = start.copy()
        for u in sorted(events):
            if u<=k:
                for i,v in events[u]:
                    trees[i] = v
        actor,rec = restore(a,assets,k)
        clock["archive"] += process_time_ns()-t
        t = process_time_ns()
        actual = [expand(ctx,actor,p)[0] for p in worlds]
        require(actual==trees,"archived behavior")
        clock["real_actor"] += process_time_ns()-t
        t = process_time_ns()
        cuts = [cut(v) for v in actual]
        comp = bounds([grade(i,v) for i,v in enumerate(cuts)],summary)
        orig = all_scores[k]
        models_out[str(k)] = dict(t=scalar(k),raw=interval(orig,summary),compressed=interval(comp,summary),
                                  archive=rec,altered=sum(a!=b for a,b in zip(start,actual,strict=True)),
                                  trace=sha256(ctx.canonical(actual).encode()).hexdigest())
        clock["cut"] += process_time_ns()-t
        t = process_time_ns()
    sources = ("PLAN.md","CERTIFICATE.md","forest.json","forest.py","events.py","scan.py",
               "../dominance/score.py","../dominance/bounds.py","../shared/lock.json")
    return dict(controls=keys,archive=models_out,segments=len(all_scores),eligible=len(eligible),stats=stats,
                score_trace=digest.hexdigest(),source={k:sha256((HERE/k).read_bytes()).hexdigest() for k in sources},
                worlds=len(worlds),independent_reads_for_scoring=0)


if __name__=="__main__":
    a = parse()
    clock = Counter()
    with models(a) as (assets,_):
        result = sweep(a,assets,clock)
        print(result["controls"],result["eligible"],result["stats"],flush=True)
        save(a.out,"training.json",result)
        save(a.out,"cost.json",clock)
