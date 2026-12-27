"""Integrate over all six latent assignments jointly via the overlap of observable laws."""
from bisect import bisect_right
from collections import Counter
from fractions import Fraction as F
from functools import lru_cache
from hashlib import sha256
from itertools import combinations
import json
from math import gcd
from pathlib import Path
import sys
from time import process_time_ns,perf_counter_ns

from ..student_teacher_crosspool.audit import one,check
from ..student_teacher_crossvalue.review import losses

HERE=Path(__file__).parent
MAPS=tuple(frozenset(pair) for pair in combinations(range(4),2))
CHANNEL=((2,2),(0,2),(2,0),(1,3),(3,1))
EMIT=[tuple(tuple(row[int(i in z)] for z in MAPS) for row in CHANNEL) for i in range(4)]


def class_add(dst,key,n):
    factor=gcd(*key)
    if factor:
        dst[tuple(w//factor for w in key)]+=n*factor


def experiment(solo):
    # Each vector contains unnormalized likelihoods over the six worlds. Multiplicity
    # is external and includes every common factor removed during projection.
    initial=Counter({(1,)*6:1})
    states=[initial]*4 if solo else [initial]
    for n in range(13):
        denominator=24*8**n if solo else 6*32**n
        check(sum(sum(key)*count for d in states for key,count in d.items())==denominator)
        yield n,states,denominator
        if n==12:
            break
        for i,bank in enumerate(states):
            updates=EMIT[i] if solo else sum(EMIT,())
            new=Counter()
            for vec,w in bank.items():
                for emission in updates:
                    class_add(new,tuple(a*b for a,b in zip(vec,emission,strict=True)),w)
            states[i]=new


def past():
    weights=Counter()
    for t in (0,3,6,9):
        for z,w in one(t).items():
            if z!=99:
                weights[z]+=w*3*8**(9-t)
    left=[sum(weights[j] for j in range(-9,t)) for t in range(-9,11)]
    right=[sum(weights[-j] for j in range(t,10)) for t in range(-9,11)]
    return left,right


LEFT,RIGHT=past()
POW=[3**i for i in range(19)]
WEAK=tuple((n,one(12)[-z]) for z,n in one(12).items() if z!=99)


def error(positive,negative):
    # Minimum of unnormalized posterior masses, split on the exact likelihood ratio.
    if not positive or not negative:
        return 0
    i=bisect_right(POW,negative*3**9//positive)
    return positive*LEFT[i]+negative*RIGHT[i]


@lru_cache(200000)
def second(row):
    a,b,c,d=row
    return sum(error(a*x+b*y,c*x+d*y) for x,y in WEAK)


def rules(m):
    # Choose cue 0 as current and known cues 1..m by symmetry. For the single extra
    # weak group use cue zero once and cue three with multiplicity 3-m.
    choices=set(range(1,m+1))
    groups={x&choices for x in MAPS}
    result=[]
    for key in groups:
        masks=tuple(tuple(i for i,v in enumerate(MAPS) if v&choices==key and
                   int(0 not in v)*2+int(3 not in v)==j) for j in range(4))
        result.append(masks)
    return tuple(result)


TESTS=tuple(rules(k) for k in range(3))


def weak(raw):
    a,b,c,d=raw
    if not (a+b) or not (c+d):
        return 0
    canonical=min(raw,(b,a,d,c),(c,d,a,b),(d,c,b,a))
    g=gcd(*raw)
    return g*second(tuple(x//g for x in canonical))


def estimate(banks,total,hazard):
    n,d=hazard.numerator,hazard.denominator
    clean=[0]*3
    mixed=[0]*3
    for table in banks:
        for old,w in table.items():
            prior=tuple((d-n)*x+n*y for x,y in zip(old,old[::-1],strict=True))
            for j,ruleset in enumerate(TESTS):
                for masks in ruleset:
                    a,b,c,e=[sum(prior[i] for i in v) for v in masks]
                    positive,negative=a+b,c+e
                    clean[j]+=w*error(positive,negative)
                    mixed[j]+=w*(weak((positive,0,0,negative))+(3-j)*weak((a,b,c,e)))
    scale=total*d*4*8**9
    return [F(z,scale) for z in clean],[F(z,scale*6**12*(4-i)) for i,z in enumerate(mixed)]


def run():
    begin=process_time_ns(),perf_counter_ns()
    source=(HERE/"flip.json").read_bytes()
    values=json.loads(source)
    count=cases=0
    for label,items in values["panels"].items():
        for k,banks,mass in experiment(label=="one_group"):
            count+=sum(len(v) for v in banks)
            for hazard,entry in items[str(k)].items():
                first,weakpart=estimate(banks,mass,F(hazard))
                check(first==list(map(F,entry["first"])) and weakpart==list(map(F,entry["weak"])))
                lo,hi=losses(first,weakpart,None)
                if k==0:
                    initial=lo,hi
                price=F(2*k,25)
                if k==0 or (label=="one_group" or k==1) and F(hazard)==F(1,2):
                    low=high=-price
                else:
                    low=max(0,initial[0]-hi)-price
                    high=initial[1]-lo-price
                check(F(entry["lower"])==low and F(entry["upper"])==high)
                cases+=1
    return dict(sha256=sha256(source).hexdigest(),posterior_classes=count,verified=cases),dict(
         total=[process_time_ns()-begin[0],perf_counter_ns()-begin[1]])


if __name__=="__main__":
    check(len(sys.argv)==2)
    out,times=run()
    with Path(sys.argv[1]).open("x") as f:
        print(json.dumps(times,sort_keys=True,indent=2),file=f)
    print(json.dumps(out,sort_keys=True,indent=2))
