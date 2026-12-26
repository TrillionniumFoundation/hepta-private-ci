"""Compare the 64-bit implementation with unbounded integers on all small prunings."""
from fractions import Fraction
from itertools import product
import json
from math import lcm
from pathlib import Path
from random import Random
import sys

from overlap import Q,WORD
from prune import BAD,Forest,LOCK,Mixer,SCALE,error
from sense_prepare import HERE,check,digest


def plans(depth):
    for a in range(3):
        yield a,Fraction((1,1,2)[a],8 if depth else 4)
    if depth:
        tree = list(plans(depth-1))
        for (x,u),(y,v) in product(tree,repeat=2):
            yield (x,y),u*v/2


def action(f,event):
    keys,b = event
    for i in keys:
        if isinstance(f,int):
            break
        f = f[i]
    return b if f==2 else f


def actual(z,e):
    return Fraction(z<<e,WORD) if e>=0 else Fraction(z,WORD<<(-e))


def compare(api):
    policies,prior = zip(*plans(2),strict=True)
    count = len(policies)
    check(count==147 and sum(prior)==1,"prior")
    scale = lcm(*(w.denominator for w in prior))
    bits = {((x,y),b):[action(f,((x,y),b)) for f in policies] for x,y,b in product(range(2),repeat=3)}
    rng = Random(142253)
    worst = width = 0
    changes = cases = 0
    signs = set()
    for q,seq in product(Q,range(4)):
        model = Forest(api,q,(2,2))
        weights = [int(w*scale) for w in prior]
        denominator = scale
        last = None
        for t in range(128):
            here = rng.choice(list(bits))
            s = (0,1,64,1024,rng.randrange(1025))[t%5]
            reward = rng.randint(-64-s,-64+s)
            if seq==0:
                reward = -64-s
            if seq==1:
                reward = -64+s
            sg = dict(model.states)
            mix,L,R = model.propose(here,last,s)
            check(dict(model.states)==sg and model.n==max(t-1,0),"non-mutating")
            z = actual(*model.wealth())
            reference = Fraction(sum(weights),denominator)
            check(z<=reference and z*WORD>=reference*(WORD-5*model.n-6*7),"mass")
            choices = bits[here]
            w = sum(weights)
            total = sum(a for a,x in zip(weights,choices,strict=True) if x)
            signed = joint = 0
            if last:
                diff = [x-last[1] for x in bits[last]]
                signed = sum(a*x for a,x in zip(weights,diff,strict=True))
                joint = sum(a*x for a,x,b in zip(weights,diff,choices,strict=True) if b)
            def prediction(h):
                return Fraction(total*q+h*joint,w*q+h*signed)
            lo,hi = prediction(-64-s),prediction(-64+s)
            now = prediction(reward)
            check(min(lo,hi)<=now<=max(lo,hi),"ratio extrema")
            signs.add(int(lo<hi)-int(lo>hi))
            value = (15*max(lo,hi)+17*min(lo,hi))/32
            check(max(960*(max(lo,hi)-value),1088*(value-min(lo,hi)))==
                  510*abs(hi-lo),"saddle")
            for v,f in [(L,lo),(R,hi),(mix,value),(model.predict(here),prediction(0))]:
                bias = abs(Fraction(v,SCALE)-f)
                check(bias<=error(t,7,2)+1/SCALE,"probability error")
                worst = max(worst,float(bias))
                cases += 1
            if last:
                model.add(last,reward)
                weights = [a*(q+x*reward) for a,x in zip(weights,diff,strict=True)]
                denominator *= q
            bound = 510*abs(R-L)/SCALE+1088*(error(t,7,2)+1/SCALE)
            check(max(960*(now-Fraction(mix,SCALE)),1088*(Fraction(mix,SCALE)-now))<=bound,"delay")
            changes += (L!=R)
            width = max(width,abs(L-R))
            last = here
    sample = [(((0,0),0),-1088,2),(((0,1),1),960,2),
              (((1,0),0),960,13),(((1,1),1),-1088,13)]
    old,new = ((0,0),1),((0,1),0)
    model = Forest(api,2048,(2,2))
    weights = [int(w*scale) for w in prior]
    for event,g,n in sample:
        for _ in range(n):
            model.add(event,g)
        weights = [w*(2048+(a-event[1])*g)**n for w,a in zip(weights,bits[event],strict=True)]
    def after(h):
        m = [z*(2048+(a-1)*h) for z,a in zip(weights,bits[old],strict=True)]
        return Fraction(sum(z for z,b in zip(m,bits[new],strict=True) if b),sum(m))
    mix,L,R = model.propose(new,old,1024)
    lo,hi = after(960),after(-1088)
    signs.add(int(hi<lo)-int(hi>lo))
    check(L>R and hi>lo and abs(hi-Fraction(L,SCALE))<=error(31,7,2)
          and abs(lo-Fraction(R,SCALE))<=error(31,7,2),"reversed")
    reversal = dict(past=model.n,at_negative=L,at_positive=R,decision=mix)
    check(signs=={-1,0,1},"three signs")
    return dict(prunings=count,reversal=reversal,comparisons=cases,steps=cases//4,varied=changes,maximum=width,
                worst_probability_error=worst)


def run(api):
    invalid = [(0,0,0,0,0,0),(0,1,0,0,2,0),(1,2,3,4,1,SCALE+1)]
    for j in range(4):
        item = [0]*6
        item[j] = 1<<28
        invalid.append(tuple(item))
    check(all(api.blend(*a)==BAD for a in invalid) and
          api.robust(SCALE+1,0)==api.robust(0,SCALE+1)==BAD,"bad controls")
    rng = Random(122610)
    limits = [0,1,1<<27,(1<<28)-1]
    n = 0
    for x,y,z,k,b,s in product(limits,limits,limits,limits,(0,1),(0,1,SCALE-1,SCALE)):
        if x+y+z+k:
            check(api.blend(x,y,z,k,b,s)==((y+b*z)*SCALE+k*s)//(x+y+z+k),"corners")
            n += 1
    for _ in range(10000):
        x,y = sorted([rng.randrange(SCALE+1),rng.randrange(SCALE+1)])
        check(api.robust(x,y)==api.robust(y,x)==(15*y+17*x)//32,"bounded center")
    return dict(rejected=len(invalid)+2,corners=n,centers=10000,paths=compare(api),
                code=digest(Path(__file__)),source=digest(HERE/"prune.py"),lock=LOCK)


if __name__=="__main__":
    api = Mixer(*map(Path,sys.argv[1:]))
    try:
        print(json.dumps(run(api),sort_keys=True,indent=2))
    finally:
        api.close()
