"""Pathwise reduction on E6, never using a response law to choose a schedule."""
from collections import Counter
from fractions import Fraction as F
from hashlib import sha256
from pathlib import Path
from time import process_time_ns
import numpy as np

from ..bias_overlap import keys,known
from ..admission.flow import first
from ..causal.tree import compile_e6
from ..coalition.exposed import old_worlds
from ..dominance.bounds import bounds,gates,interval,resampled
from ..dominance.replay import models,previous
from ..dominance.score import evaluations
from ..reproduce import read,require
from ..shared.train import parse,save
from ..stopping.evaluate import sample as exposed
from ..writeback.study import check_prior
from .schedule import reduce,plan,profiles,compare,materialize

HERE = Path(__file__).parent
OLD = HERE.parent/"stopping"


def fresh(impl,a):
    seen,_ = exposed(impl,a)
    all_old = sum(known(impl,a.latest).values(),[])+previous(impl)+old_worlds(impl)+first(impl)+seen
    for k in ("admission","selection","portfolio"):
        all_old.extend(impl.w.sample(int((HERE.parent/k/"seed.txt").read_text(),16),4096,k))
    seed = (HERE/"seed.txt").read_text().strip()
    require(len(bytes.fromhex(seed))==16,"seed")
    worlds = impl.w.sample(int(seed,16),2048,"essential")
    result = check_prior(impl,a.ls,a.v2,a.v3,worlds)
    result["extra"] = len(all_old)
    result["common"] += len(keys(impl,all_old)&keys(impl,worlds))
    require(result==dict(common=0,previous=656,extra=20384,unique=2048),"old worlds")
    return worlds,dict(overlap=result,seed=seed)


def compile_one(ctx,actor,p,counts,clock,exhaust):
    t = process_time_ns()
    raw,cut,cheap,stat = compile_e6(ctx,actor,p)
    clock["original_controls"] += process_time_ns()-t
    t = process_time_ns()
    graph = reduce(raw)
    candidate = plan(p,graph)
    clock["reduce_plan"] += process_time_ns()-t
    t = process_time_ns()
    counts["parent"].update(stat)
    picks = dict(parent=raw,parent_cut=cut,swap=cheap)
    profiles_by_tree = {}
    def get(z):
        if z not in profiles_by_tree:
            profiles_by_tree[z] = profiles(ctx,p,z)
        return profiles_by_tree[z]
    require(all(reduce(z)==graph for z in (*picks.values(),candidate)),"terminal graph")
    ideal = get(candidate)
    for k,z in picks.items():
        rows = get(z)
        q = compare(rows,ideal)
        counts[k].update(q)
        counts[k].update(older_paths=len(rows),new_paths=len(ideal),
                         differs=int(z!=candidate),faster=int(q["earlier"]>0),
                         discount=int(q["cheaper"]>0),strict_read=int(q["fewer"]>0))
        if exhaust:
            a,b = materialize(rows),materialize(ideal)
            require(all(u[0]==v[0] for u,v in zip(a,b,strict=True)),"materialized action")
            for s,j in (("earlier",1),("cheaper",2),("paid_less",3),("fewer",4)):
                require(sum(u[j]>v[j] for u,v in zip(a,b,strict=True))==q[s],"split "+s)
    status = compare(get(cheap),ideal)
    picks["proposed"] = cheap if status["paid_more"] else candidate
    actual = compare(get(cheap),get(picks["proposed"]))
    counts["used"].update(actual)
    counts["used"].update(fallback=int(bool(status["paid_more"])),changes=int(cheap!=picks["proposed"]),
                          saving=int(bool(actual["earlier"] or actual["paid_less"])))
    clock["verify"] += process_time_ns()-t
    return picks


def measure(records,summary,verify):
    rows = {k:[r[k] for r in records] for k in records[0]}
    box = {k:bounds(r,summary) for k,r in rows.items()}
    numbers = {k:interval(b,summary) for k,b in box.items()}
    a,b = rows["swap"],rows["proposed"]
    checks = gates(box["swap"],box["proposed"])
    def J(r):
        return summary.metrics(r["payoff"],r["calls"],F(1))["J"]
    delta = Counter()
    for x,y in zip(a,b,strict=True):
        if x is not y:
            delta.update(changed=1,mean_up=int(y["mean"]>x["mean"]),mean_down=int(y["mean"]<x["mean"]),
                         calls_up=int(y["calls"]>x["calls"]),calls_down=int(y["calls"]<x["calls"]),
                         J_up=int(J(y)>J(x)),J_down=int(J(y)<J(x)))
    for name,key in (("calls","calls"),("mean","mean"),("risk","payoff")):
        if all(x[key]==y[key] for x,y in zip(a,b,strict=True)):
            checks[name] = True
    out = dict(values=numbers,changes=delta,checks=checks)
    if not verify:
        rng = np.random.Generator(np.random.PCG64(202612261123))
        n = len(a)
        gains = []
        for _ in range(8):
            sample = rng.multinomial(n,np.full(n,1/n),size=500)/n
            gains.extend(resampled(b,sample)["J"]-resampled(a,sample)["J"])
        q = np.quantile(gains,[.025/2,1-.025/2]).tolist()
        out.update(paired=q,passed=all(checks.values()) and q[0]>0)
    return out


def run(verify):
    a = parse()
    with models(a) as (assets,_):
        ctx,actor,own,_,model,extra,_,impl,_ = assets
        sources = {s:sha256((HERE/s).read_bytes()).hexdigest() for s in
                   ("PLAN.md","PROOF.md","schedule.py","study.py","test_schedule.py","run.py",
                    "../stopping/results.json","../causal/tree.py","../dominance/bounds.py")}
        if not verify:
            require(sources==read(HERE,"exposed.json")["source"],"lock")
        worlds,record = (exposed if verify else fresh)(impl,a)
        clock = Counter()
        counts = {k:Counter() for k in ("parent","parent_cut","swap","used")}
        trees = []
        digest = sha256()
        for i,p in enumerate(worlds):
            picks = compile_one(ctx,actor,p,counts,clock,i%128==0)
            trees.append(picks)
            digest.update(ctx.canonical([p,picks]).encode())
        print("compiled",counts["used"],flush=True)
        law = {}
        for mode in ("learned","independent"):
            t = process_time_ns()
            oracle = own if mode=="learned" else impl.context.load_independent(extra,model["n_grid"])
            records = [evaluations(ctx,p,oracle,model,z) for p,z in zip(worlds,trees,strict=True)]
            law[mode] = report = measure(records,impl.w.summary,verify)
            if verify:
                old = read(OLD,"results.json")["law"][mode]["values"]
                for k in ("parent","parent_cut"):
                    require(report["values"][k]==old[k],"old law")
            print(mode,report["changes"],flush=True)
            clock[mode] = process_time_ns()-t
        result = dict(record,source=sources,trace=digest.hexdigest(),counts=counts,law=law,adoptions=0)
        if not verify:
            result.update(passed=counts["used"]["saving"]>0 and all(v["passed"] for v in law.values()))
        save(a.out,"exposed.json" if verify else "results.json",result)
        save(a.out,"time.json",clock)


if __name__=="__main__":
    run(True)
