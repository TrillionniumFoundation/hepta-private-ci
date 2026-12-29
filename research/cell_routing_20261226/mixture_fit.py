"""Fit readouts to validation inputs. No test matrix is loaded here."""
import json
from pathlib import Path
import sys
from time import perf_counter_ns

import numpy as np

from chapter_replication import check,save,digest,SEEDS,HERE
from chapter_score import vector_id
from prefix_experiment import EXPERTS
from mixture_extra import PLAN,STREAMS,FIT
from mixture_solver import solve,LIMIT

EXTRA = "c00fa0f91f31cc82feaee13e284ee743757d1511574d3fdcc87abd843bccd40b"
REFS = ("default","gru","full_equal","pair8_equal")


def index(base,extra):
    old,new = base/"streams.json",extra/"mixture_inputs.json"
    check(digest(old)==STREAMS and digest(new)==EXTRA,"inputs")
    a,b = json.loads(old.read_bytes()),json.loads(new.read_bytes())
    check(a["experts"]==b["experts"]==list(EXPERTS) and b["base"]==STREAMS and
          b["script"]==digest(HERE/"mixture_extra.py") and b["plan"]==PLAN,"binding")
    return {(r["seed"],r["key"]):(folder,r) for folder,t in ((base,a),(extra,b)) for r in t["rows"]}


def matrix(idx,seed,k):
    folder,r = idx[seed,k]
    path = folder/(str(seed)+"_"+k+".npz")
    check(path.name==r["file"] and digest(path)==r["sha"],"packet")
    with np.load(path,allow_pickle=False) as f:
        p = f["p"]
    check(vector_id(p)==r["values"] and p.shape==(r["targets"],7),"identity")
    return p


def references(p):
    return np.asarray([-np.log(v).mean() for v in (p[:,3],p[:,6],p.mean(axis=1),
                                                   (p[:,3]+p[:,2])*.5)])


def train(base,extra,out):
    idx = index(base,extra)
    cases = []
    for s in SEEDS:
        panels = [matrix(idx,s,k) for k in FIT]
        ref = np.stack([references(p) for p in panels])
        best = ref.min(axis=1)
        fitted = {}
        for name in ("max","mean",*FIT):
            t = perf_counter_ns()
            if name in FIT:
                j = FIT.index(name)
                fit = solve([panels[j]],[best[j]])
            else:
                fit = solve(panels,best,average=name=="mean")
            fit["ns"] = perf_counter_ns()-t
            print(s,name,fit["evaluations"],round(fit["upper"],8),round(fit["gap"],9),flush=True)
            fitted[name] = fit
        cases.append(dict(seed=s,groups=FIT,targets=[len(p) for p in panels],
                          inputs=[idx[s,k][1]["values"] for k in FIT],reference=ref.tolist(),
                          models=fitted))
    save(out,dict(plan=PLAN,primary="max",base=STREAMS,extra=EXTRA,budget=LIMIT,experts=EXPERTS,
          refs=REFS,cases=cases,scripts={k:digest(HERE/k) for k in ("mixture_fit.py",
          "mixture_solver.py","mixture_extra.py")},evaluation_only=False,
          expert_updates=0,settlement=False,production=False))


if __name__=="__main__":
    train(*(Path(x).resolve() for x in sys.argv[1:]))
