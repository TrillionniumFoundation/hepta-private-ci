"""Fit all widths and prefixes. No test world is generated here."""
from pathlib import Path
from statistics import median
import sys
from time import perf_counter_ns as clock
from .trace import HERE,NODES,SIZES,read,seed_at,dump,fingerprint
from .solver import (np,check,grad,backward,bounds,stack,loss,STEPS,audit,reference,
                     direct,combine,solve,update,statistics)
from ..study import digest

WIDTHS = (49,61)
PINS = ("PLAN.md","solver.py","trace.py","fit.py","test_feedback.py","evaluate.py",
        "../study.py","../envelope.py","../full/diagnostic.py","../../reproduce.py")


def pins():
    return {k:digest((HERE/k).read_bytes()) for k in PINS}


def read_nodes(folder):
    rows,reports = [],[]
    for j in range(NODES):
        f = "node-"+str(j)
        data = read(folder,f+".json")
        with np.load(folder/(f+".npz"),allow_pickle=False) as npz:
            part = tuple(npz[k] for k in ("x","z","y"))
        check(j==data["node"] and data["data"]==[fingerprint(x) for x in part])
        check(part[0].shape==(SIZES[-1],WIDTHS[-1]))
        rows.append(part)
        reports.append(data)
    check(len({k["keys"] for k in reports})==NODES)
    return rows,reports


def run_bp(part):
    t = clock()
    record,times = {},{}
    for i,w,lip in backward(part):
        times[i] = clock()-t
        record[i] = w
    return record,times,lip


def fit(parts,added,prior):
    d = parts[0][0].shape[1]
    part = stack(parts)
    w,frames = direct(parts)
    bp,_,lip = run_bp(part)
    check(np.allclose(bp[1],combine(frames)[-d:]/lip,rtol=1.e-10,atol=1.e-12))
    inc,totals = update(added,prior) if prior else (w,frames)
    err = float(np.max(np.abs(inc-w)))
    check(err<1.e-9,"increment mismatch")
    t = clock()
    verify = audit(parts,totals,inc)
    elapsed = clock()-t
    avg = np.mean([solve(f,d) for f in totals],axis=0)
    ref = reference(part)
    minimum = loss(*part,ref)
    params = dict(direct=inc,bp=bp[128],average=avg)
    cert = {}
    for k,p in {**params,"reference":ref,"bp1":bp[1],"bp16":bp[16],"origin":np.zeros(d)}.items():
        summary = bounds(part,p)
        diff = summary["value"]-minimum
        check(-1.e-8<=diff<=summary["gap_upper"]+1.e-8,"objective certificate")
        cert[k] = dict(**summary,difference=diff,digest=fingerprint(p))
    bytes_sent = sum(f.nbytes for f in totals)
    check(bytes_sent==NODES*8*d*(d+3)//2)
    record = dict(objective=cert,bytes_per_round=bytes_sent,increment_error=err,**verify)
    return params,totals,record,elapsed


def timefit(parts,added,prior,expected,reverse):
    part = stack(parts)
    runs = {k:[] for k in ["direct","increment",*("bp"+str(j) for j in STEPS)]}
    names = ("direct","bp","increment")
    for i in range(8):
        for name in names[::-1] if reverse else names:
            t = clock()
            if name=="bp":
                weights,times,_ = run_bp(part)
                check(np.array_equal(weights[128],expected["bp"]))
                if i:
                    for j,n in times.items():
                        runs["bp"+str(j)].append(n)
            else:
                w,frames = update(added,prior) if name=="increment" and prior else direct(parts)
                ns = clock()-t
                check(np.allclose(w,expected["direct"],rtol=0,atol=1.e-9))
                if i:
                    runs[name].append(ns)
    return {k:dict(ns=v,median=median(v)) for k,v in runs.items()}


def train(folder):
    nodes,receipt = read_nodes(folder)
    data = dict(nodes=receipt,inputs=pins(),seed=seed_at(HERE/"train.txt"),heads={},production=False)
    times = dict(nodes=[read(folder,f"node-{j}.times.json") for j in range(NODES)],heads={})
    params = {}
    for width in WIDTHS:
        old,prior = 0,None
        for n in SIZES:
            def panel(start):
                return [(x[start:n,:width],z[start:n],y[start:n]) for x,z,y in nodes]
            a = panel(0)
            b = panel(old)
            weights,totals,record,cost = fit(a,b,prior)
            prefix = f"d{width}_n{n*NODES}"
            data["heads"][prefix] = record
            for arm,w in weights.items():
                params[prefix+"_"+arm] = w
            times["heads"][prefix] = dict(audit_ns=cost,
                    forward=timefit(a,b,prior,weights,False),
                    reverse=timefit(a,b,prior,weights,True))
            old,prior = n,totals
            print(prefix,"verified",flush=True)
    with (folder/"weights.npz").open("xb") as f:
        np.savez(f,**params)
    dump(folder/"fit.json",data)
    dump(folder/"times.json",times)


if __name__=="__main__":
    train(Path(sys.argv[1]))
