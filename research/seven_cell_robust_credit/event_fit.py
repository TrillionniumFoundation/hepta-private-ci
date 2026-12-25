"""Chronological A fit and B selection. No future target enters this program."""
from fractions import Fraction as F
from hashlib import sha256
import json
from math import lcm
from pathlib import Path
import sys

from event_data import Q,fixed,sample,inputs
from event_kernel import Native,stream
from replay import read,same,HERE,digest

TAU = (1,3,7,15)
HORIZONS = (1,4)
FAMILIES = ("direct","every","periodic","event")
FILES = ("EVENT_PLAN.md","event_inputs.json","event_data.py","event_kernel.py","event_fit.py",
         "event_kernel.json","event_write.hepta","pair_lock.json","pair_peer.py","replay.py")


def pins():
    return {name:digest(HERE/name) for name in FILES}


def ident(obj):
    return sha256(json.dumps(obj,sort_keys=True,separators=(",",":")).encode()).hexdigest()


def number(q):
    return fixed(q.numerator,q.denominator)


def ridge(features,x,end):
    """One fraction-free Gram accumulation and two exact right hand sides."""
    k=len(features[0])
    gram=[[sum(v[i]*v[j] for v in features[:end])+(Q*Q//64 if i==j and i else 0)
           for j in range(k)] for i in range(k)]
    rows=[]
    for i in range(k):
        rhs=[sum(features[t][i]*(x[t+h]-x[t]) for t in range(end)) for h in HORIZONS]
        rows.append(list(map(F,gram[i]+rhs)))
    for j in range(k):
        if rows[j][j]<=0:
            raise ValueError("positive definite Gram required")
        rows[j]=[v/rows[j][j] for v in rows[j]]
        for i in range(k):
            if i!=j:
                rows[i]=[u-rows[i][j]*z for u,z in zip(rows[i],rows[j],strict=True)]
    return [[number(Q*rows[i][j+k]) for i in range(k)] for j in range(len(HORIZONS))]


def apply(x,features,weights):
    return [[v+fixed(sum(a*b for a,b in zip(w,f,strict=True)),Q) for w in weights]
            for v,f in zip(x,features,strict=True)]


def choices(x,info):
    changes=sorted(abs(x[t]-x[t-1]) for t in range(1,info["a"]))
    radii=[changes[(len(changes)*p+99)//100-1] for p in (25,50,75,90)]
    return dict(direct=[[k,0,0] for k in ("last","slope","phase","ridge")]+
                       [["ema",0,tau] for tau in TAU],
                every=[["every",1,t] for t in TAU],
                periodic=[["periodic",p,t] for p in (2,3,5,9) for t in TAU],
                event=[["event",r,t] for r in radii for t in TAU])


def forward(api,x,info,choice,weights=None):
    mode,option,tau=choice
    free=[0]*len(x)
    if mode=="last":
        return [[v,v] for v in x], free, [], None
    if mode=="slope":
        return [[v+h*(v-x[max(0,t-1)]) for h in HORIZONS] for t,v in enumerate(x)], free, [], None
    if mode=="phase":
        p=info["period"]
        def past(t,h):
            j=t+h-((h+p-1)//p)*p
            return x[j] if j>=0 else x[t]
        return [[past(t,h) for h in HORIZONS] for t in range(len(x))], free, [], None
    extra=None
    if mode=="ridge":
        f=[[Q]+[x[max(0,t-i)] for i in range(4)] for t in range(len(x))]
        costs=free
    elif mode=="ema":
        z=x[0]
        f=[[Q,0]]
        for v in x[1:]:
            z=api.trace(z,v,tau)
            f.append([Q,v-z])
        costs=[0]+[1]*(len(x)-1)
    else:
        history,pin=stream(api,x,mode,option,tau)
        f=[[Q,v-z,v-m] for v,(m,z,_,_,_) in zip(x,history,strict=True)]
        costs=[s[-1] for s in history]
        extra=(history,pin)
    if weights is None:
        weights=ridge(f,x,info["a"]-4)
    return apply(x,f,weights),costs,weights,extra


class Targets:
    def __init__(self,truth):
        self.d=lcm(*(v.denominator for v in truth))
        self.v=[int(v*self.d)*Q for v in truth]

    def loss(self,pred,start,end):
        n=end-start-4
        if n<=0:
            raise ValueError("window")
        total=sum((pred[t][j]*self.d-self.v[t+h])**2
                  for t in range(start,end-4) for j,h in enumerate(HORIZONS))
        return F(total,4*n*(self.d*Q)**2)


def price(costs,start,end):
    return F(sum(costs[start:end-4]),end-start-4)


def train(api,root,key):
    x,truth,info=sample(root,key,"fit")
    a,b=info["a"],info["b"]
    target=Targets(truth)
    scale=target.loss([[v,v] for v in x],0,a)
    if scale<=0:
        raise ValueError("variation")
    unit=scale/200
    family_costs={}
    picks={}
    for family,options in choices(x,info).items():
        trials=[]
        for slot,choice in enumerate(options):
            pred,costs,w,extra=forward(api,x,info,choice)
            loss=target.loss(pred,a,b)
            rate=price(costs,a,b)
            bill=loss+unit*rate
            row=dict(option=choice,slot=slot,weights=w,loss=float(loss),rate=float(rate),
                     net=float(bill),prediction=ident(pred),register=extra[1] if extra else None)
            trials.append((bill,row))
        best=min(trials,key=lambda tup:tup[0])
        family_costs[family]=best[0]
        picks[family]=dict(best[1],all_slots=ident([r for _,r in trials]),trials=len(trials))
    return dict(info=info,normalizer=str(scale),winner=min(family_costs,key=family_costs.get),choices=picks)


def main(root,reg,temporal,gate,out):
    api=Native(reg,temporal,gate)
    try:
        results={key:train(api,root,key) for key in inputs()}
        summary=dict(code=pins(),sources=results,calls=api.count,text=api.text)
        with out.open("x") as f:
            json.dump(summary,f,sort_keys=True,indent=2)
            f.write("\n")
        print(api.count,{k:v["winner"] for k,v in results.items()})
    finally:
        api.close()


if __name__=="__main__":
    main(*(Path(p).resolve() for p in sys.argv[1:]))
