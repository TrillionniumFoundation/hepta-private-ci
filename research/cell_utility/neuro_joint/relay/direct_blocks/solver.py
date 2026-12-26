"""Same recurrence for both preconditioners, with optional same-data reuse."""
from dataclasses import dataclass
from itertools import product
from time import perf_counter_ns

import numpy as np
from scipy.linalg import cho_factor,cho_solve

from ..direct_pcg.certificate import prepare
from ..direct_pcg.wire import REQUEST,RESPONSE,decode,vector
from ..direct_shards.fit import solve_model,stats
from ..direct_shards.wire import N
from ..model import check
from .certificate import certify
from .wire import BLOCK,S,Link,pack,unpack


METHODS = {f"{k}_{'block' if b else 'diag'}_{'warm' if w else 'zero'}":(k,b,w)
           for k,b,w in product(("i16","i8"),(True,False),(True,False))}
PRIMARY = "i16_block_warm"


@dataclass(frozen=True)
class Cache:
    diagonal: tuple
    integer: list
    gram: object
    rhs: object

    def root_bytes(self):
        return sum(x.nbytes for x in (*self.diagonal,self.gram,self.rhs) if x is not None)


def structure(a,channel,node):
    v = a[:,:S]
    check(np.isin(v,(0.,1.)).all() and np.all(v[:,0]==1.),"structural features")
    gram = v.T@v
    if node:
        n = len(a)
        raw = channel.send("setup_up",BLOCK,node,n,pack(gram,n))
        decoded = unpack(raw,n)
        check(np.array_equal(decoded,gram),"lossless counts")
        return decoded
    return gram


def initial(rows,channel,block,warm,penalty,cache):
    n = sum(len(y) for a,y in rows)
    v = np.zeros(N)
    if cache is None:
        gram = np.zeros((S,S)) if block else None
        diagonal = []
    else:
        gram,diagonal = cache.gram,cache.diagonal
        check((gram is not None)==block and (cache.rhs is None)==warm,"cache mode")
    if cache is None or warm:
        for node,(a,y) in enumerate(rows):
            size = len(a)
            if warm:
                contribution = solve_model(stats(a[:,1:],y),float(penalty)*size/n)[0]
            else:
                contribution = a.T@y
            diag = (a*a).sum(axis=0) if cache is None else None
            if node:
                contribution,diag = channel.startup(node,size,contribution,diag)
            v += (size/n)*contribution if warm else contribution
            if cache is None:
                diagonal.append(diag)
                if block:
                    gram += structure(a,channel,node)
    else:
        v = cache.rhs
    return v,tuple(diagonal),gram


def precondition(penalty,diagonal,gram):
    d = np.full(N,float(penalty))
    for local in diagonal:
        d += local
    check(np.all(d>=penalty),"diagonal")
    factor = cho_factor(gram+penalty*np.eye(S)) if gram is not None else None

    def apply(r):
        z = r/d
        if factor is not None:
            z[:S] = cho_solve(factor,r[:S],check_finite=False)
        return z
    return apply


def exchange(rows,channel,step,direction,penalty,residual=False):
    packed = vector(direction,channel.kind)
    p = decode(packed,channel.kind)
    out = (-float(penalty) if residual else float(penalty))*p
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


def solve(rows,plan,kind,block,warm,penalty,cache=None,strict=False):
    begin = perf_counter_ns()
    channel = Link(plan,kind,cache is not None,strict)
    check(channel.rounds>=int(warm),"warm reservation")
    v,diagonal,gram = initial(rows,channel,block,warm,penalty,cache)
    setup = perf_counter_ns()
    apply = precondition(penalty,diagonal,gram)
    factored = perf_counter_ns()
    if warm:
        x,r = exchange(rows,channel,1,v,penalty,True)
    else:
        x,r = np.zeros(N),v
    step = int(warm)
    count = 0
    p = apply(r)
    rr = float(r@p)
    stop = "budget"
    while step<channel.rounds:
        if rr==0.:
            stop = "zero"
            break
        step += 1
        sent,ap = exchange(rows,channel,step,p,penalty)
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
        z = apply(r)
        next_rr = float(r@z)
        p = z+(next_rr/rr)*sent
        rr = next_rr
        count += 1
    model = x.astype("<f4")
    check(np.isfinite(model).all(),"model")
    end = perf_counter_ns()
    if cache is None:
        integer = [prepare(a,y) for a,y in rows]
        cache = Cache(diagonal,integer,gram,None if warm else v)
    prepared = perf_counter_ns()
    evidence = certify(cache.integer,model,channel,penalty)
    complete = perf_counter_ns()
    receipt = channel.receipt(step)
    record = dict(spent=receipt["spent"],rounds=step,iterations=count,stop=stop,
                  recurrence=float(np.linalg.norm(r)),**evidence)
    clocks = dict(startup=setup-begin,factor=factored-setup,search=end-factored,
                  lift=prepared-end,validation=complete-prepared,total=complete-begin)
    return model,record,clocks,cache
