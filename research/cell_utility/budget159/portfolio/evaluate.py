"""Screen proposals under one law. Score all frozen choices under the second law last."""
from collections import Counter,defaultdict
from fractions import Fraction as F
from hashlib import sha256
from time import process_time_ns
import numpy as np

from ..admission.flow import first,HERE as ADMITTED
from ..bias_overlap import keys,known
from ..causal.tree import compile_e6
from ..coalition.exposed import old_worlds
from ..coalition.family import Family,route
from ..dominance.bounds import gates,bounds,interval,resampled
from ..dominance.replay import models,previous
from ..dominance.score import evaluations
from ..reproduce import read,require
from ..selection.controls import construct
from ..selection.rank import choose
from ..shared.fit import safe
from ..shared.train import parse,save
from ..writeback.study import check_prior
from .train import training,HERE,OLD

CONTROLS = ("cube","sphere","single","label","individual","permuted")


def source():
    paths = ("train.json","evaluate.py","run.py","test_panel.py","../selection/controls.py",
             "../admission/flow.py","../dominance/replay.py")
    return {s:sha256((HERE/s).read_bytes()).hexdigest() for s in paths}


def report(rows,summary,verify):
    boxes = {k:bounds(v,summary) for k,v in rows.items()}
    values = {k:interval(v,summary) for k,v in boxes.items()}
    changes = {}
    for k,items in rows.items():
        counts = Counter()
        for a,b in zip(rows["base"],items,strict=True):
            if a is b:
                continue
            def J(x):
                return summary.metrics(x["payoff"],x["calls"],F(1))["J"]
            counts["J_down"] += int(J(b)<J(a))
            counts["mean_down"] += int(b["mean"]<a["mean"])
            counts["calls_up"] += int(b["calls"]>a["calls"])
            counts["changed"] += 1
        changes[k] = counts
    result = dict(values=values,changes=changes)
    if verify:
        return result
    rng = np.random.Generator(np.random.PCG64(202612260855))
    n = len(rows["base"])
    gains = defaultdict(list)
    for _ in range(8):
        packet = rng.multinomial(n,np.full(n,1/n),size=500)/n
        best = resampled(rows["marginal"],packet)["J"]
        for k in CONTROLS:
            gains[k].extend(best-resampled(rows[k],packet)["J"])
    checks = {}
    for k in CONTROLS:
        cmp = gates(boxes[k],boxes["marginal"])
        ci = np.quantile(gains[k],[.025/12,1-.025/12]).tolist()
        checks[k] = dict(checks=cmp,paired=ci,passed=all(cmp.values()) and ci[0]>0.)
    result["comparisons"] = checks
    return result


def observe(assets,actors,groups,worlds,verify,clock):
    ctx,_,own,_,model,extra,_,impl,_ = assets
    engine = Family(ctx,actors)
    counts = Counter()
    tally = defaultdict(Counter)
    times = Counter()
    law = {"learned":defaultdict(list),"independent":defaultdict(list)}
    digest = sha256()
    keep = []
    for i,p in enumerate(worlds):
        t = process_time_ns()
        trees = engine.trees(p)
        times["enumerate"] += process_time_ns()-t
        if i%256==0:
            for q,actor in zip(trees,actors,strict=True):
                require(q==compile_e6(ctx,actor,p)[:3],"single actor")
                counts["probes"] += 1
        t = process_time_ns()
        final,pmf = route(ctx,own,model,p,trees)
        counts["distinct"] += len(pmf)
        original = trees[0]
        for j in groups["single"]:
            if safe(original[0],trees[j][0]):
                require(original[1:]==trees[j][1:] and final[j]==final[0],"invariance")
                counts["safe_pairs"] += 1
                counts["safe_and_altered"] += int(original[0]!=trees[j][0])
            else:
                counts["other_pairs"] += 1
                counts["other_accepted"] += int(final[j]!=final[0])
        times["fit_and_check"] += process_time_ns()-t
        picks = {"base":final[0]}
        for k,ids in groups.items():
            t = process_time_ns()
            x,row = choose(final[0],[final[j] for j in ids],pmf,impl.w.summary)
            picks[k] = x
            tally[k].update(row)
            times["choose_"+k] += process_time_ns()-t
        for k,v in picks.items():
            law["learned"][k].append(pmf[v])
        digest.update(ctx.canonical([p,sorted(picks.items())]).encode())
        keep.append(picks)
        if i%512==511:
            print("chosen",i+1,flush=True)
    print("choices",digest.hexdigest(),flush=True)
    t = process_time_ns()
    independent = impl.context.load_independent(extra,model["n_grid"])
    for p,picks in zip(worlds,keep,strict=True):
        pmf = evaluations(ctx,p,independent,model,{q:q for q in picks.values()})
        for k,v in picks.items():
            law["independent"][k].append(pmf[v])
    times["independent"] = process_time_ns()-t
    results = {}
    for name,rows in law.items():
        t = process_time_ns()
        rep = report(rows,impl.w.summary,verify)
        for k,row in tally.items():
            require(rep["changes"][k]["changed"]==row["changed"],"all changes")
        if verify:
            before = read(OLD,"results.json")
            for k in ("single","label","base"):
                require(rep["values"][k]==before["law"][name]["values"][k],"old values "+k)
                if k!="base":
                    require(tally[k]==before["tally"][k],"old counts "+k)
        results[name] = rep
        times["tables_"+name] = process_time_ns()-t
        print("report",name,flush=True)
    clock["components"] = times
    return dict(worlds=len(worlds),trace=digest.hexdigest(),encoder=engine.allocations,counts=counts,
                tally=tally,law=results,source=source(),payments=0,adoptions=0)


def fresh(impl,a,seen):
    seed = bytes.fromhex((HERE/"seed.txt").read_text())
    require(len(seed)==16,"seed length")
    worlds = impl.w.sample(int.from_bytes(seed,"big"),4096,"portfolio")
    prior = impl.w.sample(int((ADMITTED/"seed.txt").read_text(),16),4096,"admission")
    all_seen = sum(known(impl,a.latest).values(),[])+previous(impl)+old_worlds(impl)+first(impl)+prior+seen
    overlap = check_prior(impl,a.ls,a.v2,a.v3,worlds)
    overlap["last_14240"] = len(keys(impl,all_seen)&keys(impl,worlds))
    require(len(all_seen)==14240 and overlap==dict(unique=4096,common=0,previous=656,last_14240=0),"prior")
    return worlds,dict(overlap=overlap,seed=seed.hex())


def run(a,verify):
    t = process_time_ns()
    with models(a) as (assets,_):
        lock,clock,actors = training(a,assets)
        require(lock==read(HERE,"train.json"),"frozen selection")
        groups = {k:[j+1 for j in v] for k,v in lock["groups"].items()}
        previous_actors,ids,info,clock["previous"] = construct(a,assets)
        require(info==read(OLD,"models.json"),"previous archives")
        for k in ("single","label"):
            groups[k] = list(range(len(actors),len(actors)+8))
            actors.extend(previous_actors[i] for i in ids[k])
        require(len(actors)==49,"all actors")
        impl = assets[-2]
        worlds = impl.w.sample(int((OLD/"seed.txt").read_text(),16),4096,"selection")
        update = {}
        if not verify:
            require(source()==read(HERE,"exposed.json")["source"],"before sampling")
            worlds,update = fresh(impl,a,worlds)
        result = observe(assets,actors,groups,worlds,verify,clock)
        if not verify:
            result.update(**update,passed=all(v["passed"] for law in result["law"].values()
                                             for v in law["comparisons"].values()))
        save(a.out,"exposed.json" if verify else "results.json",result)
        clock["whole"] = process_time_ns()-t
        save(a.out,"time.json",clock)


if __name__=="__main__":
    run(parse(),True)
