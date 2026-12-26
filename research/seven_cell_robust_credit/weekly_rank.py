"""Post hoc reachability of a common rank mixture on the frozen service record."""
from fractions import Fraction
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np
from meter_source import HERE,check
from weekly_calendar import sample

R = "extra_relative"
D = "extra_direct"


def grid():
    crossings = sorted({Fraction(i,i+j) for i in range(28) for j in range(28) if i+j})
    middle = [(a+b)/2 for a,b in zip(crossings,crossings[1:])]
    return sorted(crossings+middle),len(crossings)


def priority(s,parent):
    key = (s*2+parent)*32+np.arange(27,-1,-1)
    return np.argsort(np.argsort(key,axis=1),axis=1)


def corpus(folder,work):
    reference = json.loads((HERE/"weekly_service.json").read_bytes())["one_run"]["digest"]["actions"]
    trace = (work/"forward"/"actions").read_bytes()
    check(sha256(trace).hexdigest()==reference,"trace")
    lines = [json.loads(r) for r in trace.splitlines()]
    book = json.loads((HERE/"weekly_train.json").read_bytes())["training"]
    data = [sample(folder,g,"C") for g in range(10)]
    p = []
    err = []
    parent = []
    rv = []
    dv = []
    for i,confirm in enumerate(lines):
        w,g = divmod(i,10)
        for col,price,cut in book[g]["prices_and_cuts"]:
            block = data[g][col][28*w:28*w+28]
            p.append(price)
            err.append([abs(y-x) for _,x,y in block])
            parent.append([int(x>cut) for _,x,y in block])
        rv.extend(confirm["scores"][R])
        dv.extend(confirm["scores"][D])
    a,b,c,r,d = [np.array(v,dtype=np.int64) for v in (p,err,parent,rv,dv)]
    check(b.shape==c.shape==r.shape==d.shape==(1850,28),"dimensions")
    check(28*(int(a.max())+int(b.max()))*1000000<2**63,"word size")
    return a[:,None],b,c,priority(r,c),priority(d,c)


def compute(p,err,parent,r,d,rates):
    quota = parent.sum(axis=1,keepdims=True)
    price = p*28+err.sum(axis=1,keepdims=True)
    losses = []
    hits = []
    for theta in rates:
        i,j = theta.numerator,theta.denominator-theta.numerator
        action = priority(i*r+j*d,parent)>=28-quota
        check(np.array_equal(action.sum(axis=1,keepdims=True),quota),"budget")
        cost = np.where(action,p,err).sum(axis=1,keepdims=True)
        losses.append((1000000*cost//price).reshape(5,10,37).sum(axis=2))
        hits.append((action==(err>p)).reshape(5,10,37,28).sum(axis=(2,3)))
    return np.stack(losses),np.stack(hits)


def explore(folder,work):
    rates,n = grid()
    loss,hits = compute(*corpus(folder,work),rates)
    earlier = json.loads((HERE/"weekly_verify.json").read_bytes())
    for index,arm in ((0,D),(-1,R)):
        for w,line in enumerate(earlier["weeks"]):
            check(int(loss[index,w].sum())==line[arm]["loss"],"end loss")
            check(int(hits[index,w].sum())==line[arm]["hits"],"end hits")
    weekly = loss.sum(axis=2)
    costs = weekly.sum(axis=1)
    correct = hits.sum(axis=(1,2))
    better = (costs<costs[0]) & (correct>=correct[0])
    ref = np.array([s["parent"]["loss"] for s in earlier["groups"]])
    wins = np.sum(loss.sum(axis=1)<ref[None,:],axis=1)
    ok = better & (wins>=8)
    order = sorted(range(len(rates)),key=lambda i:(costs[i],-correct[i],i))
    def record(k):
        return dict(theta=str(rates[k]),loss=int(costs[k]),hits=int(correct[k]),groups=int(wins[k]))
    # Each week the old caches reveal the preceding week's labels, including unpaid ones.
    # These are post hoc replays without new service calls.
    def evolve(mode):
        indices = []
        for w in range(5):
            if mode=="oracle":
                seen = weekly[:,w]
            elif mode=="one":
                seen = weekly[:,w-1] if w else np.zeros(len(rates),dtype=np.int64)
            else:
                seen = weekly[:,:w].sum(axis=1)
            # On ties prefer the original selected head R.
            indices.append(int(np.flatnonzero(seen==seen.min())[-1]))
        return dict(weights=[str(rates[k]) for k in indices],
                    loss=int(sum(weekly[k,w] for w,k in enumerate(indices))),
                    hits=int(sum(hits[k,w].sum() for w,k in enumerate(indices))))
    return dict(boundaries=n,profiles=len(rates),passes=int(ok.sum()),best=record(order[0]),
                best_passing=next((record(k) for k in order if ok[k]),None),
                d=record(0),r=record(-1),half=record(rates.index(Fraction(1,2))),
                per_week={m:evolve(m) for m in ("all","one","oracle")},
                count_below_direct=int((costs<costs[0]).sum()),
                data_digest=sha256(np.stack([loss,hits]).astype("<i8").tobytes()).hexdigest())


if __name__=="__main__":
    print(json.dumps(explore(*map(Path,sys.argv[1:])),sort_keys=True,indent=2))
