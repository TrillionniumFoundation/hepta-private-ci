"""Two independent ridge solves and matched, owner-preserving feedback permutations."""
from time import perf_counter_ns

import numpy as np
from scipy.linalg import solve

from prefix import DOMAINS
from ..direct_shards.wire import N,REPLICA,body,frame
from ..model import check
from ..teacher_transfer.streams import TEACHERS


def verify(a,y,center):
    check(a.dtype==np.float64 and y.dtype==np.float64 and center.dtype==np.float64 and
          a.shape==(len(y),N) and center.shape==(N,) and 0<len(y)<=512 and
          np.isfinite(a).all() and np.isin(y,(0.,1.)).all() and np.isfinite(center).all(),"rows")


def dual(a,y,center):
    gram = a@a.T
    gram.flat[::len(gram)+1] += 4.
    residual = y-a@center
    return center+a.T@solve(gram,residual,assume_a="pos")


def primal(a,y,center):
    gram = a.T@a
    gram.flat[::N+1] += 4.
    return solve(gram,a.T@y+4.*center,assume_a="pos")


def compare(a,y,center,flip):
    verify(a,y,center)
    funcs = (primal,dual) if flip else (dual,primal)
    times,solutions = {},{}
    for fn in funcs:
        tick = perf_counter_ns()
        value = fn(a,y,center)
        times[fn.__name__] = perf_counter_ns()-tick
        solutions[fn.__name__] = value
    w = solutions["dual"]
    error = float(np.max(abs(w-solutions["primal"])))
    gradient = float(np.max(abs(a.T@(a@w-y)+4.*(w-center))))
    change = float(np.sum((a@w-y)**2)+4.*np.sum((w-center)**2)-np.sum((a@center-y)**2))
    check(error<=1e-9 and gradient<=1e-8 and change<=1e-9,"local solution")
    return w,dict(difference=error,gradient=gradient,change=change),times


def permutations(blocks,key):
    domain,target,order = key.split("_")
    check(order in ("forward","reverse") and len(blocks)==8,"panel")
    controls = []
    for owner,(_,y,ids) in enumerate(blocks):
        wave = int((ids[0]//8)%4)
        check(np.all((ids//8)%4==wave) and np.all(ids%8==owner),"owner wave")
        rng = np.random.default_rng([238671,DOMAINS.index(domain),TEACHERS.index(target),wave,owner])
        shuffled = rng.permutation(y)
        check(shuffled.shape==y.shape and np.array_equal(np.sort(y),np.sort(shuffled)),"frequency")
        controls.append(shuffled)
    return controls


def replicate(centers):
    check(len(centers)==8,"roster")
    received,paid = [centers[0]],0
    for node,c in enumerate(centers[1:],1):
        raw = frame(REPLICA,node,1,c.astype("<f8").tobytes())
        data = np.frombuffer(body(raw,REPLICA,node,1),"<f8")
        check(np.array_equal(data,c) and data.shape==(N,),"center copy")
        received.append(data)
        paid += len(raw)
    return received,paid
