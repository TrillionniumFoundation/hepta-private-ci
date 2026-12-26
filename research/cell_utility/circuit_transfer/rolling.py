"""One episode at a time. No old rows are stored in a running learner."""
from collections import Counter
from time import perf_counter_ns,process_time_ns

import numpy as np
from scipy.linalg import cho_factor,cho_solve

import feature_gap_fit as f
from feature_gap_fit import e,t,require

D = 257
Q = t.prefix.Q
METHODS = ("direct","recursive","cg","gradient")


def remap(old,new):
    # pick[j] is the old coordinate now represented by coordinate j.
    require(set(old)<=set(new) and len(set(old.values()))==len(old) and
            len(set(new.values()))==len(new) and all(0<=x<64 for x in (*old.values(),*new.values())),
            "incompatible bucket assignment")
    assignments = {new[n]:slot for n,slot in old.items()}
    remaining = sorted(set(range(64))-set(old.values()))
    holes = sorted(set(range(64))-set(assignments))
    assignments.update(zip(holes,remaining,strict=True))
    take = np.arange(D)
    for start in (65,129):
        take[start:start+64] = [start+assignments[i] for i in range(64)]
    return take


def expand(old,columns,values,take):
    require(len(set(old))==len(old) and len(set(columns))==len(columns) and
            set(old)<=set(columns),"lost action")
    new = np.zeros((D,len(columns)),values.dtype)
    new[:,[columns.index(k) for k in old]] = values[take]
    return new


def certified(a,h,q):
    # Count matrices and coefficient limits keep both multiplications in int64.
    require(a.dtype==h.dtype==q.dtype==np.int64 and a.shape==(len(q),len(q))
            and h.shape==q.shape and 1<=q.shape[0]<=D and 1<=q.shape[1]<=78,
            "bounded shapes")
    require(int(a.min())>=0 and int(a.max())<=65540 and int(h.min())>=0
            and int(h.max())<=65536,"counts")
    if q.min() < -8*Q or q.max()>8*Q:
        return False,None
    r = a@q-Q*h
    if r.min() < -Q//64 or r.max()>Q//64:
        return False,None
    size = int((r*r).sum())
    return size<=(Q//64)**2,size


def attempt(a,h,w):
    if not np.all(np.isfinite(w)) or np.max(np.abs(w))>9:
        return None,None
    q = np.rint(Q*w).astype(np.int64)
    ok,n = certified(a,h,q)
    return (q,n) if ok else (None,None)


def chol(a,h):
    return cho_solve(cho_factor(a.astype(float),lower=True,check_finite=False),
                     h.astype(float),check_finite=False)


def recursive(p,w,x,y):
    k = p@x.T
    small = np.eye(len(x))+x@k
    factor = cho_factor(small,lower=True,check_finite=False)
    block = np.column_stack((k.T,y-x@w))
    gain = k@cho_solve(factor,block,check_finite=False)
    update = p-gain[:,:len(p)]
    return (update+update.T)/2,w+gain[:,len(p):]


def iterative(kind,a,h,w):
    g,target = a.astype(float),h.astype(float)
    if kind=="cg":
        error = target-g@w
        sq = (error*error).sum(axis=0)
        direction = error.copy()
        for j in range(1,129):
            gd = g@direction
            denom = (gd*direction).sum(axis=0)
            scale = np.divide(sq,denom,out=np.zeros_like(sq),where=(sq>1e-24)&(denom>0))
            w = w+direction*scale
            error -= gd*scale
            new = (error*error).sum(axis=0)
            direction = error+direction*np.divide(new,sq,out=np.zeros_like(sq),where=sq>1e-24)
            sq = new
            if j%8==0:
                q,n = attempt(a,h,w)
                if q is not None:
                    return w,q,n,j
    elif kind=="gradient":
        upper = float(g.sum(axis=1).max())
        momentum = (upper**0.5-2)/(upper**0.5+2)
        candidate = w
        for j in range(1,513):
            update = candidate+(target-g@candidate)/upper
            candidate = update+momentum*(update-w)
            w = update
            if j%32==0:
                q,n = attempt(a,h,w)
                if q is not None:
                    return w,q,n,j
    else:
        raise ValueError("iterative method")
    return w,None,None,j


class Online:
    def __init__(self,kind):
        require(kind in METHODS,"solver")
        self.kind = kind
        self.map = {}
        self.labels = e.ORIGINAL
        self.w = np.zeros((D,len(self.labels)))
        self.q = np.zeros_like(self.w,dtype=np.int64)
        self.g = np.zeros((D,D),np.int64)
        self.h = np.zeros_like(self.q)
        self.p = np.eye(D)/4 if kind=="recursive" else None
        self.rows = 0
        self.clock = 0

    def suggest(self,packets):
        if not packets:
            return ()
        x = f.select(f.design(packets,self.map),"CT")
        return tuple(self.labels[j] for j in (x@self.q).argmax(1))

    def _estimate(self,active,a,h,x,y):
        steps = 0
        if self.kind=="recursive":
            if len(x):
                self.p,self.w = recursive(self.p,self.w,x,y)
            w = self.w[active]
            q,norm = attempt(a,h,w)
        elif self.kind=="direct":
            w = chol(a,h)
            q,norm = attempt(a,h,w)
        else:
            w,q,norm,steps = iterative(self.kind,a,h,self.w[active])
        return w,q,norm,steps

    def update(self,seq,packets):
        require(type(seq) is int and seq==self.clock and self.rows+len(packets)<=65536,"sequence")
        new_labels = [r.event.name for r in packets]
        labels = e.ORIGINAL+tuple(sorted((set(self.labels)|set(new_labels))-set(e.ORIGINAL)))
        require(len(labels)<=78,"output limit")
        table = f.repair(list(self.map)+new_labels+[n for p in packets for n in p.history])
        moved = sum(table[k]!=v for k,v in self.map.items())
        take = remap(self.map,table)
        permutation = moved>0
        if permutation or self.labels!=labels:
            self.h = expand(self.labels,labels,self.h,take)
            self.w = expand(self.labels,labels,self.w,take)
        if permutation:
            self.g = self.g[np.ix_(take,take)]
            if self.p is not None:
                self.p = self.p[np.ix_(take,take)]
        x = f.select(f.design(packets,table),"CT").astype(float)
        y = np.zeros((len(x),len(labels)))
        if len(x):
            y[np.arange(len(x)),[labels.index(n) for n in new_labels]] = 1
        self.g += np.rint(x.T@x).astype(np.int64)
        self.h += np.rint(x.T@y).astype(np.int64)
        active = np.flatnonzero(self.g.diagonal())
        require(len(active)>0,"no examples")
        a = self.g[np.ix_(active,active)]
        a.flat[::len(a)+1] += 4
        h = self.h[active]
        start = process_time_ns()
        w,q,norm,steps = self._estimate(active,a,h,x,y)
        retry = q is None
        if retry:
            w = chol(a,h)
            q,norm = attempt(a,h,w)
        require(q is not None,"residual certificate failed")
        self.w[active] = w
        self.q = np.zeros((D,len(labels)),np.int64)
        self.q[active] = q
        self.map,self.labels = table,labels
        self.clock += 1
        self.rows += len(packets)
        return dict(moved=moved,steps=steps,retry=int(retry),residual=norm,
                    active=len(active),solve=process_time_ns()-start)


def transaction(cell,i,events):
    t0 = perf_counter_ns()
    c0 = process_time_ns()
    guess = cell.suggest(events)
    mid = process_time_ns()
    result = cell.update(i,events)
    c1 = process_time_ns()
    result.update(wall=perf_counter_ns()-t0,cpu=c1-c0,predict=mid-c0)
    return guess,result
