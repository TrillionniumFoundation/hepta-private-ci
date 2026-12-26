"""Rebuild frozen LS159 sources and train with no held-out evaluator."""
from collections import Counter
from fractions import Fraction as F
from hashlib import sha256
import json
from pathlib import Path
import tempfile
import time
import numpy as np
from ..measure import passes
from ..reproduce import prepare, check, require, REV
from ..shrink import compile_actions, structure
from .priced import PRICES, SCHEMES, add, occupancy, seal, system, targets, weights

HERE = Path(__file__).parent
ARMS = ("direct","adam","bias")
TAGS = ("","_cut")


def canonical(obj):
    return (json.dumps(obj,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()


def identities():
    names = ("PLAN.md","priced.py","train.py","run.py","../measure.py","../shrink.py","../reproduce.py")
    return {k:sha256((HERE/k).read_bytes()).hexdigest() for k in names}


def variants(w, world, delta):
    raw = w.actions(world,delta) if delta is not None else w.actions(world,None,"e6")
    clipped,_,_ = compile_actions(raw,*structure(world,raw))
    return raw,clipped


def aggregate(p, impl, model, data, clock):
    counts = Counter()
    w = impl.w
    systems = {(s,l):system() for s in SCHEMES for l in PRICES}
    paid = {l:[] for l in PRICES}
    n = p["train_worlds"]
    for j,public in enumerate(w.sample(p["train_seed"],n,"train")):
        mark = time.process_time()
        world = w.prepare(*data,public,model,F(1),counts)
        allowed = np.asarray([world["law"]["masks"][i][1:4] for i,_ in world["augmented"]["keys"]])
        occ = occupancy(world["augmented"],w.actions(world,None,"e6"))
        rules = weights(allowed,occ,n)
        clock["encode_original_teacher_occupancy"] += time.process_time()-mark
        previous = 8
        for l in PRICES:
            mark = time.process_time()
            actions,labels,value = targets(w,world,l)
            pmf = w.evaluate(world,actions)
            calls = pmf["calls"]
            require(sum(occupancy(world["augmented"],actions))==calls<=previous,"teacher calls")
            hinge = sum((m*max(-r-1,F(0)) for r,m in pmf["payoff"].items()),F(0))
            require(pmf["mean"]-5*hinge-(w.risk.COST+l)*calls==value,"teacher objective")
            paid[l].append(calls)
            previous = calls
            clock["priced_teachers_checks"] += time.process_time()-mark
            mark = time.process_time()
            for s,rule in zip(SCHEMES,rules,strict=True):
                add(systems[s,l],world,labels,allowed,rule)
            clock["aggregate"] += time.process_time()-mark
        print("priced",j+1,flush=True)
    stats = dict(counts=dict(counts),checks=n*len(PRICES),zero_controls=n,
                 mean_teacher_calls={str(l):float(sum(v)/n) for l,v in paid.items()})
    return systems,stats


def fit(p,impl,systems,root,clock):
    menu,proof = {},{}
    radius,ridge = F(p["radius"]),F(p["ridge"])
    for (s,l),acc in systems.items():
        gid = s+"_"+str(int(100*l))
        gram = acc["gram"]
        gram = (gram+gram.transpose(0,2,1))/2
        gram += float(ridge)*np.eye(53)
        a,b,detail = impl.fit_core.solve(np,gram,acc["rhs"],acc["constant"],radius,ridge)
        clock["ldl"] += detail["shared_exact_LDL_CPU_seconds"]
        clock["certificate"] += detail["exact_certificate_CPU_seconds"]
        proof[gid] = {}
        for name,delta in [("direct",a),("adam",b)]:
            clock[name] += detail[name]["CPU_seconds"]
            gap = F(detail[name]["gap_to_shared_certified_lower_bound"])
            require(gap>=0,"lower bound")
            proof[gid][name] = float(gap)
            if gid=="uniform_0":
                require(np.asarray(delta,dtype="<f8").tobytes()==(root/(name+"_raw.f64le")).read_bytes(),
                        "different zero premium fit")
            for alpha in p["alpha_menu"]:
                menu[name+"_"+gid+"_"+str(int(alpha*100))] = delta*alpha
        print("solved",gid,flush=True)
    for l in PRICES:
        delta = np.zeros((3,53))
        delta[:,48] = -float(l) if l else 0.
        menu["bias_"+str(int(100*l))] = delta
    return {"e6":None,**menu},proof,{name:seal(x,radius) for name,x in menu.items()}


def choose(menu,metrics):
    selected,free = {},{}
    for tag in TAGS:
        base = "e6"+tag
        for name in ARMS:
            best = base
            raw = None
            for key in menu:
                if not key.startswith(name+"_"):
                    continue
                candidate = key+tag
                r = metrics[candidate]
                if raw is None or r["J"]>metrics[raw]["J"]:
                    raw = candidate
                if all(passes(r,metrics[base]).values()) and r["J"]>metrics[best]["J"]:
                    best = candidate
            selected[name+tag],free[name+tag] = best,raw
    return selected,free


def diagnostics(metrics):
    failures = []
    for name in ARMS[:2]:
        for s in SCHEMES:
            for fraction in (25,50,100):
                for tag in TAGS:
                    seq = [f"{name}_{s}_{int(l*100)}_{fraction}"+tag for l in PRICES]
                    for i,j in zip(seq,seq[1:]):
                        if metrics[j]["calls"]>metrics[i]["calls"]:
                            failures.append([i,j])
    return dict(tested=2*2*3*2*4,violations=failures)


def select(p,impl,model,data,menu,clock):
    w = impl.w
    counts = Counter()
    rows = {name+tag:[] for name in menu for tag in TAGS}
    mark = time.process_time()
    for j,public in enumerate(w.sample(p["selection_seed"],p["selection_worlds"],"selection")):
        world = w.prepare(*data,public,model,F(1),counts,teacher=False)
        seen = {}
        for name,delta in menu.items():
            for tag,actions in zip(TAGS,variants(w,world,delta),strict=True):
                if actions not in seen:
                    seen[actions] = w.evaluate(world,actions)
                rows[name+tag].append(seen[actions])
        print("selection",j+1,flush=True)
    metrics = {k:w.pool(v,F(1)) for k,v in rows.items()}
    selected,raw = choose(menu,metrics)
    clock["selection"] += time.process_time()-mark
    return dict(selected=selected,unconstrained=raw,selection_counts=dict(counts),
                monotonicity=diagnostics(metrics),
                metrics={k:{a:float(x) for a,x in v.items()} for k,v in metrics.items()})


def lock(source,checkpoint,root):
    clock = Counter()
    mark = time.process_time()
    p,impl = prepare(source,checkpoint,root)
    check(source,root,impl)
    _,model = impl.checked(root)
    data = impl.context.load_model_context(model)
    clock["reference_build"] = time.process_time()-mark
    systems,stats = aggregate(p,impl,model,data,clock)
    menu,proof,ids = fit(p,impl,systems,root,clock)
    sealed = dict(revision=REV,code=identities(),train=stats,solution_gaps=proof,
                  deltas=ids,fresh_worlds=0,independent_law_loaded=False,production=False,
                  **select(p,impl,model,data,menu,clock))
    return sealed,dict(clock),(impl,data,model,menu)


if __name__=="__main__":
    import argparse
    cli = argparse.ArgumentParser()
    for field in ("source","checkpoint","out"):
        cli.add_argument(field,type=Path)
    args = cli.parse_args()
    args.out.mkdir(exist_ok=False)
    with tempfile.TemporaryDirectory(dir=args.out) as d:
        receipt,cpu,_ = lock(args.source.resolve(),args.checkpoint,Path(d))
    (args.out/"sealed.json").write_bytes(canonical(receipt))
    (args.out/"fit_time.json").write_bytes(canonical(cpu))
