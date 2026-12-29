"""Rank-constrained multivariate ridge on hidden states only."""
from time import perf_counter_ns as clock

import torch

from image_readout import CUTS,GRID,require
from temporal_state import SUBS

K = 64


def vectors(z,arm):
    if arm=="last":
        return z[:,-1].double()
    if arm=="four":
        return z[:,SUBS].flatten(1).double()
    require(arm=="all","states")
    return z.flatten(1).double()


def weighted(x,y,ids):
    # The full data are indexed, not coalesced by floating point proximity.
    i,c = ids.unique(return_counts=True)
    a,b = x[i],y[i]
    count = c.double()[:,None]/len(ids)
    xm = (count.T@a)[0]
    ym = (count.T@b)[0]
    sd = (count.T@(a-xm).square())[0].sqrt().clamp_min(1.e-12)
    err = max(float((xm-x[ids].mean(0)).abs().max()),
              float((ym-y[ids].mean(0)).abs().max()),
              float((count.T@a.square()-x[ids].square().mean(0)).abs().max()),
              float((count.T@b.square()-y[ids].square().mean(0)).abs().max()))
    require(err<1.e-11 and int(c.sum())==len(ids),"moments")
    return count.sqrt()*((a-xm)/sd),count.sqrt()*(b-ym),xm,sd,ym,err


def solve(x,y,g,c,dual,rate):
    mat = g+torch.eye(len(g),dtype=g.dtype)*rate
    chol = torch.linalg.cholesky(mat)
    if dual:
        alpha = torch.cholesky_solve(y,chol)
        b = x.T@alpha
        # B = X' alpha. One refinement in the smaller dual system if needed.
        e = y-x@b
        if float((x.T@e-rate*b).abs().max())>1.e-8:
            b = b+x.T@torch.cholesky_solve(e-rate*alpha,chol)
    else:
        b = torch.cholesky_solve(c,chol)
    res = float((x.T@(x@b-y)+rate*b).abs().max())
    kernel = c.T@b
    eig,vec = torch.linalg.eigh(.5*(kernel+kernel.T))
    v = vec[:,-K:]
    e = b@v
    ortho = float((v.T@v-torch.eye(K,dtype=v.dtype)).abs().max())
    obj = ((x@e@v.T-y).square().sum()+rate*e.square().sum())
    optimum = y.square().sum()-eig[-K:].sum()
    gap = float((obj-optimum).abs())
    require(res<1.e-6 and gap<1.e-6 and ortho<1.e-11 and float(eig.min())>-1.e-6,"solution")
    return e,v,[res,ortho,float(obj),gap]


def predict(fit,x):
    xm,sd,ym,e,v = fit
    code = ((x-xm)/sd)@e
    require(code.shape==(len(x),K),"message")
    return (code@v.T+ym).clamp(0,1).reshape(-1,28,28)


def fit_rank(arm,z,images,index,valid,truth):
    start = clock()
    x = vectors(z,arm)
    y = images.flatten(1).double()
    q = vectors(valid,arm)
    pack = clock()-start
    rows = []
    winner = None
    prepared = []
    for step in CUTS:
        begin = clock()
        a,t,xm,sd,ym,d = weighted(x,y,index[:step*32])
        mid = clock()
        dual = a.shape[1]>len(a)
        g = a@a.T if dual else a.T@a
        c = a.T@t
        prepared.append([step,len(a),d,mid-begin,clock()-mid])
        for rate in GRID:
            begin = clock()
            e,v,stats = solve(a,t,g,c,dual,rate)
            trial = (xm,sd,ym,e,v)
            loss = float((predict(trial,q)-truth.double()).square().mean())
            rows.append([step,rate,loss,*stats,clock()-begin])
            if winner is None or loss<rows[winner][2]:
                winner = len(rows)-1
                chosen = trial
    return chosen,dict(width=x.shape[1],param=K*(x.shape[1]+784),
             stats=2*x.shape[1]+784,pack=pack,prepared=prepared,cases=rows,
             winner=winner,fit_ns=clock()-start)
