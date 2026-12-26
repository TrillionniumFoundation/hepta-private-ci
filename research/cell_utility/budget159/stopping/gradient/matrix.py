"""Exhaustive floating scores and learning on the very same episode-level mixture."""
from hashlib import sha256
import numpy as np
from ...reproduce import require

STEPS = (1,4,16,64,256)


def dense(batches):
    points = sorted({p for rows in batches.values() for i,row in rows for p in row["payoff"]})
    index = {x:j for j,x in enumerate(points)}
    n = len(batches[0])
    require(n and len({i for i,_ in batches[0]})==n,"initial worlds")
    weights = np.zeros((n,len(points)))
    expense = np.zeros(n)
    matrix = np.empty((len(batches),len(points)))
    calls = np.empty(len(batches))
    for level,updates in enumerate(batches.values()):
        for i,row in updates:
            require(0<=i<n,"index")
            weights[i].fill(0.)
            for p,w in row["payoff"].items():
                weights[i,index[p]] = float(w)
            expense[i] = float(row["calls"])
        matrix[level] = weights.mean(axis=0)
        calls[level] = expense.mean()
    require(np.max(np.abs(matrix.sum(axis=1)-1.))<1e-12 and matrix.min()>=0,"probability")
    return matrix,np.array(points,dtype=np.float64),calls


def pure(m,r,c):
    eta = -r[np.argmax(m.cumsum(axis=1)>=.05,axis=1)]
    excess = np.maximum(-r[None,:]-eta[:,None],0.)
    return m@r-.25*eta-5*(excess*m).sum(axis=1)-c/100


def trace(weights,values):
    w = weights.detach().numpy().copy()
    return dict(level=int(w.argmax()),largest=float(w.max()),score=float(values.detach()),
                digest=sha256(w.astype("<f8").tobytes()).hexdigest())


def tensor(data):
    import torch
    return tuple(torch.from_numpy(v) for v in data)


def objective(t,data,z):
    m,r,c = data
    w = t.softmax(z,dim=0)
    mix = w@m
    # Piecewise optimal eta. At a tie this is one active supporting plane.
    eta = -r[t.searchsorted(mix.detach().cumsum(0),.05)]
    g = r-5*t.clamp(-r-eta,min=0.)
    return mix@g-.25*eta-w@c/100,w,g


def step(t,data,z,optimizer,bp):
    optimizer.zero_grad(set_to_none=True)
    with t.set_grad_enabled(bp):
        j,w,g = objective(t,data,z)
        if bp:
            (-j).backward()
        else:
            m,_,c = data
            slope = m@g-c/100
            z.grad = -w*(slope-w@slope)
    optimizer.step()


def learn(t,data,bp,record):
    z = t.zeros(len(data[0]),dtype=t.float64,requires_grad=True)
    adam = t.optim.Adam([z],lr=.1)
    weights,history = {},{}
    for i in range(1,STEPS[-1]+1):
        step(t,data,z,adam,bp)
        if i in STEPS:
            with t.no_grad():
                j,w,_ = objective(t,data,z)
            history[str(i)] = trace(w,j)
            if i in (1,STEPS[-1]):
                weights[i] = w.numpy().copy()
            if i==1:
                record()
    return history,weights
