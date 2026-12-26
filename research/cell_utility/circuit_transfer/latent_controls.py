"""Additional BP controls locked after seeing weak original training losses."""
from fractions import Fraction as Q
from itertools import product
import json
from pathlib import Path
import sys

import numpy as np

import latent_fit as lf
from latent_fit import l,st,TOPICS,SEEDS,LR,check

EXT = ("zero_linear","zero_relu","cross_entropy")
ALL = ("linear","relu")+EXT
STEPS = lf.STEPS+(512,)
DECAY = .0001


def softmax(v):
    raw = np.exp(v-v.max(1,keepdims=True))
    return raw/raw.sum(1,keepdims=True)


def gradient(x,y,u,v):
    state = np.maximum(0.,x@u)
    diff = (softmax(state@v)-y)/len(x)
    return x.T@((diff@v.T)*(state>0))+DECAY*u,state.T@diff+DECAY*v


def loss(x,y,uv):
    a = l.logits(x,uv,True)
    maximum = a.max(1)
    part = np.log(np.exp(a-maximum[:,None]).sum(1))+maximum
    return (part-np.sum(y*a,axis=1)).mean()+DECAY*sum(np.square(w).sum() for w in uv)/2


def path(x,y,kind,seed,lr,stop=512):
    check(kind in EXT and stop in STEPS,"schedule")
    relu = kind!="zero_linear"
    ce = kind=="cross_entropy"
    if not ce:
        context = l.augmented(x,y) if relu else l.moments(x,y)
    init,out = l.start(x.shape[1],y.shape[1],seed)
    theta = np.concatenate((init,np.zeros_like(out.T)))
    u = theta[:len(init)]
    v = theta[len(init):].T
    m,w = np.zeros_like(theta),np.zeros_like(theta)
    for j in range(1,stop+1):
        if ce:
            g = np.concatenate([a if i==0 else a.T for i,a in enumerate(gradient(x,y,u,v))])
        else:
            a,b = l.derivatives(u,v,context,relu)
            g = np.concatenate((a,b.T))/len(x)
        m *= .9
        m += .1*g
        w *= .999
        w += .001*g*g
        theta -= (lr/(1-.9**j))*m/(np.sqrt(w/(1-.999**j))+1e-8)
        if j in STEPS:
            yield j,(u.copy(),v.copy())


def evaluate(x,truth,lengths,uv,teacher,name):
    if name!="cross_entropy":
        return l.measure(x,truth,lengths,uv,teacher,name in ("relu","zero_relu"))
    probabilities = softmax(l.logits(x,uv,True))
    blocks = np.hsplit(probabilities,2)
    out = []
    for a in (blocks[teacher],blocks[0]+blocks[1]):
        pred = l.quantized(a).argmax(1)
        ok = pred==truth
        hits = np.add.reduceat(ok.astype(int),lengths.cumsum()-lengths)
        avg = sum(Q(int(h),int(n)) for h,n in zip(hits,lengths,strict=True))/len(lengths)
        out.append([str(avg),int(ok.sum()),int((ok&(truth>0)).sum()),
                    int((hits==lengths).sum()),l.digest(pred)])
    return out


def active(x,uv):
    h = (x@uv[0])>0
    return [int(h.any(0).sum()),int(h.sum())]


def calibrate(tape,topic,original):
    train = l.training(tape,topic)
    x,y = train.x,train.y
    dev = [l.evaluate_input(tape,topic,i,train,1) for i in (0,1)]
    scores = {name:tuple(map(Q,original["paths"][name]["dev"])) for name in ALL[:2]}
    paths = {}
    for name in EXT:
        trials = []
        best = None
        selected = None
        for seed,lr in product(SEEDS,LR):
            results = []
            for step,uv in path(x,y,name,seed,lr):
                values = [evaluate(*a,uv,i,name) for i,a in enumerate(dev)]
                score = tuple(sum(Q(v[j][0]) for v in values)/2 for j in (0,1))
                err = l.error(x,y,uv,name!="zero_linear")
                ce = round(float(loss(x,y,uv)),8) if name=="cross_entropy" else None
                meter = active(x,uv) if name!="zero_linear" else None
                results.append([step,round(err,7),*map(str,score),meter,ce])
                if best is None or score>best:
                    best = score
                    selected = dict(chosen=[seed,lr,step],dev=list(map(str,best)),active=meter,
                                    hash=lf.stamp(uv))
            threshold = next((v[0] for v in results if v[1]<=original["goal"]),None)
            trials.append(dict(seed=seed,lr=lr,runs=results,first=threshold))
        scores[name] = best
        paths[name] = dict(**selected,trials=trials)
    originals = []
    for seed,lr in product(SEEDS,LR):
        records = [[step,active(x,uv)] for step,uv in l.fit(x,y,True,seed,lr)]
        originals.append([seed,lr,records])
    return dict(paths=paths,selected=max(ALL,key=scores.get),initial_relu=originals)


def run(path):
    tape = st.read(path)
    check(st.identify(tape)==json.loads((l.HERE/"symbol_receipt.json").read_bytes())["public"],
          "training projection")
    previous = json.loads((l.HERE/"latent_lock.json").read_bytes())
    return {k:calibrate(tape,k,previous[k]) for k in TOPICS}


if __name__=="__main__":
    print(json.dumps(run(Path(sys.argv[1])),sort_keys=True,separators=(",",":")))
