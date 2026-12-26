"""Quantized-direction PCG under the exact application-frame budget."""
from itertools import product
from time import perf_counter_ns

import numpy as np

from ..direct_shards.fit import solve_model,stats
from ..direct_shards.wire import N
from ..model import check
from .certificate import certify,prepare
from .wire import Channel,FORMATS,REQUEST,RESPONSE,decode,vector


METHODS = {f"{k}_{'diag' if d else 'identity'}_{'warm' if w else 'zero'}":(k,d,w)
           for k,d,w in product(FORMATS,(True,False),(True,False))}
PRIMARY = "i16_diag_warm"


def partition(x,y,ids):
    rows = []
    for i in range(8):
        take = ids%8==i
        a,b = x[take],y[take]
        check(0<len(a)<=512,"owner")
        rows.append((np.c_[np.ones(len(a)),a],b.astype(float)))
    return rows


def initial(rows,channel,diagonal,warm):
    n = sum(len(y) for a,y in rows)
    v,d = np.zeros(N),np.full(N,4.)
    for node,(a,y) in enumerate(rows):
        size = len(a)
        contribution = (solve_model(stats(a[:,1:],y),4.*size/n)[0] if warm else a.T@y)
        diag = (a*a).sum(axis=0) if diagonal else None
        if node:
            contribution,diag = channel.startup(node,size,contribution,diag)
        v += (size/n)*contribution if warm else contribution
        if diagonal:
            d += diag
    check(np.all(d>=4.),"diagonal")
    return v,d if diagonal else np.ones(N)


def exchange(rows,channel,step,direction,residual=False):
    packed = vector(direction,channel.kind)
    p = decode(packed,channel.kind)
    out = (-4. if residual else 4.)*p
    for node,(a,y) in enumerate(rows):
        if node:
            raw = channel.send("search_down",REQUEST,node,1,packed,step)
            local = decode(raw,channel.kind)
        else:
            local = p
        v = a.T@(y-a@local if residual else a@local)
        if node:
            msg = channel.send("search_up",RESPONSE,node,1,vector(v,channel.kind),step)
            v = decode(msg,channel.kind)
        out += v
    return p,out


def solve(rows,cap,kind,diagonal,warm):
    channel = Channel(cap,kind,diagonal)
    begin = perf_counter_ns()
    v,d = initial(rows,channel,diagonal,warm)
    setup = perf_counter_ns()
    if warm:
        x,r = exchange(rows,channel,1,v,True)
    else:
        x,r = np.zeros(N),v
    step = int(warm)
    count = 0
    p = r/d
    rr = float(r@p)
    stop = "budget"
    while step<channel.rounds:
        if rr==0.:
            stop = "zero"
            break
        step += 1
        sent,ap = exchange(rows,channel,step,p)
        curvature = float(sent@ap)
        if not np.isfinite(curvature) or not np.isfinite(rr):
            stop = "nonfinite"
            break
        if curvature<=0.:
            stop = "nonpositive"
            break
        alpha = rr/curvature
        candidate = x+alpha*sent
        delta = r-alpha*ap
        if not np.isfinite(candidate).all() or not np.isfinite(delta).all():
            stop = "nonfinite"
            break
        x,r = candidate,delta
        z = r/d
        next_rr = float(r@z)
        p = z+(next_rr/rr)*sent
        rr = next_rr
        count += 1
    model = x.astype("<f4")
    check(np.isfinite(model).all(),"model")
    end = perf_counter_ns()
    integer = [prepare(a,y) for a,y in rows]
    prepared = perf_counter_ns()
    evidence = certify(integer,model,channel)
    complete = perf_counter_ns()
    record = dict(**channel.receipt(step),iterations=count,stop=stop,
                  recurrence=float(np.linalg.norm(r)),certificate=evidence)
    clocks = dict(startup=setup-begin,search=end-setup,lift=prepared-end,
                  validation=complete-prepared,total=complete-begin)
    return model,record,clocks
