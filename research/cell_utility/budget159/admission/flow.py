"""Select all arrivals on the fitted law. Load the independent law after the last choice."""
from collections import Counter
from hashlib import sha256
from pathlib import Path
from time import process_time_ns
from ..bias_overlap import keys,known
from ..causal.tree import compile_e6
from ..coalition.exposed import old_worlds
from ..coalition.family import Family,route,solve_all,HERE as PRIOR
from ..dominance.replay import models,previous
from ..dominance.score import evaluations,preferred
from ..reproduce import read,require
from ..shared.train import parse,save
from ..writeback.study import check_prior
from .orders import policies
from .pool import Pool

HERE = Path(__file__).parent


def first(impl):
    return impl.w.sample(int((PRIOR/"seed.txt").read_text(),16),4096,"coalition")


def source():
    files = ("orders.py","pool.py","flow.py","PLAN.md","verify.py","run.py","test_orders.py",
             "../coalition/results.json","../coalition/seed.txt")
    out = {k:sha256((HERE/k).read_bytes()).hexdigest() for k in files}
    for k,v in read(PRIOR,"results.json")["source"].items():
        require(sha256((PRIOR/k).read_bytes()).hexdigest()==v,"prior source")
    return out


def select(assets,actors,worlds,verify,elapsed):
    ctx,_,own,_,model,extra,_,impl,_ = assets
    engine = Family(ctx,actors)
    seal = sha256()
    decisions = []
    prior = read(PRIOR,"results.json")
    fitted,outside = Pool(impl.w.summary),Pool(impl.w.summary)
    counts = Counter()
    timings = Counter()
    start = process_time_ns()
    for i,p in enumerate(worlds):
        t = process_time_ns()
        trees = engine.trees(p)
        timings["all_actors"] += process_time_ns()-t
        if i%256==0:
            for k in (0,1,3,7,15,31,63,127,255):
                require(trees[k]==compile_e6(ctx,actors[k],p)[:3],"original actor")
                counts["probes"] += 1
        t = process_time_ns()
        final,pmf = route(ctx,own,model,p,trees)
        base = final[0]
        change = {j:x for j,x in enumerate(final) if x!=base}
        timings["evaluate_and_prefilter"] += process_time_ns()-t
        counts["candidates"] += len(set(q[2] for q in trees))
        counts["any_option"] += bool(change)
        counts["any_single"] += any(j.bit_count()==1 for j in change)
        counts["any_full"] += 255 in change
        seal.update(ctx.canonical([p,base,sorted(change.items())]).encode())
        decisions.append((base,change))
        t = process_time_ns()
        explicit = bool(verify and change and not counts["exhaustive"])
        policy = policies(base,change,pmf,explicit)
        counts["exhaustive"] += explicit
        if change:
            for retained in set(change.values()):
                for x,q in pmf.items():
                    if preferred(pmf[retained],q):
                        require(x in change.values(),"transitive omission")
        timings["orders"] += process_time_ns()-t
        t = process_time_ns()
        fitted.add(policy,pmf)
        timings["fitted_mixtures"] += process_time_ns()-t
        # The compressed trace preserves every selected state and its transition counts.
        decisions[-1] = (base,change,policy if change else None)
        if i%512==511:
            print("chosen",i+1,flush=True)
    elapsed["select"] = process_time_ns()-start
    if verify:
        require(prior["trace"]==seal.hexdigest() and counts["exhaustive"]==1,"old selections")
    print("selection digest",seal.hexdigest(),flush=True)
    t = process_time_ns()
    law = impl.context.load_independent(extra,model["n_grid"])
    for p,(base,change,policy) in zip(worlds,decisions,strict=True):
        distinct = {x:x for x in {base,*change.values()}}
        pmf = evaluations(ctx,p,law,model,distinct)
        if policy is None:
            policy = policies(base,{},pmf)
        outside.add(policy,pmf)
    elapsed["independent"] = process_time_ns()-t
    elapsed["part_of_select"] = timings
    scores = {}
    for k,stats in (("learned",fitted),("independent",outside)):
        t = process_time_ns()
        report = stats.report(not verify)
        if verify:
            fixed = read(PRIOR,k+".json")
            path = report["replace"]
            require(path[0]["values"]==fixed[0] and path[-1]["values"]==fixed[-1],"old values")
            require(path[-1]["multiple"]==0,"one full decision")
        scores[k] = report
        elapsed[k+"_report"] = process_time_ns()-t
        print("report",k,flush=True)
    return dict(trace=seal.hexdigest(),counts=counts,encoder=engine.allocations,law=scores)


def run(args,verify):
    clock = {}
    t = process_time_ns()
    with models(args) as (assets,_):
        actors,identity = solve_all(args,assets)
        require(identity==read(PRIOR,"checkpoints.json"),"originals")
        impl = assets[-2]
        clock["rebuild"] = process_time_ns()-t
        old = first(impl)
        if verify:
            worlds = old
        else:
            require(read(HERE,"exposed.json")["source"]==source(),"implementation")
            seed = bytes.fromhex((HERE/"seed.txt").read_text())
            require(len(seed)==16,"draw")
            worlds = impl.w.sample(int.from_bytes(seed,"big"),4096,"admission")
            seen = sum(known(impl,args.latest).values(),[])+previous(impl)+old_worlds(impl)+old
            overlap = check_prior(impl,args.ls,args.v2,args.v3,worlds)
            require(len(seen)==6048 and overlap["previous"]==656,"panel history")
            overlap["last_6048"] = len(keys(impl,seen)&keys(impl,worlds))
        report = select(assets,actors,worlds,verify,clock)
        report.update(source=source(),worlds=len(worlds),payments=0,adoptions=0)
        if not verify:
            tests = {c:all(r["comparisons"][c]["passed"] for r in report["law"].values())
                     for c in ("replace","single")}
            report.update(seed=seed.hex(),overlap=overlap,tests=tests)
        save(args.out,"exposed.json" if verify else "results.json",report)
        save(args.out,"timing.json",clock)
