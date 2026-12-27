"""Readout timing. Numerical work is single-threaded and data are resident."""
from pathlib import Path
from time import perf_counter_ns as wall, process_time_ns as cpu
from statistics import median
import json
import sys
import numpy as np
from .mass_preserve import ROUTES,prepare,fit,infer,retained
from .mass_cross import archive,basis,guarded,reverse
from .mass_inputs import code,need
from .mass_direct import best
from .mass_score import decision


def rotate(items,i):
    n = len(items)
    j = (i//2)%n
    shifted = items[j:]+items[:j]
    return shifted[::-1] if i%2 else shifted


def report(rows,keys):
    # [warm or cold, repetition, algorithm, prepare, fit, predict, total, CPU]
    groups = {}
    for bucket in ("cold","cached"):
        use = [r for r in rows if r[0]==bucket]
        by = {}
        for k in keys:
            a = [r[3:] for r in use if r[2]==k]
            need(len(a)==24,"pair count")
            by[k] = a
        summary = {k:[median(col) for col in zip(*a)] for k,a in by.items()}
        versus = {}
        for k in ("reverse","train","Bfix","B","spectral"):
            ratios = []
            for idx in (4,3):
                values = [c[idx]/b[idx] for b,c in zip(by["H"],by[k],strict=True)]
                ratios.append([median(values),sum(x>1 for x in values)])
            versus[k] = ratios
        groups[bucket] = dict(medians=summary,other_over_H=versus)
    return groups


def measure(root):
    x,p,sets,q = archive(root)
    ix,y = sets[7]
    old,test,x = q[0],q[-1],x[ix]
    lock = json.loads(Path(__file__).with_name("mass_preserve.json").read_bytes())
    warm = {k:prepare(k,old) for k in ROUTES}
    logs = []
    def run(k,cold,i):
        start = cpu()
        t = wall()
        store = prepare(k,old) if cold else warm[k]
        ready = wall()
        model = fit(k,x,y,p,old,store)
        made = wall()
        pr = best(test@(2*p))
        result = guarded(best(infer(model,test)),pr,y)
        end = wall()
        elapsed = cpu()-start
        need(decision(result)==lock["stamps"][k+"+"][-1],"timed output "+k)
        need(retained(model)==lock["structure"][k][0],"byte accounting")
        if i>=0:
            logs.append(["cold" if cold else "cached",i,k,ready-t,made-ready,
                         end-made,end-t,elapsed])
    for i in range(-2,24):
        for cold in ((True,False) if i%4 in (0,3) else (False,True)):
            for k in rotate(ROUTES,i):
                run(k,cold,i)
    _,g,_ = basis(x,warm["H"]["H"])
    d = np.eye(60)[y]-x@(2*p)
    def direct():
        return np.linalg.solve(g+np.eye(len(d)),d)
    reference = direct()
    local = []
    for i in range(-2,24):
        sample = {}
        for k in (("reverse","H") if i%2 else ("H","reverse")):
            start = wall()
            c = direct() if k=="H" else reverse(g,d)
            dt = wall()-start
            need(float(np.max(abs(c-reference)))<1e-8,"coefficients")
            sample[k] = dt
        if i>=0:
            local.append([sample["H"],sample["reverse"]])
    return dict(numpy=np.__version__,rows=logs,summary=report(logs,ROUTES),
                solve=local,solve_ratio=median(b/a for a,b in local))


if __name__=="__main__":
    print(code(measure(sys.argv[1])))
