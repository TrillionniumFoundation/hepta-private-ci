"""Per-source statistics for a fixed first layer and signed 8-bit messages."""
from time import perf_counter,process_time

import numpy as np

from ...fit import BATCH
from ...model import Adam,check,sigmoid
from ..tree import backward,decode,encode,forward,parts,readout


LEDGER = ("tangent","linear","pair")
GD = ("matched","output","full")
STAGES = ("half","complete","removed")
DIM = dict(tangent=5,linear=41,pair=241)


def assignment(data):
    perm = np.random.default_rng(2412870).permutation(np.flatnonzero(data.half==0))
    groups = np.full(len(data.half),-1,dtype=int)
    groups[perm] = np.arange(len(perm))%8
    batches = [np.flatnonzero(groups[data.ids]==k) for k in range(8)]
    check(np.array_equal(np.sort(np.concatenate(batches)),data.rows(0)),"A coverage")
    return batches


def measure(record,key,fn,*args):
    cpu,wall = process_time(),perf_counter()
    result = fn(*args)
    cost = record.setdefault(key,dict(cpu=0.,wall=0.))
    cost["cpu"] += process_time()-cpu
    cost["wall"] += perf_counter()-wall
    return result


def star(x,p,hi,mode):
    _,values = parts(x.astype(float),p)
    for i,top in enumerate(hi,1):
        step = top/127
        code = np.rint(np.clip(values[i]/step,-127,127)).astype(np.int32)
        raw = encode(code,8)
        check(len(raw)==5*len(x),"payload mismatch")
        values[i] = decode(raw,8,len(x))*step
    total = values[0].copy()
    for entry in values[1:]:
        total += entry
    score,_,h = readout(total,p)
    probability = sigmoid(score)
    hidden = np.column_stack((np.ones(len(h)),h))
    if mode=="tangent":
        features = hidden*(probability*(1-probability))[:,None]
    elif mode=="output":
        features = hidden
    elif mode in ("linear","pair","matched"):
        linear = np.column_stack((np.ones(len(x)),values.transpose(1,0,2).reshape(-1,40)))
        if mode=="linear":
            features = linear
        else:
            product = np.empty((len(x),8,5,5))
            for k in range(8):
                product[:,k] = values[k,:,:,None]*values[(k+1)%8,:,None,:]
            features = np.column_stack((linear,product.reshape(-1,200)))
    else:
        check(mode=="full","mode")
        features = None
    return features,probability,score,hidden


def statistics(features,residual):
    return features.T@features,features.T@residual


def solve(moments):
    g,b = moments
    a = g+4*np.eye(len(b))
    v = np.linalg.solve(a,b)
    check(np.max(np.abs(a@v-b))<1e-7 and np.isfinite(v).all(),"residual")
    return v


def apply(x,change,sign):
    for old,delta in zip(x,change,strict=True):
        old += sign*delta


def closed(data,groups,p,hi,mode):
    width = DIM[mode]
    ledger,states,cost = {},{},{}
    total = (np.zeros((width,width)),np.zeros(width))
    def update(k,x,err):
        ledger[k] = statistics(x,err)
        apply(total,ledger[k],1)
        return solve(total)
    for k,take in enumerate(groups):
        x,q,_,_ = measure(cost,"features",star,data.x[take],p,hi,mode)
        v = measure(cost,"update",update,k,x,data.y[take]-q)
        if k==3:
            states["half"] = v
    states["complete"] = v
    def delete():
        apply(total,ledger.pop(3),-1)
        return solve(total)
    states["removed"] = measure(cost,"withdraw",delete)
    def clean():
        sums = (np.zeros((width,width)),np.zeros(width))
        for change in ledger.values():
            apply(sums,change,1)
        return solve(sums)
    states["clean"] = measure(cost,"sum_survivors",clean)
    return states,cost


def iterative(data,groups,p,hi,mode,drop=False):
    n = sum(map(len,groups))
    if mode=="matched":
        weights = dict(beta=np.zeros(241))
    elif mode=="output":
        weights = dict(beta=np.r_[p["o"],p["r"]])
    else:
        check(mode=="full","optimizer")
        weights = {k:v.astype(np.float32) for k,v in p.items()}
    opt = Adam(weights)
    cost,states = {},{}
    def step(x,y,known):
        if mode=="full":
            logits,tape,send = forward(x,weights)
            gradient,reply = backward(weights,tape,logits,y)
            check(send==reply==140*len(y),"tree traffic")
        else:
            z,q,_,_ = known
            beta = weights["beta"]
            if mode=="matched":
                grad = 2*z.T@(z@beta+q-y)/len(y)+8*beta/n
            else:
                grad = z.T@(sigmoid(z@beta)-y)/len(y)
            gradient = dict(beta=grad)
        opt.update(weights,gradient)
    def snapshot():
        if mode=="full":
            return {k:v.copy() for k,v in weights.items()}
        return weights["beta"].copy()
    for k,rows in enumerate(groups):
        if drop and k==3:
            continue
        for j in range(0,len(rows),BATCH):
            take = rows[j:j+BATCH]
            x,y = data.x[take],data.y[take]
            known = None if mode=="full" else measure(cost,"features",star,x,p,hi,mode)
            measure(cost,"update",step,x,y,known)
        if k==3:
            states["half"] = snapshot()
    states["removed" if drop else "complete"] = snapshot()
    return states,cost,opt.step


def run(data,groups,p,hi,mode):
    traffic = 280 if mode=="full" else 35
    served = sum(map(len,groups))
    usage = dict(pass_bytes=served*traffic,replay_bytes=0)
    def train():
        if mode in LEDGER:
            n = DIM[mode]
            usage.update(updates=8,stored_bytes=8*8*(n*n+n))
            return closed(data,groups,p,hi,mode)
        states,cost,steps = iterative(data,groups,p,hi,mode)
        usage.update(updates=steps,replay_bytes=(served-len(groups[3]))*traffic)
        return states,cost
    wall = {}
    states,cost = measure(wall,"charged",train)
    cost.update(wall)
    if mode not in LEDGER:
        previous,replay,steps = measure(cost,"withdraw",iterative,data,groups,p,hi,mode,True)
        states.update(previous)
        usage["replay_updates"] = steps
    else:
        for key in ("cpu","wall"):
            cost["charged"][key] -= cost["withdraw"][key]+cost["sum_survivors"][key]
    return states,cost,usage
