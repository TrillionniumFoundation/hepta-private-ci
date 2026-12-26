"""Cross-check refinements by a transient chain and a direct update of one fixed word."""
from collections import Counter
from fractions import Fraction as F
from functools import lru_cache
from hashlib import sha256
from math import comb
from pathlib import Path
import json
import sys
from time import perf_counter_ns,process_time_ns

from . import audit as a

HERE=Path(__file__).parent
check=a.check
P=a.CONFIRM
WEAK={z:n for z,n in a.one(12).items() if z!=99}


def transitions(m,covered,weak):
    # Consider a fixed subset of m old words among the three non-target words.
    # Paths exit if a word outside the subset is conclusively identified.
    out=Counter()
    out[covered,weak]+=F(covered,4)+F(m-covered,4)*(1-P)
    if covered<m:
        out[covered+1,weak]+=F(m-covered,4)*P
    out[covered,min(2,weak+1)]+=F(4-m,4)*(1-P)
    return out


@lru_cache(None)
def occupancy(m,horizon):
    law=Counter({(0,0):F(1)})
    visits=Counter()
    if horizon is None:
        # Except for self-loops all edges increase one coordinate.
        for j in range(m+1):
            for w in range(3):
                p=transitions(m,j,w)
                times=law[j,w]/(1-p[j,w])
                visits[j,w]=times
                for state,n in p.items():
                    if state!=(j,w):
                        law[state]+=n*times
    else:
        for _ in range(horizon):
            later=Counter()
            for (j,w),n in law.items():
                visits[j,w]+=n
                for state,weight in transitions(m,j,w).items():
                    later[state]+=n*weight
            law=later
    return tuple(comb(3,m)*visits[m,w] for w in range(3))


def losses(first,second,h):
    low=high=0
    for i in range(3):
        a,b,c=occupancy(i,h)
        exact=F(first[i])*a+F(second[i])*b
        low+=exact
        high+=exact+F(second[i])*c
    return low,high


def augment(n,solo):
    states=a.histories(n,solo)
    # Only cue zero receives the new weak observation. Average distinct placements afterwards.
    evolved=Counter()
    for row,num in states.items():
        if row[0]==99:
            evolved[row]+=num*6**12
            continue
        for indicator,occurrences in WEAK.items():
            evolved[(row[0]+indicator,)+row[1:]]+=num*occurrences
    scale=sum(evolved.values())
    check(scale==sum(states.values())*6**12)
    sums=[0]*5
    for row,num in evolved.items():
        for j in range(4):
            shifted=row[j:]+row[:j]
            for k,weight in enumerate(a.predicted(shifted)):
                sums[k]+=num*weight
    q,r,s,t,u=(F(z,scale*4*8**10) for z in sums)
    return dict(balanced=(q,(r+2*s)/3,2*t/3),partition=(u,0,0)),len(evolved)


def verify(original,tight,k,name,expanded):
    first=original[str(k)]["stages"][name]
    entry=tight[str(k)][name]
    second=entry["weak"]
    check(all((4-i)*F(second[i])+i*F(first[i])==4*expanded[name][i] for i in range(3)))
    check(losses(first,second,None)==tuple(map(F,entry["loss"])))
    def net(t):
        x,y=losses(original["0"]["stages"][name],tight["0"][name]["weak"],t)
        v,w=losses(first,second,t)
        price=F(2*k,25)
        return max(0,x-w)-price,y-v-price
    if k:
        lower,upper=net(None)
        check(lower==F(entry["net"]["low"]) and upper==F(entry["net"]["high"]))
        if upper>0:
            for j,key in enumerate(("first_certain","first_possible")):
                actual=next((h for h in range(1,65) if net(h)[j]>0),None)
                check(actual==entry["net"][key])


def run():
    tick=process_time_ns(),perf_counter_ns()
    old=(HERE/"results.json").read_bytes()
    info=(HERE/"refined.json").read_bytes()
    data=json.loads(info)
    check(sha256(old).hexdigest()==data["input"])
    for m in range(3):
        check(sum(occupancy(m,None))==1/P)
    count=0
    for key,records in data["panels"].items():
        original=json.loads(old)["panels"][key]
        for n in records["results"]:
            expanded,size=augment(int(n),key=="one_group")
            count+=size
            for name in ("balanced","partition"):
                verify(original,records["results"],int(n),name,expanded)
        for name,expected in records["candidates"].items():
            low=max(F(r[name]["net"]["low"]) for r in records["results"].values())
            chosen=sorted(int(n) for n,r in records["results"].items() if F(r[name]["net"]["high"])>=low)
            check(expected==chosen)
    return dict(sha256=sha256(info).hexdigest(),augmented=count,upper_blocks=json.loads(old)["blocks"],
                horizon_checks=True),dict(total=[process_time_ns()-tick[0],perf_counter_ns()-tick[1]])


if __name__=="__main__":
    check(len(sys.argv)==2)
    out,times=run()
    with Path(sys.argv[1]).open("x") as file:
        print(json.dumps(times,sort_keys=True,indent=2),file=file)
    print(json.dumps(out,sort_keys=True,indent=2))
