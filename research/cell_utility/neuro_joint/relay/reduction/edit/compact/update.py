"""Charge the complete pass, including packet construction and moment accumulation."""
from time import perf_counter,process_time

import numpy as np
from scipy.linalg import solve
from scipy.linalg.blas import dsyrk

from ....fit import BATCH
from ....model import Adam,check,sigmoid
from ...tree import parts,readout
from ..adapt import apply,iterative,measure


DIM = {"diagonal":81,"permuted":81,"quadratic":21,"paired":241}
ARMS = (*DIM,"matched","full")
TRI = np.triu_indices(5)


def axes():
    rng = np.random.default_rng(2412890)
    return np.array([rng.permutation(5) for _ in range(8)])


PERM = axes()


def pack(y,step):
    check(y.shape[1]==5 and np.isfinite(y).all() and (step>0).all(),"five local coordinates")
    q = np.rint(np.clip(y/step,-127,127)).astype(np.int8)
    return q.tobytes()


def unpack(raw,n,step):
    check(len(raw)==5*n and n>0 and (step>0).all(),"wire")
    code = np.frombuffer(raw,np.int8)
    check((code!=-128).all(),"reserved")
    return code.reshape(n,5)*step


def design(values,total,mode):
    n = len(total)
    out = np.empty((n,DIM[mode] if mode!="matched" else 81))
    out[:,0] = 1.
    if mode=="quadratic":
        out[:,1:6] = total
        out[:,6:] = total[:,TRI[0]]*total[:,TRI[1]]
    else:
        out[:,1:41].reshape(n,8,5)[:] = values.transpose(1,0,2)
        if mode=="paired":
            extra = out[:,41:].reshape(n,8,5,5)
            for j in range(8):
                extra[:,j] = values[j,:,:,None]*values[(j+1)%8,:,None,:]
        else:
            if mode=="permuted":
                values = np.stack([v[:,perm] for v,perm in zip(values,PERM,strict=True)])
            extra = out[:,41:].reshape(n,8,5)
            for j in range(8):
                extra[:,j] = values[j]*values[(j+1)%8]
    return out


def features(x,p,hi,mode):
    _,values = parts(x.astype(float),p)
    total = values[0].copy()
    for i,step in enumerate(hi/127,1):
        values[i] = unpack(pack(values[i],step),len(total),step)
        total += values[i]
    return design(values,total,mode),sigmoid(readout(total,p)[0])


def moment(z,r):
    # dsyrk reads the transposed view in column-major order. Only upper entries are populated.
    return dsyrk(1.,z.T,lower=0),z.T@r


def estimate(pair):
    upper,rhs = pair
    g = upper.copy()
    g.flat[::len(g)+1] += 4.
    return solve(g,rhs,lower=False,assume_a="pos")


def fit_pass(data,batches,p,hi,mode,skip=False):
    start = process_time(),perf_counter()
    if mode=="full":
        states,cost,_ = iterative(data,batches,p,hi,"full",skip)
        elapsed = dict(cpu=process_time()-start[0],wall=perf_counter()-start[1])
        return states,{**cost,"charged":elapsed}
    states,cost,ledger = {},{},{}
    n = sum(map(len,batches))
    if mode=="matched":
        model = {"beta":np.zeros(81)}
        optimizer = Adam(model)
    else:
        width = DIM[mode]
        total = np.zeros((width,width)),np.zeros(width)
    def update(j,z,r):
        if mode=="matched":
            for offset in range(0,len(r),BATCH):
                block = z[offset:offset+BATCH]
                target = r[offset:offset+BATCH]
                beta = model["beta"]
                grad = (2*block.T@(block@beta-target))/len(block)+8*beta/n
                optimizer.update(model,dict(beta=grad))
            return model["beta"].copy()
        ledger[j] = moment(z,r)
        apply(total,ledger[j],1)
        return estimate(total)
    for j,rows in enumerate(batches):
        if skip and j==3:
            continue
        z,q = measure(cost,"features",features,data.x[rows],p,hi,mode)
        v = measure(cost,"update",update,j,z,data.y[rows]-q)
        if j==3:
            states["half"] = v
    states["removed" if skip else "complete"] = v
    cost["charged"] = dict(cpu=process_time()-start[0],wall=perf_counter()-start[1])
    if mode!="matched":
        def withdraw():
            apply(total,ledger.pop(3),-1)
            return estimate(total)
        states["removed"] = measure(cost,"withdraw",withdraw)
        clean = np.zeros((width,width)),np.zeros(width)
        for change in ledger.values():
            apply(clean,change,1)
        states["clean"] = estimate(clean)
    return states,cost


def execute(data,batches,p,hi,mode):
    states,cost = fit_pass(data,batches,p,hi,mode)
    if mode in ("matched","full"):
        previous,replay = fit_pass(data,batches,p,hi,mode,True)
        cost["withdraw"] = replay["charged"]
        states.update(previous)
    return states,cost
