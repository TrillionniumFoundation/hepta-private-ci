"""Adaptive projected fitting and independent accounting for actual accepted models."""
from collections import Counter
from math import inf,nextafter,sqrt
from time import perf_counter_ns

import numpy as np
from scipy.linalg import solve

from ..direct_line.dyadic import U,product,ridge,summand,upward,bounds
from ..direct_line.fit import gaps
from ..direct_line.solver import accumulate,initial
from ..direct_line.wire import BOUND,DELTA,PART,TAKE,Ledger,vector
from ..direct_pcg.certificate import D,M,lift,raised
from ..direct_roots.metric import METHODS as OPTIONS,direction,factor
from ..direct_shards.wire import COUNT
from ..model import check
from .wire import COEFF,budget,charge,exchange,start,update


METHODS = ("history","diagonal","full_half","permuted")
PRIMARY = "history"
RNG = np.random.default_rng(825131)
ORDER = np.r_[0,RNG.permutation(64)+1,RNG.permutation(256)+65]


class Counts(Ledger):
    def __init__(self,plan,n):
        super().__init__(plan)
        self.n = n

    def transfer(self,op,node,raw,seq=0):
        result = super().transfer(op,node,raw,seq)
        if op==PART:
            self.n += COUNT.unpack(result)[0]
        return result


def coefficients(g,h):
    diag = np.diag(g)
    check(np.isfinite(g).all() and np.isfinite(h).all() and min(diag)>=0,"system")
    inv = np.divide(1.,np.sqrt(diag),out=np.zeros_like(diag),where=diag>0.)
    full = (g*inv[:,None])*inv[None,:]
    eig,axes = np.linalg.eigh((full+full.T)*.5)
    keep = eig>2.**-36*max(0.,float(eig[-1]))
    q = axes[:,keep]
    values = -inv*(q@((q.T@(inv*h))/eig[keep]))
    check(np.isfinite(values).all(),"weights")
    return values,int(keep.sum())


def accept(link,history,encoded,x,losses,coeff,seq):
    packed = coeff.astype("<f4").tobytes()
    new = []
    actual = upper = 0
    for node,v in enumerate(history):
        msg = link.transfer(COEFF,node,packed,seq) if node else packed
        candidate = v.candidate(np.frombuffer(msg,"<f4"))
        new.append(candidate)
        residual = encoded[node].residual(candidate)
        change = product(residual,residual)-losses[node]
        actual += change
        if node:
            raw = link.transfer(DELTA,node,BOUND.pack(upward(change)),seq)
            change = lift(BOUND.unpack(raw)[0],U)
        upper += change
    check(all(y.tobytes()==new[0].tobytes() for y in new),"common model")
    penalty = ridge(new[0],new[0])-ridge(x[0],x[0])
    actual += penalty
    upper += penalty
    check(actual<=upper,"conservative change")
    take = upper<0
    for node in range(8):
        commit = link.transfer(TAKE,node,bytes([take]),seq)[0] if node else take
        if commit:
            x[node] = new[node]
    check(all(y.tobytes()==x[0].tobytes() for y in x),"owner decision")
    return new[0],take,actual,upper


def audit(rows,basis,coeff,center,candidate,final):
    x = basis.anchor.astype(float)
    t = np.column_stack(basis.vectors).astype(float)
    u,s,_ = np.linalg.svd(t,full_matrices=False)
    u = u[:,s>np.finfo(float).eps*max(t.shape)*s[0]]
    g,h = 4.*(u.T@u),4.*(u.T@x)
    for a,y in rows:
        v = a@u
        g += v.T@v
        h += v.T@(a@x-y)
    opt = x-u@solve(g,h,assume_a="pos")
    estimated = x+t@coeff
    oracle = gaps(rows,opt,center)["gap"]
    raw = gaps(rows,estimated,center)["gap"]
    actual = gaps(rows,candidate,center)["gap"]
    chosen = gaps(rows,final,center)
    check(raw+1e-8>=oracle,"oracle")
    return [u.shape[1],oracle,raw,actual,chosen["gap"],chosen["distance"]]


FIELDS = ("rank","accepted","before","actual_change","upper_change","after",
          "certificate","radius","svd_rank","oracle","continuous","candidate","gap","distance")


def train(rows,integer,cap,center,name):
    plan = budget(cap)
    if not plan["rounds"]:
        return None,dict(plan=plan),{}
    link = Counts(plan,len(rows[0][1]))
    t0 = perf_counter_ns()
    local,d = initial(rows,link,8,True)
    check(sum(link.costs.values())==plan["setup"],"setup")
    t1 = perf_counter_ns()
    metric = "history" if name=="permuted" else name
    chol,_,_ = factor(rows[0][0],d,*OPTIONS[metric])
    q = plan["rounds"]+1
    g,h = np.zeros((q,q)),np.zeros(q)
    g[0,0] = link.n+4.
    clocks = Counter(initial=t1-t0,factor=perf_counter_ns()-t1)
    current = history = best = None
    steps = []
    for seq in range(1,q):
        tick = perf_counter_ns()
        previous = sum(link.costs.values())
        c,r,true_g,residuals = accumulate(integer,local,link,8,seq)
        v = direction(np.array([v/M for v in c]),d,chol)
        if name=="permuted":
            v = v[ORDER]
        raw = vector(v,8)
        split = perf_counter_ns()
        if seq==1:
            history = start(local,integer,residuals)
        values,losses = exchange(integer,history,residuals,raw,seq,link)
        loss = update(g,h,history[0],values,seq)
        loss += ridge(local[0],local[0])
        exact = sum(losses)+ridge(local[0],local[0])
        check(loss>=exact and (current is None or exact==current),"continuity")
        mid = perf_counter_ns()
        coeff,rank = coefficients(g[:seq+1,:seq+1],h[:seq+1])
        ready = perf_counter_ns()
        candidate,take,actual,upper = accept(link,history,integer,local,losses,coeff,seq)
        valid = perf_counter_ns()
        current = exact+(actual if take else 0)
        prior,envelope = bounds(c,r,loss,0)
        check(summand(true_g)<=envelope and current<=exact,"gradient")
        best = (prior if best is None else min(best,prior))+4*(upper if take else 0)*D*D
        check(best>=0 and sum(link.costs.values())-previous==charge(seq),"budget")
        objective = raised(best,4*M*M)
        distance = nextafter(sqrt(raised(best,16*M*M)),inf) if best else 0.
        end = perf_counter_ns()
        diagnosis = audit(rows,history[0],coeff,center,candidate,local[0])
        check(diagnosis[-2]<=objective+1e-9 and diagnosis[-1]<=distance+1e-9,"certificate")
        steps.append([rank,take,exact/U,actual/U,upward(upper),current/U,objective,distance,*diagnosis])
        clocks.update(gradient=split-tick,moments=mid-split,solve=ready-mid,
                      validation=valid-ready,certificate=end-valid,audit=perf_counter_ns()-end)
    clocks.update(total=perf_counter_ns()-t0-clocks["audit"])
    clocks["history_bytes"] = sum(v.retained() for v in history)+g.nbytes+h.nbytes
    check(sum(link.costs.values())==plan["spent"]<=cap,"ledger")
    return local[0],dict(plan=plan,costs=dict(link.costs),steps=steps),dict(clocks)
