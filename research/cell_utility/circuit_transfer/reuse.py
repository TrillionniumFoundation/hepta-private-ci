"""Source-isolated fitting for cross-teacher reuse. No test block is needed here."""
from dataclasses import dataclass
from fractions import Fraction as Q
from itertools import product
import json
from pathlib import Path
import sys

import numpy as np
from scipy.linalg import solve

import latent_controls as q
from latent_controls import l,lf,st,check,TOPICS,LR,SEEDS
from latent import f,D,K,TARGETS

SIZES = (8,32,128)
L2 = (.25,4.,64.)
RIDGE = ("raw","random","hidden","skip")
BP = ("frozen","warm","fresh")
METHODS = ("copy",)+RIDGE+BP


@dataclass
class Source:
    x: np.ndarray
    y: np.ndarray
    names: tuple
    mapping: dict


def source(tape,topic,i,n):
    packets = [st.unpack(row,j)
               for j,ep in enumerate(st.training(tape,topic,TARGETS[i],n=n,recipe="own"))
               for row in ep]
    names = [p.event.name for p in packets]
    mapping = f.repair(names+[a for p in packets for a in p.history])
    actions = f.e.ORIGINAL+tuple(sorted(set(names)-set(f.e.ORIGINAL)))
    x = f.select(f.design(packets,mapping),"CT").astype(float)
    y = np.eye(len(actions))[[actions.index(a) for a in names]]
    check(x.shape==(len(names),D) and x[:,64].min()==1,"source dimensions")
    return Source(x,y,actions,mapping)


def transfer(a,b,uv):
    u0,v0 = uv
    u = np.zeros_like(u0)
    u[:65] = u0[:65]
    u[193:] = u0[193:]
    for name in sorted(set(a.mapping)&set(b.mapping)):
        for off in (65,129):
            u[off+b.mapping[name]] = u0[off+a.mapping[name]]
    v = np.zeros((K,len(b.names)))
    for j,word in enumerate(b.names):
        if word in a.names:
            v[:,j] = v0[:,a.names.index(word)]
    return u,v


def classify(x,model,kind):
    if kind in BP or kind=="copy":
        scores = q.softmax(l.logits(x,model,True))
    elif kind=="raw":
        scores = x@model[0]
    else:
        u,v,norm = model
        values = np.maximum(x@u,0.)
        if kind=="skip":
            values = np.column_stack((x,values/norm))
        scores = values@v
    return l.quantized(scores).argmax(1)


def counts(truth,lengths,pred):
    ok = truth==pred
    hits = np.add.reduceat(ok.astype(int),lengths.cumsum()-lengths)
    mean = sum(Q(int(h),int(n)) for h,n in zip(hits,lengths,strict=True))/len(lengths)
    return [str(mean),int(ok.sum()),int((ok&(truth>0)).sum()),int((hits==lengths).sum()),l.digest(pred)]


def evaluate(data,model,kind):
    x,y,lens = data
    return counts(y,lens,classify(x,model,kind))


def direct(table,kind,reg,hidden=None):
    check(kind in RIDGE and reg in L2,"ridge path")
    x,y = table.x,table.y
    norm = np.ones(K)
    if kind=="raw":
        z = x
    else:
        u = l.start(D,len(table.names),870)[0] if kind=="random" else hidden.copy()
        z = np.maximum(0.,x@u)
        if kind=="skip":
            norm = np.sqrt((z*z).mean(axis=0))
            norm[norm==0] = 1
            z = np.column_stack((x,z/norm))
    a = z.T@z
    a.flat[::len(a)+1] += reg
    v = solve(a,z.T@y,assume_a="pos",check_finite=False)
    return (v,) if kind=="raw" else (u,v,norm)


def path(table,kind,seed,lr,hidden=None,stop=512):
    check(stop in q.STEPS and lr in LR and kind in BP,"training path")
    x,y = table.x,table.y
    if kind=="fresh":
        check(seed in SEEDS,"seed")
        yield from q.path(x,y,"cross_entropy",seed,lr,stop)
        return
    check(seed is None and hidden.shape==(D,K),"source")
    v0 = np.zeros((y.shape[1],K))
    frozen = kind=="frozen"
    theta = v0 if frozen else np.vstack((hidden,v0))
    u,v = (hidden,theta.T) if frozen else (theta[:D],theta[D:].T)
    if frozen:
        z = np.maximum(0.,x@u)
    m,w = np.zeros_like(theta),np.zeros_like(theta)
    for j in range(1,stop+1):
        if frozen:
            diff = (q.softmax(z@v)-y)/len(x)
            g = (z.T@diff+q.DECAY*v).T
        else:
            du,dv = q.gradient(x,y,u,v)
            g = np.concatenate((du,dv.T))
        m *= .9
        m += .1*g
        w *= .999
        w += .001*(g*g)
        theta -= (lr/(1-.9**j))*m/(np.sqrt(w/(1-.999**j))+1e-8)
        if j in q.STEPS:
            yield j,(u.copy(),v.copy())


def options(table,kind,init):
    if kind=="copy":
        yield [],init
    elif kind in RIDGE:
        for reg in L2:
            yield [reg],direct(table,kind,reg,init[0] if init else None)
    else:
        for seed,lr in product(SEEDS if kind=="fresh" else (None,),LR):
            for step,w in path(table,kind,seed,lr,init[0] if init else None):
                yield [seed,lr,step],w


def fit(table,kind,choice,init):
    if kind=="copy":
        return init
    u = init[0] if init else None
    if kind in RIDGE:
        return direct(table,kind,choice[0],u)
    seed,lr,stop = choice
    return list(path(table,kind,seed,lr,u,stop))[-1][1]


def choose(table,dev,kind,init=None):
    scores = []
    best = None
    for spec,model in options(table,kind,init):
        rate = evaluate(dev,model,kind)[0]
        scores.append([spec,rate])
        if best is None or Q(rate)>best:
            best = Q(rate)
            winner = spec
            keep = model
    return dict(dev=scores,chosen=winner,score=str(best),weights=lf.stamp(keep)),keep


def load_public(file):
    tape = st.read(file)
    check(st.identify(tape)==json.loads((l.HERE/"symbol_receipt.json").read_bytes())["public"],
          "training data")
    return tape


def key(t,i):
    return t+"/"+TARGETS[i]


def prepare(tape):
    records = {}
    for t,i in product(TOPICS,(0,1)):
        a = source(tape,t,i,128)
        dev = l.evaluate_input(tape,t,i,a,1)
        record,uv = choose(a,dev,"fresh")
        records[key(t,i)] = dict(n=len(a.x),outputs=len(a.names),**record)
    return records


def parent(tape,t,i,lock):
    a = source(tape,t,i,128)
    ref = lock[key(t,i)]
    uv = fit(a,"fresh",ref["chosen"],None)
    check(lf.stamp(uv)==ref["weights"],"parent drift")
    return a,uv


def calibrate(tape,lock,start=0,end=6):
    output = {}
    for t,i in list(product(TOPICS,(0,1)))[start:end]:
        a,uv = parent(tape,t,i,lock)
        for n in SIZES:
            b = source(tape,t,1-i,n)
            dev = l.evaluate_input(tape,t,1-i,b,1)
            init = transfer(a,b,uv)
            paths = {k:choose(b,dev,k,init)[0] for k in METHODS}
            output[key(t,i)+"/"+str(n)] = dict(n=len(b.x),size=len(b.names),
                shared=len(set(a.mapping)&set(b.mapping)),history=len(b.mapping),paths=paths)
        check(lf.stamp(uv)==lock[key(t,i)]["weights"],"old model changed")
    return output


def locks():
    return [json.loads((l.HERE/("reuse_"+k+".json")).read_bytes()) for k in ("base","fit")]


if __name__=="__main__":
    tape = load_public(Path(sys.argv[1]))
    if len(sys.argv)==2:
        result = prepare(tape)
    else:
        check(sys.argv[2]=="adapt","operation")
        result = calibrate(tape,json.loads((l.HERE/"reuse_base.json").read_bytes()))
    print(json.dumps(result,sort_keys=True,separators=(",",":")))
