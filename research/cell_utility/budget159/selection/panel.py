"""Freeze every proposal decision before scoring with the second world model."""
from collections import Counter,defaultdict
from hashlib import sha256
from time import process_time_ns
import numpy as np

from ..admission.flow import HERE as OLD,first
from ..admission.orders import advance,COUNT
from ..admission.pool import mix
from ..bias_overlap import keys,known
from ..causal.tree import compile_e6
from ..coalition.exposed import old_worlds
from ..coalition.family import Family,route
from ..dominance.bounds import bounds,gates,interval,resampled
from ..dominance.replay import models,previous
from ..dominance.score import evaluations,preferred
from ..reproduce import require,read
from ..shared.train import parse,save
from ..writeback.study import check_prior
from .controls import HERE,construct,GROUPS,CONTROL
from .rank import choose


def source():
    files = ("panel.py","controls.py","rank.py","run.py","PLAN.md","test_rank.py","models.json",
             "../admission/results.json","../admission/seed.txt","../dominance/bounds.py",
             "../dominance/score.py","../coalition/family.py")
    for k,v in read(OLD,"results.json")["source"].items():
        require(sha256((OLD/k).read_bytes()).hexdigest()==v,"old implementation")
    return {k:sha256((HERE/k).read_bytes()).hexdigest() for k in files}


def pack(base,singles,pooled,pmf,verify):
    incumbent = base
    for option in singles:
        if preferred(pmf[incumbent],pmf[option]):
            incumbent = option
    order = None
    if verify:
        keys = [base]*256
        for i,x in enumerate(singles):
            keys[1<<i] = x
        order = advance(keys,pmf,"single")[0][-1] if len(set(singles)|{base})>1 else Counter({base:COUNT})
        require(incumbent in order,"arrival coverage")
    return {"base":base,"pooled":pooled,"retained":incumbent},order


def add(rows,picks,order,pmf):
    for k,x in picks.items():
        rows[k].append(pmf[x])
    if order is not None:
        rows["mixture"].append(mix(order,pmf))


def report(rows,summary,verify):
    boxes = {k:bounds(r,summary) for k,r in rows.items()}
    items = {k:interval(v,summary) for k,v in boxes.items()}
    if verify:
        return dict(values=items)
    rng = np.random.default_rng(8196222612)
    n = len(rows["base"])
    diff = defaultdict(list)
    for _ in range(8):
        packet = rng.multinomial(n,np.full(n,1/n),size=500)/n
        best = resampled(rows["single"],packet)["J"]
        for k in CONTROL:
            diff[k].extend(best-resampled(rows[k],packet)["J"])
    tests = {}
    for k in CONTROL:
        checks = gates(boxes[k],boxes["single"])
        ci = np.quantile(diff[k],[.025/6,1-.025/6]).tolist()
        tests[k] = dict(checks=checks,paired=ci,passed=all(checks.values()) and ci[0]>0)
    return dict(values=items,comparisons=tests)


def measure(assets,actors,idx,worlds,verify,clock):
    ctx,_,own,_,model,extra,_,impl,_ = assets
    engine = Family(ctx,actors)
    counts = Counter()
    tally = defaultdict(Counter)
    rows = [defaultdict(list),defaultdict(list)]
    times = Counter()
    seal = sha256()
    frozen = []
    for i,p in enumerate(worlds):
        t = process_time_ns()
        trees = engine.trees(p)
        times["compile"] += process_time_ns()-t
        if i%256==0:
            for j,actor in enumerate(actors):
                require(trees[j]==compile_e6(ctx,actor,p)[:3],"one-at-a-time")
                counts["probes"] += 1
        t = process_time_ns()
        final,pmf = route(ctx,own,model,p,trees)
        times["prefilter"] += process_time_ns()-t
        counts["distinct_trees"] += len(pmf)
        counts["pooled"] += int(final[0]!=final[1])
        options = {k:[final[j] for j in idx[k]] for k in GROUPS}
        options["hybrid"] = options["single"]+[final[1]]
        t = process_time_ns()
        picks,order = pack(final[0],options["single"],final[1],pmf,verify)
        times["sequential"] += process_time_ns()-t
        for k,v in options.items():
            t = process_time_ns()
            picks[k],stats = choose(final[0],v,pmf,impl.w.summary)
            times[k] += process_time_ns()-t
            tally[k].update(stats)
        counts["order_difference"] += picks["retained"]!=picks["single"]
        counts["hybrid_difference"] += picks["single"]!=picks["hybrid"]
        seal.update(ctx.canonical([p,sorted(picks.items())]).encode())
        frozen.append((picks,order))
        add(rows[0],picks,order,pmf)
        if i%512==511:
            print("chosen",i+1,flush=True)
    print("decisions",seal.hexdigest(),flush=True)
    t = process_time_ns()
    law = impl.context.load_independent(extra,model["n_grid"])
    for p,(picks,order) in zip(worlds,frozen,strict=True):
        distinct = set(picks.values())|set(order or {})
        pmf = evaluations(ctx,p,law,model,{v:v for v in distinct})
        add(rows[1],picks,order,pmf)
    times["independent"] = process_time_ns()-t
    tables = {}
    for k,data in zip(("learned","independent"),rows,strict=True):
        t = process_time_ns()
        tables[k] = report(data,impl.w.summary,verify)
        times["report_"+k] = process_time_ns()-t
        if verify:
            before = read(OLD,"results.json")["law"][k]["paths"]
            require(before["single"][-1]["values"]==tables[k]["values"]["mixture"],"single law")
            require(before["replace"][-1]["values"]==tables[k]["values"]["pooled"],"pooled law")
            require(before["replace"][0]["values"]==tables[k]["values"]["base"],"original law")
        print("report",k,flush=True)
    if verify:
        before = read(OLD,"results.json")["counts"]
        require(counts["pooled"]==before["any_full"] and tally["single"]["changed"]==before["any_single"],"counts")
    clock["components"] = times
    return dict(law=tables,counts=counts,tally=tally,encoder=engine.allocations,trace=seal.hexdigest())


def run(a,verify):
    t = process_time_ns()
    with models(a) as (assets,_):
        actors,idx,meta,clock = construct(a,assets)
        require(meta==read(HERE,"models.json"),"control archives")
        impl = assets[-2]
        old = impl.w.sample(int((OLD/"seed.txt").read_text(),16),4096,"admission")
        extra = {}
        if verify:
            worlds = old
        else:
            require(read(HERE,"exposed.json")["source"]==source(),"source lock")
            seed = bytes.fromhex((HERE/"seed.txt").read_text())
            require(len(seed)==16,"draw")
            worlds = impl.w.sample(int.from_bytes(seed,"big"),4096,"selection")
            seen = sum(known(impl,a.latest).values(),[])+previous(impl)+old_worlds(impl)+first(impl)+old
            overlap = check_prior(impl,a.ls,a.v2,a.v3,worlds)
            overlap["last_10144"] = len(keys(impl,seen)&keys(impl,worlds))
            require(len(seen)==10144 and overlap==dict(previous=656,unique=4096,common=0,last_10144=0),"fresh")
            extra = dict(overlap=overlap,seed=seed.hex())
        result = measure(assets,actors,idx,worlds,verify,clock)
        if not verify:
            extra["passed"] = all(v["passed"] for law in result["law"].values() for v in law["comparisons"].values())
        result.update(**extra,source=source(),worlds=len(worlds),payments=0,adoptions=0)
        save(a.out,"exposed.json" if verify else "results.json",result)
        clock["whole"] = process_time_ns()-t
        save(a.out,"time.json",clock)


if __name__=="__main__":
    run(parse(),True)
