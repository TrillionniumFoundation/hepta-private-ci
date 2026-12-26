"""Common source order. No feature sharing across arms, repeats or clean deletion checks."""
from time import perf_counter,process_time

import numpy as np
from scipy.linalg.blas import ssyrk

from ..fit import BATCH
from ..model import Adam,check,sigmoid
from ..reduction.tree import LEVELS,forward,backward,readout,reduce,wire
from ..reduction.edit.adapt import apply,measure
from ..reduction.edit.compact.update import estimate,features,moment


ARMS = ("mixed","matched","native_bp","full","paired")
RIDGE = ("mixed","paired")


def mixed_moment(z,r):
    upper,rhs = np.zeros((241,241)),np.zeros(241)
    for i in range(0,len(z),BATCH):
        a = z[i:i+BATCH]
        b = r[i:i+BATCH].astype(np.float32)
        upper += ssyrk(1.,a.T,lower=0)
        rhs += a.T@b
    return upper,rhs


def bp(native,x,p,y):
    local = native.project_bp(x,p["w"])
    total,size = reduce(local,LEVELS)
    logits,a,h = readout(total,p)
    g = (sigmoid(logits)-y)/len(y)
    result = dict(o=g.sum(keepdims=True),r=h.T@g)
    dh = g[:,None]*p["r"]*(1-h*h)
    result.update(u=a.T@dh,c=dh.sum(axis=0))
    delta = [(dh@p["u"].T)*(1-a*a)]+[None]*7
    received = 0
    for level in reversed(LEVELS):
        for dst,src in level:
            delta[dst],length = wire(delta[src])
            received += length
    check(size==received==140*len(x),"BP traffic")
    result["w"] = native.gradient_bp(x,np.stack(delta))
    result["b"] = delta[0].sum(axis=0)
    return result


def full_gradient(x,p,y):
    logits,tape,size = forward(x,p)
    result,response = backward(p,tape,logits,y)
    check(size==response==140*len(x),"dense traffic")
    return result


def elapsed(start):
    return dict(cpu=process_time()-start[0],wall=perf_counter()-start[1])


def one_pass(native,data,groups,p,hi,method,skip):
    start = process_time(),perf_counter()
    n = sum(map(len,groups))
    states,cost,ledger = {},{},{}
    if method in RIDGE:
        total = np.zeros((241,241)),np.zeros(241)
    elif method=="matched":
        weights = dict(beta=np.zeros(241,np.float32))
        opt = Adam(weights)
    else:
        weights = {k:v.astype(np.float32) for k,v in p.items()}
        opt = Adam(weights)

    def train_head(source,z,r):
        if method in RIDGE:
            matrix = mixed_moment if method=="mixed" else moment
            ledger[source] = matrix(z,r)
            apply(total,ledger[source],1)
            return estimate(total)
        beta = weights["beta"]
        for i in range(0,len(z),BATCH):
            a = z[i:i+BATCH]
            b = r[i:i+BATCH].astype(np.float32)
            grad = 2*a.T@(a@beta-b)/len(a)+8*beta/n
            opt.update(weights,dict(beta=grad))
        return beta.copy()

    def update(x,y):
        gradient = bp(native,x,weights,y) if method=="native_bp" else full_gradient(x,weights,y)
        opt.update(weights,gradient)

    for j,take in enumerate(groups):
        if skip and j==3:
            continue
        if method in ("native_bp","full"):
            for k in range(0,len(take),BATCH):
                ix = take[k:k+BATCH]
                measure(cost,"update",update,data.x[ix],data.y[ix])
            if j in (3,7):
                state = {k:v.copy() for k,v in weights.items()}
        else:
            if method=="paired":
                z,q = measure(cost,"features",features,data.x[take],p,hi,"paired")
            else:
                z,q = measure(cost,"features",native.features,data.x[take],p,hi)
            state = measure(cost,"update",train_head,j,z,data.y[take]-q)
        if j==3:
            states["half"] = state
    states["rebuilt" if skip else "complete"] = state
    cost["charged"] = elapsed(start)
    if not skip and method in RIDGE:
        def withdraw():
            apply(total,ledger.pop(3),-1)
            return estimate(total)
        states["removed"] = measure(cost,"withdraw",withdraw)
    return states,cost


def execute(native,data,groups,p,hi,method):
    check(method in ARMS,"arm")
    states,cost = one_pass(native,data,groups,p,hi,method,False)
    fresh,clock = one_pass(native,data,groups,p,hi,method,True)
    cost["rebuild"] = clock["charged"]
    if method in RIDGE:
        states["rebuilt"] = fresh["rebuilt"]
    else:
        states["removed"] = fresh["rebuilt"]
        cost["withdraw"] = cost["rebuild"]
    cost["combined"] = {k:cost["charged"][k]+cost["withdraw"][k] for k in ("cpu","wall")}
    return states,cost
