"""Match representation and objective before comparing a readout solve to Adam."""
from itertools import chain
from time import process_time_ns as cpu

import numpy as np

from ticket_env import need
from ticket_fit import D, Q, SEEDS, padded, init, forward, key, table, ridge

OBJECTIVES = ("pair","point","ce")
ARCH = ("linear","frozen","train")
RIDGE = 4.


def copy_model(w):
    return [a.copy() for a in w] if isinstance(w,list) else w.copy()


def start(which,seed):
    need(which in ARCH,"representation")
    if which=="linear":
        return np.zeros(D)
    return init(seed)


def scores(x,w):
    return forward(x,w)[0] if isinstance(w,list) else x@w


def ticks(x,w):
    if isinstance(w,np.ndarray) and w.dtype.kind=="i":
        return x.astype("<i8")@w
    return np.rint(Q*scores(x.astype(float),w)).astype("<i8")


def chosen(x,w):
    return int(ticks(x,w).argmax())


def signature(w):
    if isinstance(w,list):
        return [key(a.astype("<f8")) for a in w]
    return [key(w.astype("<i8" if w.dtype.kind=="i" else "<f8"))]


def response(s,y,valid,loss):
    """Per-decision unnormalized losses and unaveraged score derivatives."""
    pos = np.arange(len(y)),y
    if loss=="ce":
        s = np.where(valid,s,-np.inf)
        z = s-s.max(1,keepdims=True)
        r = np.exp(z)
        den = r.sum(1,keepdims=True)
        cost = np.log(den[:,0])-z[pos]
        r /= den
        r[pos] -= 1
    elif loss=="point":
        r = np.where(valid,s,0.)
        r[pos] -= 1
        cost = .5*np.sum(r*r,1)
    elif loss=="pair":
        r = np.where(valid,s-s[pos][:,None]+1,0.)
        r[pos] = 0.
        cost = .5*np.sum(r*r,1)
        r[pos] = -r.sum(1)
    else:
        raise ValueError("loss")
    return cost,r


def derivatives(x,y,valid,w,loss,which,n):
    """A sample average over decisions plus the gradient of the global prior / n."""
    z = x.reshape(-1,D)
    if which=="linear":
        logits = z@w
    else:
        logits,h = forward(z,w)
    cost,r = response(logits.reshape(valid.shape),y,valid,loss)
    r = r.ravel()/len(x)
    prior = 0. if loss=="ce" else RIDGE/n
    if which=="linear":
        penalty = w@w
        g = [z.T@r+prior*w]
    else:
        penalty = w[2]@w[2]+w[3]@w[3]
        g = [h.T@r+prior*w[2],z.T@r+prior*w[3]]
        if which=="train":
            dh = (r[:,None]*w[2])*(h>0)
            g = [z.T@dh,dh.sum(0)]+g
    return float(cost.mean()+.5*prior*penalty),g


def optim(rows,seed,loss,which,epochs=24):
    w = start(which,seed)
    a = [w] if which=="linear" else (w if which=="train" else w[2:])
    m,v = ([np.zeros_like(q) for q in a] for _ in (0,1))
    order = np.random.default_rng(seed+1000)
    panel,y,keep = padded(rows)
    t = 0
    for _ in range(epochs):
        ix = order.permutation(len(panel))
        for offset in range(0,len(ix),64):
            take = ix[offset:offset+64]
            _,g = derivatives(panel[take],y[take],keep[take],w,loss,which,len(rows))
            t += 1
            for j,e in enumerate(g):
                m[j] = .9*m[j]+.1*e
                v[j] = .999*v[j]+.001*e**2
                a[j] -= .003*(m[j]/(1-.9**t))/(np.sqrt(v[j]/(1-.999**t))+1e-8)
    need(all(np.isfinite(x).all() for x in a),"fit")
    return w


def design(rows,loss,which,seed):
    need(loss in ("pair","point") and which in ("linear","frozen"),"fixed square")
    w = start(which,seed)
    if which=="linear":
        stats = table(rows,loss=="pair")
        return w,stats[:-1].astype(float)+RIDGE*np.eye(D),stats[-1].astype(float)
    x = np.concatenate([x for x,_ in rows]).astype(float)
    u = np.column_stack([np.maximum(0.,x@w[0]+w[1]),x])
    lengths = np.array([len(x) for x,_ in rows])
    ix = np.cumsum(lengths)-lengths+np.array([j for _,j in rows])
    y = np.zeros(len(x))
    y[ix] = 1
    if loss=="pair":
        u = (np.repeat(u[ix],lengths,axis=0)-u)[y==0]
        y = np.ones(len(u))
    return w,u.T@u+RIDGE*np.eye(u.shape[1]),y@u


def cg(a,b):
    """Unpreconditioned conjugate gradients. Stop on recomputed residual."""
    x = np.zeros_like(b)
    r = b.copy()
    p = r.copy()
    rr = r@r
    threshold = 1e-11*max(1.,np.linalg.norm(b))
    if np.sqrt(rr)<=threshold:
        return x,0
    for step in range(1,8*len(b)+1):
        ap = a@p
        alpha = rr/(p@ap)
        x += alpha*p
        r -= alpha*ap
        rr1 = r@r
        if np.sqrt(rr1)<=threshold and np.linalg.norm(b-a@x)<=threshold:
            return x,step
        p = r+(rr1/rr)*p
        rr = rr1
    raise ValueError("convergence")


def solve(rows,seed,loss,which,iterative=False):
    t = cpu()
    w,a,b = design(rows,loss,which,seed)
    u = cpu()
    if iterative:
        v,it = cg(a,b)
    else:
        v,it = np.linalg.solve(a,b),0
    if which=="linear":
        w = np.rint(v*Q).astype("<i8")
    else:
        w[2],w[3] = np.split(v,2)
    end = cpu()
    rel = np.linalg.norm(a@v-b)/max(1.,np.linalg.norm(b))
    need(rel<=1e-11 and np.isfinite(v).all(),"residual")
    return w,dict(ns=end-t,solve_ns=end-u),dict(steps=it,residual=float(rel))


def measure(rows,w,loss,which):
    if which=="linear" and w.dtype.kind=="i":
        w = w.astype(float)/Q
    value,g = derivatives(*padded(rows),w,loss,which,len(rows))
    return dict(risk=value,grad_l2=float(np.sqrt(sum(np.sum(t*t) for t in g))))


def arms():
    for loss in OBJECTIVES:
        for which in ARCH:
            for seed in SEEDS:
                yield loss,which,seed,"adam"
                if loss!="ce" and which!="train":
                    if which=="linear":
                        if seed==SEEDS[0]:
                            yield loss,which,seed,"solve"
                            yield loss,which,seed,"cg"
                    else:
                        yield loss,which,seed,"solve"


def fit(buckets,repeat=3):
    need(repeat>=3,"timing")
    rows = list(chain.from_iterable(chain.from_iterable(buckets)))
    methods,records,times = {},{},{}
    for r in range(repeat):
        seq = list(arms())
        if r%2:
            seq.reverse()
        for loss,which,seed,solver in seq:
            name = "_".join((loss,which,solver,str(seed)))
            if solver=="adam":
                t = cpu()
                w = optim(rows,seed,loss,which)
                cost,extra = dict(ns=cpu()-t),{}
            else:
                w,cost,extra = solve(rows,seed,loss,which,solver=="cg")
            times.setdefault(name,[]).append(cost)
            sig = signature(w)
            if not r:
                methods[name] = w
                records[name] = dict(parameters=sig,**measure(rows,w,loss,which),**extra)
            else:
                need(sig==records[name]["parameters"],"repeat")
    return methods,records,times
