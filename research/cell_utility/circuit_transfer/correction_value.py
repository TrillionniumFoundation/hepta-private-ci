"""Price a prompt-level three-way action inside the pinned read-only Bellman table."""
from collections import Counter,defaultdict
from fractions import Fraction as F
from functools import lru_cache

import clarify as q

PHASES = (0,18,20)
PRICE = F(1,10)


def subset(w):
    return w.public==(False,3)


def play(policy,world,correct,choice,flip):
    # The word changes only the policy input. The desired set never changes.
    direction = -1 if choice==2 else choice
    d,asked = 0,q.NONE
    while True:
        s = (world.public,direction,world.items[:d],asked)
        op = policy[s]
        if op>=0:
            q.check(op<1<<d,"unobserved")
            return q.V(int(op==world.wanted),1+d,int(asked!=q.NONE))
        if op==q.READ:
            q.check(d<3,"budget")
            d += 1
        else:
            i = -op-2
            q.check(correct>0 and 0<=i<d and asked==q.NONE,"clarification")
            asked = i,((world.wanted>>i)&1)^flip


@lru_cache(None)
def matrix(correct):
    q.check(correct in PHASES,"feedback")
    g = q.Game(True,3,correct or 20)
    target,policy,_ = g.solve(PRICE,bool(correct))
    table = defaultdict(list)
    for w in q.law():
        varied = subset(w)
        q.check(varied==(w.kind in ("correction","either")),"public applicability")
        label = (w.direction if w.direction!=-1 else 2) if varied else 3
        for choice in (range(3) if varied else (2,)):
            for flip,mass in ((0,correct or 20),(1,20-(correct or 20))):
                if mass:
                    v = play(policy,w,correct,choice,flip)
                    table[label,choice].append(q.V(*(x*mass for x in v)))
    r = {k:q.total(v) for k,v in table.items()}
    q.check(q.total([r[3,2]]+[r[i,i] for i in range(3)])==target,"scope")
    implicit = q.Game(False,3,correct or 20).solve(PRICE,bool(correct))[0]
    q.check(q.total([r[3,2]]+[r[i,2] for i in range(3)])==implicit,"unknown")
    return r


def price(labels,outputs,correct=18):
    q.check(len(labels)==len(outputs)>0,"alignment")
    n = Counter(int(t) for t in labels)
    q.check(set(n)=={0,1,2},"label support")
    counts = Counter((int(t),int(y)) for t,y in zip(labels,outputs))
    table = matrix(correct)
    vals = [table[3,2]]
    for (t,y),count in counts.items():
        q.check(y in (0,1,2),"output")
        vals.append(q.V(*(F(x*count,n[t]) for x in table[t,y])))
    return q.total(vals)


def net(v):
    return v.net(PRICE)/(q.N*q.D)


def show(labels,outputs,correct):
    v = price(labels,outputs,correct)
    return dict(net=str(net(v)),hits=str(F(v.hit,q.D)),
                reads=str(F(v.read,q.D)),asks=str(F(v.ask,q.D)))
