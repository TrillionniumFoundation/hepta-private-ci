"""Paired enumeration with all local balancing moves and each budget slice."""
from hashlib import sha256
import importlib.util
import json
from pathlib import Path
from statistics import median
import sys
from time import perf_counter_ns as now

import numpy as np

from balanced_control import MODES,balanced,require,solve


PLAN = "1cf0a30b4278d91ef73a9a0aa07761389f04a608"
SOURCE = "640a638a72815344d269f831420de1b4478f845ce7db7c0d6d4269e7b4c25261"
TOL = 2e-11


def reference(path):
    require(sha256(path.read_bytes()).hexdigest()==SOURCE)
    spec = importlib.util.spec_from_file_location("frozen_finite",path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def check(oracle,k,mode):
    p = oracle.Profile(units=k,noise_profile=mode)
    t0 = now()
    old = oracle.solve(p)
    elapsed = now()-t0
    ns = []
    for j in range(7):
        t0 = now()
        choice,best,tried,by_residue = solve(k,mode)
        ns.append(now()-t0)
    # The slow part below verifies the claim. It is outside both timers.
    states,values = old["states"].astype(int),old["root_values"]
    totals = states.sum(axis=1)
    code = np.array([(k+1)**i for i in range(4)])
    ix = np.full((k+1)**4,-1,dtype=int)
    packed = states@code
    ix[packed] = np.arange(len(states))
    gains = []
    for i in range(4):
        for j in range(4):
            if i==j:
                continue
            use = states[:,i]-states[:,j]>=2
            index = ix[packed[use]-code[i]+code[j]]
            require(np.all(index>=0))
            gains.extend(values[index]-values[use])
    base = values[ix[np.array([balanced(n) for n in range(k+1)])@code]]
    slice_best = np.full(k+1,-np.inf)
    np.maximum.at(slice_best,totals,values)
    rays = [base[j::4] for j in range(min(k+1,4))]
    second = np.concatenate([np.diff(r,n=2) for r in rays])
    gaps = [abs(float(np.max(r))-a.value) for r,a in zip(rays,by_residue,strict=True)]
    maximum = max(gaps+[abs(choice.value-old["value"]),
                  abs(oracle.evaluate_policy(p,np.asarray(choice.early),np.asarray(choice.late))["value"]
                      -choice.value),float(np.max(slice_best-base)),float(np.max(second,initial=0)),
                  -float(min(gains,default=0.))])
    require(maximum<=TOL and all(sum(l)<=k and all(b>=a for a,b in zip(choice.early,l,strict=True))
                               for l in choice.late))
    # Check the target-only clipped response at EVERY pre-existing state.
    count = 0
    table = oracle.analytic_output_table(p)
    for t in range(4):
        z = states.copy()
        z[:,t] = np.clip(best,states[:,t],states[:,t]+k-totals)
        v = -np.sum((table[z]-np.eye(4)[t])**2,axis=1)-p.unit_cost*(z[:,t]-states[:,t])
        ref = oracle.roots(v,0,0,p)[0]
        maximum = max(maximum,float(np.max(abs(ref-old["late_values"][:,t]))))
        count += len(v)
    require(maximum<=TOL)
    return dict(k=k,mode=mode,states=len(states),late_response=count,moves=len(gains),
                smallest_gain=float(min(gains)) if gains else None,
                ray_differences=len(second),largest_second=float(max(second)) if len(second) else None,
                max_error=float(maximum),evaluated=tried,late_peak=best,early=choice.early,
                late=choice.late,value=choice.value,zero_early=sum(choice.early)==0,
                exhaustive_ns=elapsed,search_ns=ns,median_ns=median(ns))


def run(oracle):
    rows = [check(oracle,k,mode) for k in range(1,33) for mode in MODES]
    return dict(plan=PLAN,reference=SOURCE,tolerance=TOL,profiles=rows,
                active=False,settlement=False,
                max_error=max(r["max_error"] for r in rows),
                counts={k:sum(r[k] for r in rows) for k in
                        ("states","moves","ray_differences","late_response","evaluated","zero_early")})


if __name__=="__main__":
    oracle = reference(Path(sys.argv[1]))
    print(json.dumps(run(oracle),sort_keys=True,separators=(",",":"),allow_nan=False))
