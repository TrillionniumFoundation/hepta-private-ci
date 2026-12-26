"""Whole tasks at each owner. Only sufficient statistics are needed for aggregation."""
from collections import Counter
import json
from pathlib import Path
import sys
from time import perf_counter_ns

import numpy as np
from scipy.linalg import solve
from scipy.linalg.blas import dsyrk

from prefix import DOMAINS
from ..fit import SEEDS,stamp
from ..model import check
from ..teacher_transfer.streams import ARMS,TEACHERS,donors,inventory,matched
from ..teacher_stack.select import task_ids
from .lock import HERE,bind
from .wire import (DENSE,LOCAL,N,REPLICA,SPARSE,TRI,body,compact,frame,raw_rows,restore,serialize)


REMOVED = 3


def stats(x,y):
    a = np.c_[np.ones(len(x)),x]
    return np.r_[dsyrk(1.,a.T,lower=0)[TRI],a.T@y.astype(float)]


def solve_model(v,penalty=4.):
    a = np.zeros((N,N))
    a[TRI] = v[:-N]
    a.flat[::N+1] += penalty
    target = v[-N:]
    beta = solve(a,target,lower=False,assume_a="pos")
    residual = np.max(abs((a+np.triu(a,1).T)@beta-target))
    check(np.isfinite(beta).all() and residual<1e-8,"normal equations")
    return beta,float(residual)


def transmit(v,owner,n,charges,clock):
    start = perf_counter_ns()
    dense,charges["dense"] = serialize(DENSE,owner,n,v.astype("<f8").tobytes())
    u = np.frombuffer(dense,"<f8")
    split = perf_counter_ns()
    sparse,charges["sparse"] = serialize(SPARSE,owner,n,compact(v))
    z = restore(sparse)
    end = perf_counter_ns()
    check(z.tobytes()==u.tobytes()==v.tobytes(),"statistics")
    clock.update(dense=split-start,sparse=end-split)
    return z


def train(x,y,ids,reference):
    tick = perf_counter_ns()
    v = stats(x,y)
    center,r0 = solve_model(v)
    clock = Counter(center=perf_counter_ns()-tick)
    check(all(np.array_equal(center,r) for r in reference),"direct head")
    charges,owners,parts = Counter(),[],[]
    average = np.zeros(N)
    rlocal = []
    for owner in range(8):
        take = ids%8==owner
        a,b = x[take],y[take]
        n = len(a)
        owners.append(n)
        check(0<n<=512,"owner size")
        start = perf_counter_ns()
        local = stats(a,b)
        clock["moments"] += perf_counter_ns()-start
        size = Counter()
        if owner:
            local = transmit(local,owner,n,size,clock)
            start = perf_counter_ns()
            size["raw"] = raw_rows(owner,a,b)
            clock["raw"] += perf_counter_ns()-start
        parts.append(local)
        start = perf_counter_ns()
        beta,res = solve_model(local,4.*n/len(x))
        rlocal.append(res)
        split = perf_counter_ns()
        if owner:
            blob,size["model"] = serialize(LOCAL,owner,n,beta.astype("<f8").tobytes())
            beta = np.frombuffer(blob,"<f8")
        clock.update(local_solve=split-start,model=perf_counter_ns()-split)
        average += (n/len(x))*beta
        charges.update(size)
    start = perf_counter_ns()
    total = sum(parts,np.zeros_like(v))
    pooled,r1 = solve_model(total)
    split = perf_counter_ns()
    removed,r2 = solve_model(total-parts[REMOVED])
    cut = perf_counter_ns()
    retained = ids%8!=REMOVED
    rebuilt,r3 = solve_model(stats(x[retained],y[retained]))
    end = perf_counter_ns()
    clock.update(merge=split-start,subtract=cut-split,rebuild=end-cut)
    for owner in range(1,8):
        pkt = frame(REPLICA,owner,1,pooled.astype("<f8").tobytes())
        check(np.array_equal(np.frombuffer(body(pkt,REPLICA,owner,1),"<f8"),pooled),"model copy")
        charges["replicas"] += len(pkt)
    check(np.linalg.norm(pooled)<=21.,"norm")
    diff = lambda l,r:float(np.max(abs(l-r)))
    record = dict(rows=len(y),owners=owners,bytes=dict(charges),norm=float(np.linalg.norm(pooled)),
                  max_residual=max(r0,r1,r2,r3,*rlocal),merged=diff(center,pooled),
                  averaged=diff(center,average),withdrawal=diff(removed,rebuilt),
                  moments=diff(total,v))
    return dict(center=center,merged=pooled,average=average,removed=removed,rebuilt=rebuilt),record,dict(clock)


def fit(archive,relay,reduction,compact,teacher,stack,folder):
    lock,data,prior = bind(relay,reduction,compact,teacher,stack)
    check(lock==json.loads((HERE/"source.json").read_text()),"binding")
    start = perf_counter_ns()
    panels,models,clock = {},{},{}
    for domain in DOMAINS:
        rows,roster,audit = inventory(archive,domain,True)
        check(dict(roster=roster,audit=audit)==prior["inventory"][domain],"projection")
        for target in TEACHERS:
            panel = domain+"_"+target
            left,right = donors(target)
            training,meta = matched(rows[left],rows[right])
            check(meta==prior["panels"][panel]["training"],"budget")
            ids = task_ids(rows[left],rows[right],meta)
            for arm in ARMS:
                x,y = training[arm]
                key = f"{panel}_{arm}"
                ref = [data[f"{panel}_{seed}_{arm}_both"] for seed in SEEDS]
                state,panels[key],clock[key] = train(x,y,ids,ref)
                for name,w in state.items():
                    models[key+"_"+name] = w
    folder = Path(folder)
    folder.mkdir(exist_ok=True,parents=True)
    np.savez(folder/"direct.npz",**models)
    elapsed = dict(total=perf_counter_ns()-start,panels=clock)
    (folder/"train.json").write_text(json.dumps(elapsed,sort_keys=True,indent=1))
    return dict(source=lock,stamp=stamp(models),panels=panels)


if __name__=="__main__":
    print(json.dumps(fit(*sys.argv[1:]),sort_keys=True,indent=1,allow_nan=False))
