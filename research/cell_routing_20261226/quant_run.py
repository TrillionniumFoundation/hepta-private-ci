"""Budgeted inexact PCG. Final separately charged uncompressed product for every arm."""
from hashlib import sha256
import json
from pathlib import Path
import sys
from time import perf_counter_ns as clock

import numpy as np
from threadpoolctl import threadpool_info

from dialogue_data import load
from dialogue_eval import rates
from dialogue_fit import digest,inputs
from prefix import HERE,require
from quadratic import N,P,RIDGE
from quant_wire import launch
from vector_review import budget,design,reference
from vector_solver import prepare

CODE = ("QUANT_PLAN.md","quant_peer.cc","quant_wire.py","quant_run.py","vector_review.py",
        "vector_solver.py","vector_wire.py","quadratic.py","quadratic_counts.cc","quadratic_eval.py",
        "dialogue_data.py","dialogue_fit.py","dialogue_eval.py","dialogue_inputs.json","compact.py",
        "prefix.py")
ARMS = [(64,False,0)]+[(bits,center,k) for bits in (8,16) for center in (False,True)
                      for k in (0,8)]


def bound(w,b,r):
    objective = float((b[N]-w@(b+r))/2)
    upper = float(r@r/(2*RIDGE))
    lower = objective-upper
    return dict(objective=objective,gap_limit=upper,lower=lower,
                relative_upper=upper/lower if lower>0 else None,
                passes=bool(lower>0 and upper<=.01*lower))


def run(op,pre,bits,center,k,limit):
    initial,small,large = op.initial,op.charge(bits),op.charge(64)
    require(initial+large<=limit,"residual budget")
    start = op.bytes
    b = op.counts[1]
    w = np.zeros(P)
    r = b.copy()
    scale = np.linalg.norm(r)
    step = attempted = full = 0
    log = []
    stopped = "budget"
    p,rho = pre(r),None
    rho = r@p
    left = lambda:limit-initial-(op.bytes-start)
    while left()>=small+large:
        if k and step and step%k==0:
            if left()<small+2*large:
                break
            _,aw = op.product(w,64)
            full += 1
            corrected = b-aw
            log[-1].update(refreshed=float(np.linalg.norm(corrected)/scale),
                           drift=float(np.linalg.norm(corrected-r)/scale))
            r = corrected
            p = pre(r)
            rho = r@p
        if not np.isfinite(rho) or not np.isfinite(p).all() or rho<=0:
            stopped = "invalid update"
            break
        q,aq = op.product(p,bits,center)
        attempted += 1
        top,bot = r@q,q@aq
        if not np.isfinite([top,bot]).all() or min(top,bot)<=0:
            stopped = "non-descent or curvature"
            break
        alpha = top/bot
        wnext,rnext = w+alpha*q,r-alpha*aq
        if not (np.isfinite(wnext).all() and np.isfinite(rnext).all()):
            stopped = "nonfinite iterate"
            break
        w,r = wnext,rnext
        z = pre(r)
        rho2 = r@z
        p = z+(rho2/rho)*q
        rho = rho2
        step += 1
        log.append(dict(step=step,recursive=float(np.linalg.norm(r)/scale)))
    _,aw = op.product(w,64)
    full += 1
    used = op.bytes-start+initial
    require(used==initial+attempted*small+full*large<=limit,"wire")
    exact = b-aw
    return dict(weights=w,residual=exact,steps=step,attempted=attempted,checks=full,bytes=used,
                bits=bits,center=center,restart=k,stopped=stopped,log=log,
                residual_gap=float(np.linalg.norm(r-exact)/scale),
                final_relative_residual=float(np.linalg.norm(exact)/scale),
                projected=bound(w,b,exact))


def audit(rows,counts,tr,dv):
    a,b,opt,t = reference(tr,counts)
    z = design(dv.x)
    truth = z@opt>=t/100
    base = (b[N]-b@opt)*.5
    for record in rows.values():
        w,res = record.pop("weights"),record.pop("residual")
        distance = w-opt
        gap = float(distance@(a@distance)*.5)
        check = record["projected"]
        require(np.allclose(res,b-a@w,atol=5e-9,rtol=1e-9)
                and abs(check["objective"]-gap-base)<1e-7
                and gap<=check["gap_limit"]+1e-9
                and (not check["passes"] or gap<=base*.01),"audit")
        decisions = z@w>=t/100
        record.update(gap=gap,relative_gap=float(gap/base),different=int((decisions!=truth).sum()),
                      scores=rates(dv.y,decisions),digest=digest([w])[0])
    return dict(objective=float(base),threshold=t,dev=rates(dv.y,truth))


def main(folder):
    require(all(q["num_threads"]==1 for q in threadpool_info()),"thread budget")
    spec = inputs()
    tr,dv = [load(folder,key,spec[key]) for key in ("train","dev")]
    times = {}
    out = dict(code={k:sha256((HERE/k).read_bytes()).hexdigest() for k in CODE},ns=times,
               limit=budget(),methods={})
    with launch(tr,out,times) as op:
        counts = op.counts.copy()
        start = clock()
        pre = prepare(counts[0],"gaussian")
        times["shared"] = clock()-start
        for bits,center,k in ARMS:
            name = f"{bits}_{'center' if center else 'raw'}_{k}"
            start = clock()
            out["methods"][name] = run(op,pre,bits,center,k,out["limit"])
            times[name] = clock()-start
        out.update(total_bytes=op.bytes,total_rounds=op.step)
    out["reference"] = audit(out["methods"],counts,tr,dv)
    print(json.dumps(out,sort_keys=True,separators=(",",":")))


if __name__=="__main__":
    main(Path(sys.argv[1]))
