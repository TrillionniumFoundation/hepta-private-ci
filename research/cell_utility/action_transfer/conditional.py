"""Separate probability of a call from the conditional ranking of actions."""
import numpy as np
from .archive import need
from .model import readout,WIDTH
from .factored import aggregate


def stats(x,y,parts,keys):
    # Shared input Gram and conditional Gram. The cross term for the gate is
    # the sum of all action columns. No-action cross term uses the intercept.
    n = x.shape[1]
    k = int(y.max())
    g = np.zeros((n,n))
    h = np.zeros_like(g)
    c = np.zeros((n,k))
    cost = 0
    missing = []
    for key in keys:
        train = parts==key
        a = x[train].astype(np.float64)
        b = y[train]
        mask = b!=0
        calls = np.eye(k)[b[mask]-1]
        missing.append(int((calls.sum(axis=0)==0).sum()))
        rows,_,s = aggregate(a,np.zeros((len(a),0)))
        hh,cc,t = aggregate(a[mask],calls)
        g += rows
        h += hh
        c += cc
        cost += s+t
    return g,h,c,cost,missing


def joint(g,c):
    return readout(g,np.column_stack([g[:,-1]-c.sum(axis=1),c]))


def split_head(g,h,c):
    return np.column_stack([readout(g,c.sum(axis=1)),readout(h,c)])


def fit(x,y,parts,keys,seed,mode):
    need(mode in ("linear","main","same","combined"),"variant")
    g,h,c,cost,missing = stats(x,y,parts,keys)
    w = joint(g,c) if mode=="same" else split_head(g,h,c)
    if mode=="linear":
        return (w,),dict(up=cost,down=0,missing=missing)
    rng = np.random.default_rng(seed)
    b = w@(2*rng.choice([-1,1],size=(w.shape[1],WIDTH)))
    hidden = np.tanh(x@b)
    # Each supplier adds only moments involving a hidden coordinate.
    p = np.zeros((WIDTH,WIDTH))
    q = np.zeros_like(p)
    u = np.zeros((WIDTH,x.shape[1]))
    v = np.zeros_like(u)
    r = np.zeros((WIDTH,c.shape[1]))
    for key in keys:
        mask = parts==key
        action = mask&(y!=0)
        z1 = hidden[mask]
        z2 = hidden[action]
        f,_,s = aggregate(z1,np.zeros((len(z1),0)))
        j,o,t = aggregate(z2,np.eye(c.shape[1])[y[action]-1])
        p += f
        q += j
        r += o
        u += z1.T@x[mask].astype(np.float64)
        v += z2.T@x[action].astype(np.float64)
        cost += s+t+u.nbytes+v.nbytes
    a = np.block([[p,u],[u.T,g]])
    d = np.block([[q,v],[v.T,h]])
    e = np.vstack([r,c])
    out = joint(a,e) if mode=="combined" else split_head(a,d,e)
    return (b,out),dict(up=cost,down=len(keys)*b.nbytes,missing=missing)


def simplex(a):
    sorted_row = np.sort(a,axis=1)[:,::-1]
    cutoff = (np.cumsum(sorted_row,axis=1)-1)/np.arange(1,a.shape[1]+1)
    count = (sorted_row>cutoff).sum(axis=1)
    need(min(count)>=1,"projection")
    q = np.maximum(a-cutoff[np.arange(len(a)),count-1,None],0)
    need(abs(q.sum(axis=1)-1).max()<1e-9,"probability")
    return q


def choose(x,model,rule):
    if len(model)==2:
        b,w = model
        raw = np.column_stack([np.tanh(x@b),x])@w
    else:
        raw = x@model[0]
    need(np.isfinite(raw).all(),"raw scores")
    top = raw[:,1:].argmax(axis=1)+1
    if rule=="combined":
        return raw.argmax(axis=1),top
    p = np.clip(raw[:,0],0,1)
    q = simplex(raw[:,1:]).max(axis=1)
    odds = {"main":p*q,"gate":p,"sqrt":p*np.sqrt(q)}[rule]
    return np.where(odds>1-p,top,0),top
