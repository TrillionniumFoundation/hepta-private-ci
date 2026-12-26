"""Real HIA words feed the upstream saved-weight edit. Compare behavior after serialization."""
from collections import Counter
from fractions import Fraction as F
from hashlib import sha256
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from time import monotonic_ns
import numpy as np

from budget159.causal.tree import compile_e6
from budget159.dominance.replay import models,previous,HERE as ROUTE
from budget159.dominance.score import evaluations,preferred
from budget159.reproduce import read,require
from budget159.shared.fit import adam,direct,safe
from budget159.shared.train import parse,save,material,HERE as SHARED
from budget159.writeback.compile import project
from ..ldl.check import pins,build
from .core import frames,compute,SIZES,HERE
from .solve import packet,fixture,solve,system


def bench(kernel,rows,radius):
    g,h = system(rows)
    raw = packet(g,h)
    case,end = fixture(raw)
    ref = np.frombuffer(end[-1],dtype="<f8").reshape(3,53)[:,:49]
    proposed = {}
    timings = []
    functions = ("hia","direct","adam")
    for n in range(9):
        cycle = n%3
        times = {}
        for k in functions[cycle:]+functions[:cycle]:
            begin = monotonic_ns()
            if k=="hia":
                wire = packet(g,h)
                encoded = dict(bytes_hex=wire.hex())
                mid = monotonic_ns()
                require(encoded==case["arguments"][0],"input packet")
                x,info = solve(kernel,case,end)
                pre = monotonic_ns()
                v = project(x,radius)
                stop = monotonic_ns()
                times.update(pack_ns=mid-begin,project_ns=stop-pre,**info)
                require(np.array_equal(x,ref),"RNE")
            else:
                v = (direct if k=="direct" else adam)(rows,radius)
                stop = monotonic_ns()
            times[k+"_total_ns"] = stop-begin
            require(np.array_equal(proposed.setdefault(k,v),v),"repeat drift")
        timings.append(times)
    require(np.array_equal(project(ref,radius),proposed["hia"]),"projection")
    identities = read(SHARED,"lock.json")["models"]
    for k,arm in (("direct","cells8"),("adam","adam")):
        require(sha256(proposed[k].astype("<f8").tobytes()).hexdigest()==identities[arm]["recipe"]["sha256"],
                "comparator lock")
    return timings


def compare(assets,hias):
    ctx,actor,own,_,model,_,old,impl,_ = assets
    exposed = previous(impl)
    seed = int((ROUTE/"seed.txt").read_text(),16)
    follow = impl.w.sample(seed,1024,"dominance")
    results = {}
    for tag,items in (("shared",exposed),("dominance",follow)):
        stats = {k:Counter() for k in hias}
        seal = sha256()
        for p in items:
            base = compile_e6(ctx,actor,p)
            pairs = {k:[compile_e6(ctx,x,p)[:3] for x in (old[k],new)]
                     for k,new in hias.items()}
            trees = {"baseline":base[2]}
            for k,(u,v) in pairs.items():
                trees[k] = u[2]
                trees[k+"_hia"] = v[2]
            table = evaluations(ctx,p,own,model,trees)
            choices = {k:preferred(table["baseline"],y) for k,y in table.items()}
            for k,(u,v) in pairs.items():
                c = stats[k]
                for label,a,b in zip(("raw","cut","rescheduled"),u,v,strict=True):
                    c[label+"_mismatch"] += int(a!=b)
                c["raw_changed"] += int(v[0]!=base[0])
                c["prefix_mismatch"] += int(safe(base[0],u[0])!=safe(base[0],v[0]))
                c["routed_changes"] += int(choices[k+"_hia"])
                c["selection_mismatch"] += int(choices[k]!=choices[k+"_hia"])
                final = v[2] if choices[k+"_hia"] else base[2]
                prior = u[2] if choices[k] else base[2]
                c["final_mismatch"] += int(final!=prior)
            seal.update(ctx.canonical([p,pairs,choices]).encode())
        results[tag] = dict(worlds=len(items),statistics=stats,trace=seal.hexdigest())
        print(tag,seal.hexdigest(),flush=True)
    return results


def run(a,root):
    pins(root)
    with models(a) as (assets,_),TemporaryDirectory(dir=a.out) as tmp:
        kernel = build(root,Path(tmp))
        rows,radius = frames(a,assets)
        native = read(HERE,"native.json")
        ctx,impl = assets[0],assets[7]
        raw = a.checkpoint.read_bytes()
        actors,records = {},{}
        for n in SIZES:
            case,report,x,_ = compute(kernel,rows[:n],radius)
            require(report==native[str(n)],"native identity")
            name = "cells"+str(n)
            edited,identity = material(impl,ctx,raw,x,radius)
            require(F(identity["squared"])<=radius*radius,"actual radius")
            actors[name],records[name] = edited,identity
        save(a.out,"writeback.json",records)
        measurements = bench(kernel,rows,radius)
        save(a.out,"timing.json",dict(rotations=measurements))
        start = monotonic_ns()
        results = compare(assets,actors)
        elapsed = monotonic_ns()-start
        save(a.out,"results.json",results)
        save(a.out,"replay_time.json",dict(wall_ns=elapsed))
        pins(root)


if __name__=="__main__":
    run(parse(),Path(os.environ["HN"]))
