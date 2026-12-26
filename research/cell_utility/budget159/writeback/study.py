"""World-conditional edits. Freeze all learner checkpoint identities before introducing the test law."""
import argparse
from collections import Counter
from fractions import Fraction as F
from hashlib import sha256
import gzip
import json
from pathlib import Path
import tempfile
import time

import numpy as np
from .compile import design,solve
from ..causal.study import prior_keys,replay_tree
from ..causal.tree import cut,expand
from ..measure import LAWS,bootstrap,passes
from ..replay_v3 import REV,verify
from ..reproduce import read,require

HERE = Path(__file__).parent
WRITES = ("direct","adam","bias")
ARMS = ("e6","cut","target",*WRITES)


def timed(clock,key,operation,*args):
    start = time.process_time_ns()
    result = operation(*args)
    clock[key] += time.process_time_ns()-start
    return result


def material(impl,ctx,base,public,target,delta,radius):
    raw,receipt = impl.edit.apply(base,delta,radius)
    actor = impl.real_actor.make_actor(ctx,base,raw)
    actual,count = expand(ctx,actor,public)
    ok = actual==target
    restored = impl.edit.restore(raw,base,receipt)
    require(restored==base,"byte restore")
    return ok,count,receipt


def compile_panel(impl,ctx,actor,base,publics,radius,clock):
    rows,statistics,seal = [],{k:Counter() for k in WRITES},sha256()
    for i,public in enumerate(publics):
        original,target,x,d = timed(clock,"compile",design,ctx,actor,public)
        plans = dict(e6=original,cut=cut(original),target=target)
        candidates = {}
        changed = original!=target
        require(bool(np.any(d))==changed,"changed target")
        for k in WRITES[i%3:]+WRITES[:i%3]:
            stats = statistics[k]
            plans[k] = original
            if not changed:
                stats["no_edit_needed"] += 1
                continue
            delta = timed(clock,"solve_"+k,solve,x,d,radius,k)
            ok,count,receipt = timed(clock,"learner_"+k,material,impl,ctx,base,public,target,delta,radius)
            stats["proposals"] += 1
            stats["executed_states"] += count
            stats["rows"] += len(x)
            stats["accurate_to_1e-8"] += int(np.abs(x@delta.T-d).max()<1.e-8)
            seal.update(k.encode()+np.asarray(delta,dtype="<f8").tobytes()+ctx.canonical(receipt).encode())
            if ok:
                require(receipt["changed_saved_coordinates"]>0,"accepted unchanged weights")
                stats["accepted"] += 1
                stats["changed_words"] += receipt["changed_saved_coordinates"]
                candidates[k] = delta.copy()
                plans[k] = target
            else:
                stats["fallback"] += 1
        rows.append((plans,candidates))
        seal.update(ctx.canonical([public,plans]).encode())
    return rows,statistics,seal.hexdigest()


def check_prior(impl,src,v2,v3,publics):
    prior = prior_keys(impl,src,v2)
    prior.extend(impl.w.sample(int((HERE.parent/"causal/seed.txt").read_text(),16),128,"previous"))
    for k in ("TRAIN","SELECTION","TEST"):
        prior.extend(read(v3/"results",k+"_PUBLICS.json"))
    # The dry run replayed the published 64 worlds plus the next 64 of that RNG stream.
    dry = read(v3/"results","TEST_RANDOMNESS_AFTER_SEAL.json")["seed"]
    prior.extend(impl.w.sample(dry,128,"writing")[64:])
    def keys(data):
        return {impl.context.canonical({k:v for k,v in d.items() if k!="id"}) for d in data}
    return dict(previous=len(prior),unique=len(keys(publics)),common=len(keys(prior)&keys(publics)))


def study(v3,src,v2,checkpoint,work,seed):
    p,impl = verify(v3,work/"frozen")
    raw = checkpoint.read_bytes()
    require(impl.pin(raw)==p["checkpoint"],"original identity")
    model = json.loads(gzip.decompress(raw))
    extra = model.pop("nominal_raw")
    base = gzip.compress(impl.edit.canonical(model),mtime=0)
    require(impl.pin(base)==p["model"],"learning checkpoint")
    radius = F(p["radius"])
    w = impl.w
    publics = w.sample(seed,128,"writing")
    ctx,actor,own,enum = impl.context.load_model_context(model)
    clock,counts = Counter(),Counter()
    panel,stats,seal = compile_panel(impl,ctx,actor,base,publics,radius,clock)
    print("sealed",seal,flush=True)
    prior = check_prior(impl,src,v2,v3,publics)
    independent = impl.context.load_independent(extra,model["n_grid"])
    outcomes = {law:{k:[] for k in ARMS} for law in LAWS}
    full = sha256()
    for i,(pub,(plans,edits)) in enumerate(zip(publics,panel,strict=True)):
        actors = {}
        for k,v in edits.items():
            ok,num,receipt = timed(clock,"full_"+k,material,impl,ctx,raw,pub,plans[k],v,radius)
            require(ok,"complete model failed behavior contract")
            stats[k]["materialized"] += 1
            saved,_ = impl.edit.apply(raw,v,radius)
            full.update(k.encode()+saved)
            actors[k] = impl.real_actor.make_actor(ctx,raw,saved)
        start = time.process_time_ns()
        world = w.prepare(ctx,actor,own,enum,pub,model,F(1),counts,teacher=False)
        _,law,post,_ = w.graph(ctx,actor,independent,enum,pub,model,world["states"])
        actions = dict(e6=w.actions(world,None,"e6"))
        for k,edited in actors.items():
            actions[k] = impl.real_actor.actions(world,edited,counts)
        clock["full_check"] += time.process_time_ns()-start
        for name,option in zip(LAWS,(None,(law,post)),strict=True):
            args = option or (world["law"],world["posterior"])
            out = outcomes[name]
            for k in ARMS:
                reference = actions.get(k,actions["e6"] if k in WRITES else None)
                pmf,_,_ = replay_tree(w,world,plans[k],*args,reference)
                if reference is not None:
                    require(pmf==w.evaluate(world,reference,option),"complete pmf")
                out[k].append(pmf)
                if k!="e6":
                    a,b = pmf,out["e6"][-1]
                    require(a["calls"]<=b["calls"] and a["fees"]<=b["fees"] and
                            a["completion"]==b["completion"] and a["mean"]>=b["mean"],"path contract")
        if i%16==15:
            print("checked",i+1,flush=True)
    report = {}
    for law,d in outcomes.items():
        values = {k:w.pool(v,F(1)) for k,v in d.items()}
        gates = passes(values["direct"],values["e6"])
        diffs = {k:bootstrap(d[k],d["direct"]) for k in ARMS if k!="direct"}
        improved = {k:sum(a["calls"]<b["calls"] for a,b in zip(seq,d["e6"]))
                    for k,seq in d.items()}
        report[law] = dict(point={k:{key:float(v) for key,v in m.items()} for k,m in values.items()},
                           gates=gates,worlds_fewer_calls=improved,direct_minus=diffs)
    success = stats["direct"]["accepted"]>0 and all(
        all(t["gates"].values()) and t["direct_minus"]["e6"]["J"][0]>0 for t in report.values())
    source = {k:sha256((HERE/k).read_bytes()).hexdigest() for k in (
        "PLAN.md","compile.py","study.py","../measure.py","../replay_v3.py","../causal/study.py","../causal/tree.py")}
    result = dict(revision=REV,programs=source,seed_hex=f"{seed:032x}",overlap=prior,seal=seal,
                  materialized=full.hexdigest(),stats=stats,counts=counts,panels=report,passed=success,
                  shared_edits=0,real_users=0,adoptions=0)
    return result,dict(cpu_ns=clock)


if __name__=="__main__":
    cli = argparse.ArgumentParser()
    for name in ("v3","ls","v2","checkpoint","out"):
        cli.add_argument(name,type=Path)
    a = cli.parse_args()
    seed = bytes.fromhex((HERE/"seed.txt").read_text().strip())
    require(len(seed)==16,"random draw")
    a.out.mkdir(exist_ok=False)
    with tempfile.TemporaryDirectory(dir=a.out) as tmp:
        values = study(a.v3.resolve(),a.ls,a.v2,a.checkpoint,Path(tmp),int.from_bytes(seed,"big"))
    for name,value in zip(("results","timing"),values,strict=True):
        with (a.out/(name+".json")).open("x") as f:
            print(json.dumps(value,indent=2,sort_keys=True),file=f)
