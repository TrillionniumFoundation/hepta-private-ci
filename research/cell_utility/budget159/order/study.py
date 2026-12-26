"""Recheck all exposed attempts against full E6 and score a fresh, separately frozen panel."""
import argparse
from collections import Counter
from fractions import Fraction as F
from hashlib import sha256
import gzip
import json
from pathlib import Path
import tempfile
import time
from ..replay_v3 import REV,verify
from ..reproduce import read,require
from ..writeback.study import timed,check_prior
from ..causal.study import replay_tree
from ..measure import LAWS,bootstrap,passes
from .panel import ARMS,WRITES,assemble,full_check

HERE = Path(__file__).parent


def run(a,work):
    p,impl = verify(a.v3.resolve(),work/"source")
    raw = a.checkpoint.read_bytes()
    require(impl.pin(raw)==p["checkpoint"],"full identity")
    model = json.loads(gzip.decompress(raw))
    extra = model.pop("nominal_raw")
    base = gzip.compress(impl.edit.canonical(model),mtime=0)
    require(impl.pin(base)==p["model"],"model")
    ctx,actor,own,enum = impl.context.load_model_context(model)
    radius,w = F(p["radius"]),impl.w
    oldseed = int((HERE.parent/"writeback"/"seed.txt").read_text(),16)
    seed = oldseed if a.exposed else int((HERE/"seed.txt").read_text(),16)
    require(0<=seed<2**128,"seed")
    public = w.sample(seed,128,"writing")
    clock,counts = Counter(),Counter()
    panel,stats,seal,witnesses = assemble(ctx,actor,public,radius,clock)
    print("sealed",seal,stats,flush=True)
    prior = check_prior(impl,a.ls,a.v2,a.v3,public)
    def keys(data):
        return {impl.context.canonical({k:v for k,v in d.items() if k!="id"}) for d in data}
    prior["overlap_writeback"] = len(keys(public)&keys(w.sample(oldseed,128,"writing")))
    old = read(HERE.parent/"writeback","results.json")
    if a.exposed:
        for k in ("accepted","fallback","proposals","executed_states"):
            require(stats["direct"]["states" if k=="executed_states" else k]==old["stats"]["direct"][k],k)
    independent = impl.context.load_independent(extra,model["n_grid"])
    outcomes = {law:{k:[] for k in ARMS} for law in LAWS}
    archives = sha256()
    for i,(pub,(plans,trials)) in enumerate(zip(public,panel,strict=True)):
        actors = {}
        for k,trial in trials.items():
            if trial[3] or a.exposed:
                edited,digest = timed(clock,k+"_archive",full_check,ctx,impl,raw,pub,trial,radius)
                archives.update(k.encode()+bytes.fromhex(digest))
                stats[k]["checked_archives"] += 1
                if trial[3]:
                    actors[k] = edited
        start = time.process_time_ns()
        world = w.prepare(ctx,actor,own,enum,pub,model,F(1),counts,teacher=False)
        _,law,post,_ = w.graph(ctx,actor,independent,enum,pub,model,world["states"])
        actions = dict(e6=w.actions(world,None,"e6"))
        for k,edited in actors.items():
            actions[k] = impl.real_actor.actions(world,edited,counts)
        for name,option in zip(LAWS,(None,(law,post)),strict=True):
            args = option or (world["law"],world["posterior"])
            out = outcomes[name]
            for k in ARMS:
                ref = actions.get(k,actions["e6"] if k in WRITES else None)
                pmf,_,_ = replay_tree(w,world,plans[k],*args,ref)
                if ref is not None:
                    require(pmf==w.evaluate(world,ref,option),"PMF mismatch")
                out[k].append(pmf)
                b = out["e6"][-1]
                require(pmf["calls"]<=b["calls"] and pmf["fees"]<=b["fees"] and
                        pmf["completion"]==b["completion"] and pmf["mean"]>=b["mean"],"path contract")
        clock["full_graph"] += time.process_time_ns()-start
        if i%16==15:
            print("checked",i+1,flush=True)
    report = {}
    for law,d in outcomes.items():
        v = {k:w.pool(group,F(1)) for k,group in d.items()}
        points = {k:{key:float(val) for key,val in x.items()} for k,x in v.items()}
        if a.exposed:
            for k in ("e6","target","cut","direct"):
                require(points[k]==old["panels"][law]["point"][k],"prior mismatch")
        diffs = {k:bootstrap(d[k],d["dual"]) for k in ARMS if k!="dual"}
        improved = {k:sum(a["calls"]<b["calls"] for a,b in zip(seq,d["e6"]))
                    for k,seq in d.items()}
        passed = (all(passes(v["dual"],v["e6"]).values()) and diffs["e6"]["J"][0]>0 and
                  improved["dual"]>improved["direct"])
        report[law] = dict(point=points,changed=improved,gates=passes(v["dual"],v["e6"]),
                           dual_minus=diffs,passed=passed,extra=diffs["direct"]["J"][0]>0)
    programs = {k:sha256((HERE/k).read_bytes()).hexdigest() for k in (
        "study.py","solve.py","panel.py","resident.py","PLAN.md","../writeback/compile.py",
        "../writeback/study.py","../replay_v3.py","../measure.py","../causal/study.py","../causal/tree.py")}
    result = dict(protocol=REV,source=programs,exposed=a.exposed,seed_hex=f"{seed:032x}",overlap=prior,
                  stats=stats,seal=seal,archives=archives.hexdigest(),witnesses=witnesses,
                  panels=report,counts=counts,passed=all(x["passed"] for x in report.values()),
                  extra=all(x["extra"] for x in report.values()),adoptions=0,shared_models=0)
    return result,dict(cpu_ns=clock)


if __name__=="__main__":
    parser = argparse.ArgumentParser()
    for name in ("v3","ls","v2","checkpoint","out"):
        parser.add_argument(name,type=Path)
    parser.add_argument("--exposed",action="store_true")
    args = parser.parse_args()
    args.out.mkdir(exist_ok=False)
    with tempfile.TemporaryDirectory(dir=args.out) as tmp:
        result,cpu = run(args,Path(tmp))
    for name,v in (("results",result),("timing",cpu)):
        with (args.out/(name+".json")).open("x") as f:
            print(json.dumps(v,sort_keys=True,indent=2),file=f)
