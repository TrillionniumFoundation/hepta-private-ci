"""Exhaust every labelled pruning of a four-state tree. No shared optimizer in the reference."""
from itertools import product
import json
from pathlib import Path
from random import Random
import sys
import numpy as np
from branching import BAD,BIAS,LOCK,Program,Tree
from sense_prepare import HERE,check,digest


def plans(n):
    yield (0,)*n,0
    yield (1,)*n,0
    if n>1:
        for (a,i),(b,j) in product(plans(n//2),repeat=2):
            yield a+b,1+i+j


def exhaustive(api):
    menu = list(plans(4))
    check(len(menu)==38,"prunings")
    four = list(product(range(2),repeat=2))
    h = np.arange(-1088,961,dtype=np.int64)
    count = interior = narrowed = choices = 0
    decisions = set()
    for fee,totals in product((0,64,1088),product((-1088,0,960),repeat=4)):
        t = Tree(api,2,fee)
        for s,v in zip(four,totals,strict=True):
            t.add(s,v)
        value = [(bits,sum(x*b for x,b in zip(totals,bits,strict=True))-fee*nd) for bits,nd in menu]
        check(max(x for _,x in value)==t.v[()],"historical optimum")
        for i,s in enumerate(four):
            check(t.scores(s)==tuple(max(z for bits,z in value if bits[i]==k) for k in (0,1)),"forced")
            for j,last in enumerate(four):
                surfaces = [np.maximum.reduce([z+h*bits[j] for bits,z in value if bits[i]==k]) for k in (0,1)]
                gaps = surfaces[1]-surfaces[0]
                check(np.all(np.diff(gaps)>=0) or np.all(np.diff(gaps)<=0),"monotone")
                for half in (0,61,1024):
                    start,end = 1024-half,1024+half
                    edge = (int(gaps[start]),int(gaps[end]))
                    check(t.endpoints(s,last,half)==edge,"pending endpoints")
                    allowed = gaps[start:end+1]
                    check(allowed.min()==min(edge) and allowed.max()==max(edge),"full interval")
                    act,prob,left,right = api.propose(*edge)
                    before = np.maximum(0,allowed)
                    a = int(np.max(np.maximum(0,allowed+960)-before))
                    b = int(np.max(np.maximum(0,allowed-1088)-before))+1088
                    check(a==left and b==right and act==int(b<a),"binary minimax")
                    def loss(q):
                        return max(0,a*4096-q*960,b*4096-(4096-q)*1088)
                    check(0<=prob<=4096 and loss(prob)<=min(loss(max(0,prob-1)),loss(min(4096,prob+1))) and
                          loss(prob)<=4096*min(a,b),"mixed minimax")
                    decisions.add(act)
                    interior += int(0<prob<4096)
                    narrowed += int(half<1024 and api.propose(int(gaps[0]),int(gaps[-1]))[0]!=act)
                    count += 1
                    choices += len(allowed)
    check(decisions=={0,1},"both choices")
    return dict(plans=len(menu),contexts=count,integer_pending=choices,interior=interior,changed=narrowed)


def sequences(api):
    rng = Random(20261226)
    steps = exact = 0
    for depth in range(5):
        t = Tree(api,depth)
        truth = Tree(api,depth)
        pending = None
        for _ in range(2000):
            path = tuple(rng.randrange(3) for _ in range(depth))
            g = rng.randrange(-1088,961)
            span = abs(pending[1]+64) if pending else 0
            if span:
                span = rng.randint(span,1024)
            choice,p,l,r = t.choose(path,pending[0] if pending else None,span)
            old = truth.v[()]
            if pending:
                t.add(*pending)
                check(old==t.v[()],"first settlement")
            truth.add(path,g)
            delta = truth.v[()]-old
            check(delta-choice*g<=min(l,r) and
                  4096*delta-p*g<=max(l*4096-p*960,r*4096-(4096-p)*1088),"certified step")
            exact += int(delta-choice*g==min(l,r))
            pending = path,g
            steps += 1
        t.add(*pending)
        check(t.v==truth.v and t.g==truth.g,"tail settled")
    return dict(steps=steps,tight=exact)


def run(h):
    invalid = [h.pick(2*BIAS+1,0),h.pick(0,BAD),h.fold(BAD,0,0,0),h.fold(0,0,0,1),
               h.fold(0,2*BIAS,1,0),h.fold(0,0,1<<28,0),h.fold(0,BIAS,0,1<<26)]
    check(all(v==BAD for v in invalid),"invalid inputs")
    return dict(lock=LOCK,code=digest(Path(__file__)),tree=digest(HERE/"branching.py"),
                rejected=len(invalid),grid=exhaustive(h),online=sequences(h))


if __name__=="__main__":
    h = Program(Path(sys.argv[1]))
    try:
        print(json.dumps(run(h),sort_keys=True,indent=2))
    finally:
        h.close()
