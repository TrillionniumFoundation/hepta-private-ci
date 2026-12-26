"""End-to-end action edits on the old and new panels, with independent full-byte checks."""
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
from ..order.panel import full_check
from ..causal.study import replay_tree
from ..measure import LAWS,bootstrap,passes
from .panel import ARMS,WRITES,assemble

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
    previous = []
    for folder in ("writeback","order"):
        seed = int((HERE.parent/folder/"seed.txt").read_text(),16)
        previous.extend(w.sample(seed,128,"writing"))
    if a.exposed:
        public,seed_hex = previous,None
    else:
        seed_hex = (HERE/"seed.txt").read_text().strip()
        require(len(bytes.fromhex(seed_hex))==16,"seed")
        public = w.sample(int(seed_hex,16),256,"active")
    clock,counts = Counter(),Counter()
    panel,stats,seal,proofs = assemble(ctx,actor,public,radius,clock,a.exposed)
    print("sealed",seal,stats,flush=True)
    prior = check_prior(impl,a.ls,a.v2,a.v3,public)
    def keys(data):
        return {impl.context.canonical({k:v for k,v in d.items() if k!="id"}) for d in data}
    prior["overlap_last_two"] = len(keys(public)&keys(previous))
    independent = impl.context.load_independent(extra,model["n_grid"])
    outcomes = {law:{k:[] for k in ARMS} for law in LAWS}
    archives = sha256()
    for i,(pub,(plans,trials)) in enumerate(zip(public,panel,strict=True)):
        actors = {}
        for k,trial in trials.items():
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
        diffs = {k:bootstrap(d[k],d["active"]) for k in ARMS if k!="active"}
        improved = {k:sum(a["calls"]<b["calls"] for a,b in zip(seq,d["e6"]))
                    for k,seq in d.items()}
        if a.exposed:
            for j,name in enumerate(("exposed.json","results.json")):
                old = read(HERE.parent/"order",name)["panels"][law]["point"]
                for k in ("target","e6","cut","dual","hinge"):
                    m = w.pool(d[k][128*j:128*(j+1)],F(1))
                    require({key:float(val) for key,val in m.items()}==old[k],"old arm")
        passed = (all(passes(v["active"],v["e6"]).values()) and diffs["e6"]["J"][0]>0 and
                  stats["active"]["accepted"]==stats["active"]["proposals"] and
                  stats["active"]["accepted"]==stats["active"]["checked_archives"])
        report[law] = dict(point=points,changed=improved,gates=passes(v["active"],v["e6"]),
                           active_minus=diffs,passed=passed)
    programs = {k:sha256((HERE/k).read_bytes()).hexdigest() for k in (
        "study.py","minimum.py","proof.py","panel.py","PLAN.md","../writeback/compile.py",
        "../writeback/study.py","../replay_v3.py","../measure.py","../causal/study.py","../causal/tree.py",
        "../order/solve.py","../order/resident.py","../order/panel.py")}
    result = dict(protocol=REV,source=programs,exposed=a.exposed,seed_hex=seed_hex,overlap=prior,
                  stats=stats,seal=seal,archives=archives.hexdigest(),proofs=proofs,
                  panels=report,counts=counts,passed=all(x["passed"] for x in report.values()),
                  adoptions=0,shared_models=0)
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
