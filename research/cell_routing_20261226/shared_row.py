"""Estimate one 28-pixel map for all rows and compose it with an output basis."""
from time import perf_counter_ns as clock

import torch

from image_readout import CUTS,GRID,require


def context(z,how):
    if how=="one":
        return z.double()
    prev = torch.cat([torch.zeros_like(z[:,:1]),z[:,:-1]],dim=1)
    if how=="swap":
        prev = torch.cat([v.roll(1,0) for v in prev.split(32)])
    elif how=="zero":
        prev = torch.zeros_like(prev)
    else:
        require(how=="two","state mode")
    return torch.cat((z,prev),dim=2).double()


def dictionaries(train):
    bases = {}
    start = clock()
    for step in CUTS:
        pixels = train[:step*32].double().flatten(1)
        mean = pixels.mean(0)
        y = pixels-mean
        _,p = torch.linalg.eigh((y.T@y)/len(y))
        basis = p[:,-64:]
        require(float((basis.T@basis-torch.eye(64,dtype=p.dtype)).abs().max())<1.e-10,"PCA")
        bases[step] = (mean,basis)
    return bases,clock()-start


def code(m,x):
    xm,sd,ym,w,center,basis = m
    raw = ((x-xm)/sd)@w+ym
    return (raw.flatten(1)-center)@basis


def decode(m,c):
    center,basis = m[-2:]
    return (c@basis.T+center).clamp(0.,1.).reshape(-1,28,28)


def fit(arm,z,train,v,truth,bases):
    start = clock()
    a,b = context(z,arm),context(v,arm)
    rows = []
    best = None
    width = a.shape[2]
    for step in CUTS:
        x = a[:step*32].reshape(-1,width)
        y = train[:step*32].double().reshape(-1,28)
        xm = x.mean(0)
        sd = x.std(0,correction=0).clamp_min(1.e-12)
        ym = y.mean(0)
        x = (x-xm)/sd
        gram = (x.T@x)/len(x)
        rhs = (x.T@(y-ym))/len(x)
        for l in GRID:
            matrix = gram+torch.eye(width,dtype=x.dtype)*l
            w = torch.cholesky_solve(rhs,torch.linalg.cholesky(matrix))
            error = float((matrix@w-rhs).abs().max())
            require(error<1.e-9,"fit")
            m = (xm,sd,ym,w,*bases[step])
            loss = float((decode(m,code(m,b))-truth.double()).square().mean())
            rows.append([step,l,error,loss])
            if best is None or loss<rows[best][3]:
                best = len(rows)-1
                chosen = m
    return chosen,dict(cases=rows,selected=best,fit_ns=clock()-start,width=width,
                    parameters=width*(28+2)+28+784*(64+1))


def compile_row(m):
    xm,sd,ym,w,center,basis = m
    offset = (ym.repeat(28)-center)@basis
    return xm,sd,w@basis.reshape(28,28,64),offset


def online(c,z,arm):
    # A single previous row plus a length-64 accumulator; no reconstructed pixels.
    xm,sd,weights,offset = c
    total = offset.expand(len(z),64).clone()
    prev = torch.zeros_like(z[:,0])
    for t in range(28):
        row = z[:,t]
        x = row if arm=="one" else torch.cat((row,prev),dim=1)
        total += ((x.double()-xm)/sd)@weights[t]
        prev = row
    return total
