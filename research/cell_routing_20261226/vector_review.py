"""Measure PCG after producers are closed. No test panel, no threshold selection."""
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np
from scipy.sparse import csr_matrix,vstack
from threadpoolctl import threadpool_info

from dialogue_data import load
from dialogue_eval import rates
from dialogue_fit import digest,inputs
from prefix import HERE,require
from quadratic import P,N,RIDGE,compiled,expand,explicit,lift,moments
from quadratic_eval import PINS
from vector_solver import MODES,iterate
from vector_wire import workers

BASELINE = ("ca588f3dead4a0734043113270520c802f107b2f412f197f7447962702f36f5e",
            "9c75c7cc7fc82997d448f40c5bd468718a7bd90988ff6af2276e54b243cade52")
LOCK = ("VECTOR_PLAN.md","vector_peer.cc","vector_wire.py","vector_solver.py",
        "vector_review.py","dialogue_data.py","dialogue_fit.py","dialogue_eval.py",
        "quadratic.py","quadratic_counts.cc","quadratic_eval.py","dialogue_inputs.json",
        "compact.py","prefix.py")
TOL = (.01,.001,.0001)


def checked(name,pin):
    raw = (HERE/name).read_bytes()
    require(sha256(raw).hexdigest()==pin,"baseline")
    return json.loads(raw)


def budget():
    v = [checked(f"interval{i}.json",pin)["totals"]["polarity"]["sent"]
         for i,pin in enumerate(BASELINE,1)]
    require(v[0]==v[1]==7046652,"byte baseline")
    return v[0]


def reference(tr,stats):
    doc = checked("quadratic_fit1.json",PINS[0])["methods"]["direct"]
    with compiled({}) as api:
        h = moments(api,tr.x,tr.y)
        require(sha256(h.tobytes()).hexdigest()==doc["check"]["counts_sha256"],"training reference")
        gram,rhs = expand(api,h)
    require(np.array_equal(stats,np.vstack((gram.diagonal(),rhs.T))),"distributed statistics")
    gram.flat[::P+1] += RIDGE
    theta = np.linalg.solve(gram,rhs)
    require(digest(lift(theta))==doc["digest"],"weights")
    return gram,rhs.ravel(),theta.ravel(),doc["threshold"]


def design(x):
    return vstack([csr_matrix(explicit(x[k:k+1024]),dtype=float)
                   for k in range(0,len(x),1024)],format="csr")


def results(info,rows,stats,tr,dv):
    a,b,opt,t = reference(tr,stats)
    z = design(dv.x)
    base = (stats[1,N]-b@opt)*.5
    truth = z@opt>=t/100
    info["reference"] = dict(objective=float(base),dev=rates(dv.y,truth),threshold=t,
                             counts=digest([stats])[0],bytes=budget())
    info["methods"] = {}
    for mode,stages in rows.items():
        for r in stages:
            w = r.pop("weights")
            true = b-a@w
            delta = w-opt
            gap = float(delta@(a@delta)*.5)
            bound = float(true@true/(2*RIDGE))
            require(gap<=bound+1e-12 and r["bytes"]==info["initial"]+
                    r["step"]*info["round_bytes"],"gap or traffic")
            out = z@w>=t/100
            r.update(digest=digest([w])[0],relative=float(np.linalg.norm(true)/np.linalg.norm(b)),
                     gap=gap,relative_gap=gap/base,residual_upper=bound,
                     different=int((out!=truth).sum()),dev=rates(dv.y,out))
        summary = {}
        for tol in TOL:
            obs = next((r for r in stages if r["relative_gap"]<=tol),None)
            cert = next((r for r in stages if r["residual_upper"]<=base*tol),None)
            summary[str(tol)] = {k:None if d is None else [d["step"],d["bytes"]]
                                 for k,d in (("observed",obs),("upper_bound",cert))}
        info["methods"][mode] = dict(stages=stages,first_at_or_below=summary)


def main(folder):
    require(all(x["num_threads"]==1 for x in threadpool_info()),"single BLAS")
    spec = inputs()
    tr,dv = [load(folder,k,spec[k]) for k in ("train","dev")]
    times = {}
    doc = dict(ns=times,code={k:sha256((HERE/k).read_bytes()).hexdigest() for k in LOCK})
    rows = {}
    with workers(tr,doc,times) as op:
        for mode in MODES:
            times[mode] = {}
            rows[mode] = iterate(op,mode,times[mode])
        doc.update(total_steps=op.step,total_wire_bytes=op.bytes)
        stats = op.counts.copy()
    results(doc,rows,stats,tr,dv)
    print(json.dumps(doc,sort_keys=True,separators=(",",":")))


if __name__=="__main__":
    main(Path(sys.argv[1]))
