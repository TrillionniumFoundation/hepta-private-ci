"""A certified descent step after quantized proposals. Rejections leave all owners unchanged."""
from collections import Counter
from itertools import product
from math import inf,nextafter,sqrt
from time import perf_counter_ns

import numpy as np

from ..direct_pcg.certificate import D,M,lift,raised
from ..direct_shards.fit import solve_model,stats
from ..direct_shards.wire import COUNT,N
from ..model import check
from .dyadic import U,bounds,point,prepare,product as inner,regularizer,ridge,summand,upward
from .wire import (ANCHOR,BOUND,DELTA,GRAD,INIT,LINE,PART,PROPOSE,QUAD,SCALAR,STEP,
                   TAKE,TOTAL,Ledger,enclosure,gradient,value,vector,width,wire_plan)


METHODS = {f"s{s}_g{g}_{'diag' if d else 'identity'}":(s,g,d)
           for s,g,d in product((8,4),(8,4),(True,False))}
PRIMARY = "s8_g8_diag"


def initial(rows,link,bits,diagonal):
    n = len(rows[0][1])
    for node,(_,y) in enumerate(rows[1:],1):
        n += COUNT.unpack(link.transfer(PART,node,COUNT.pack(len(y))))[0]
    d,x = np.full(N,4.),np.zeros(N)
    for node,(a,y) in enumerate(rows):
        total = COUNT.unpack(link.transfer(TOTAL,node,COUNT.pack(n)))[0] if node else n
        beta = solve_model(stats(a[:,1:],y),4.*len(y)/total)[0]
        diag = (a*a).sum(axis=0) if diagonal else None
        if node:
            payload = vector(beta,bits)+(vector(diag,bits) if diagonal else b"")
            raw = link.transfer(INIT,node,payload)
            beta = value(raw[:width(bits)],bits).astype(float)
            if diagonal:
                diag = value(raw[width(bits):],bits).astype(float)
        x += (len(y)/n)*beta
        if diagonal:
            d += diag
    check(min(d)>=4,"positive diagonal")
    coded = vector(x,bits)
    local = [value(coded,bits)]
    for node in range(1,8):
        local.append(value(link.transfer(ANCHOR,node,coded),bits))
    check(all(v.tobytes()==local[0].tobytes() for v in local),"anchor")
    return local,d if diagonal else np.ones(N)


def accumulate(encoded,local,link,bits,seq):
    centers = regularizer(local[0])
    audit = centers.copy()
    radii = [0]*N
    residuals = []
    for node,rows in enumerate(encoded):
        residual = rows.residual(local[node])
        residuals.append(residual)
        g = rows.gradient(residual)
        audit = [x+y for x,y in zip(audit,g,strict=True)]
        if node:
            raw = link.transfer(GRAD,node,gradient(g,bits),seq)
            c,r = enclosure(raw,bits)
            check(all(abs(a-b)<=s for a,b,s in zip(g,c,r,strict=True)),"owner interval")
            radii = [x+y for x,y in zip(radii,r,strict=True)]
        else:
            c = g
        centers = [x+y for x,y in zip(centers,c,strict=True)]
    return centers,radii,audit,residuals


def quadratic(encoded,local,link,residuals,raw,bits,seq):
    directions = []
    p = value(raw,bits)
    first,second = ridge(local[0],p),ridge(p,p)
    anchor = anchor_exact = ridge(local[0],local[0])
    owner_losses = []
    for node,rows in enumerate(encoded):
        direction = value(link.transfer(PROPOSE,node,raw,seq),bits) if node else p
        directions.append(direction)
        residual = residuals[node]
        v = rows.residual(direction,False)
        a,b,c = inner(residual,v),inner(v,v),inner(residual,residual)
        owner_losses.append(c)
        anchor_exact += c
        if node:
            payload = LINE.pack(a/U,b/U,upward(c))
            received = LINE.unpack(link.transfer(QUAD,node,payload,seq))
            a,b,c = (lift(x,U) for x in received)
        first += a
        second += b
        anchor += c
    check(second>=0 and anchor>=anchor_exact,"quadratic")
    alpha = np.float32(-first/second if second else 0.)
    check(np.isfinite(alpha),"scalar")
    return directions,owner_losses,anchor,anchor_exact,alpha


def decide(encoded,local,link,directions,losses,alpha,seq):
    candidates = []
    change = actual = 0
    for node,rows in enumerate(encoded):
        step = SCALAR.unpack(link.transfer(STEP,node,SCALAR.pack(alpha),seq))[0] if node else alpha
        x = point(local[node],directions[node],step)
        candidates.append(x)
        residual = rows.residual(x)
        delta = inner(residual,residual)-losses[node]
        actual += delta
        if node:
            msg = BOUND.pack(upward(delta))
            delta = lift(BOUND.unpack(link.transfer(DELTA,node,msg,seq))[0],U)
        change += delta
    check(all(v.tobytes()==candidates[0].tobytes() for v in candidates),"candidate")
    penalty = ridge(candidates[0],candidates[0])-ridge(local[0],local[0])
    change += penalty
    actual += penalty
    check(change>=actual,"upper loss")
    accepted = change<0
    for node in range(8):
        take = link.transfer(TAKE,node,bytes([accepted]),seq)[0] if node else accepted
        if take:
            local[node] = candidates[node]
    check(all(v.tobytes()==local[0].tobytes() for v in local),"decision")
    return accepted,actual,change


def solve(rows,cap,start,search,diagonal):
    plan = wire_plan(start,search,diagonal,cap)
    if plan["rounds"]==0:
        return None,dict(plan=plan),{}
    clocks = Counter()
    t0 = perf_counter_ns()
    link = Ledger(plan)
    local,d = initial(rows,link,start,diagonal)
    anchor = local[0].copy()
    t1 = perf_counter_ns()
    encoded = [prepare(a,y) for a,y in rows]
    t2 = perf_counter_ns()
    clocks.update(initial=t1-t0,integer=t2-t1)
    steps = []
    current = best = None
    for seq in range(1,plan["rounds"]+1):
        tick = perf_counter_ns()
        center,radius,actual_g,residuals = accumulate(encoded,local,link,search,seq)
        split = perf_counter_ns()
        direction = -np.array([x/M for x in center])/d
        raw = vector(direction,search)
        directions,losses,loss,exact,step = quadratic(encoded,local,link,residuals,raw,search,seq)
        line = perf_counter_ns()
        accepted,actual,upper = decide(encoded,local,link,directions,losses,step,seq)
        valid = perf_counter_ns()
        if current is not None:
            check(current==exact,"continuity")
        change = upper if accepted else 0
        current = exact+(actual if accepted else 0)
        prior,grad_upper = bounds(center,radius,loss,0)
        check(summand(actual_g)<=grad_upper and current<=exact,"certificate")
        best = (prior if best is None else min(best,prior))+4*change*D*D
        check(best>=0,"propagated gap")
        objective = raised(best,4*M*M)
        distance = nextafter(sqrt(raised(best,16*M*M)),inf) if best else 0.
        steps.append([float(step),accepted,exact/U,actual/U,upward(upper),current/U,
                      sqrt(summand(actual_g)/(M*M)),raised(grad_upper,4*M*M),objective,distance])
        clocks.update(gradient=split-tick,proposal=line-split,validation=valid-line,
                      audit=perf_counter_ns()-valid)
    receipt = link.receipt(len(steps))
    clocks["total"] = perf_counter_ns()-t0
    record = dict(plan=plan,**receipt,steps=steps)
    return np.stack((anchor,local[0])),record,dict(clocks)
