"""Count past groups whose cue still lacks an unambiguous observation. Integrate the first exactly."""
from collections import Counter
from fractions import Fraction as F
from functools import lru_cache
from hashlib import sha256
from itertools import permutations
import json
from math import comb
from pathlib import Path
import sys
from time import perf_counter_ns,process_time_ns

from . import value as v

HERE=Path(__file__).parent
check=v.check
P=v.PROB
TAGS=("balanced","partition")


def residual():
    # This polynomial conditions on an entire group having no conclusive observation.
    poly=Counter({0:1})
    for _ in range(12):
        more=Counter()
        for i,value in poly.items():
            more[i+1]+=3*value
            more[i]+=2*value
            more[i-1]+=value
        poly=more
    check(sum(poly.values())==6**12)
    return poly


def extra(states):
    # All four cue labels are exchangeable after rotating each observation toward the true sign.
    # Pool equal multisets first. For one additional uniformly chosen cue, report posterior
    # expected values after restoring the orbit of each unordered result.
    orbit=Counter()
    for label,num in states.items():
        orbit[tuple(sorted(label))]+=num
    merged=Counter()
    poly=residual()
    for label,num in orbit.items():
        for i,current in enumerate(label):
            if current==v.HARD:
                merged[label]+=num*6**12
                continue
            for difference,frequency in poly.items():
                updated=label[:i]+(current+difference,)+label[i+1:]
                merged[tuple(sorted(updated))]+=num*frequency
    denominator=sum(states.values())*4*6**12
    check(sum(merged.values())==denominator)
    sums=[0]*5
    count=0
    for label,weight in merged.items():
        members=set(permutations(label))
        check(weight%len(members)==0)
        part=weight//len(members)
        for z in members:
            count+=1
            for j,cost in enumerate(v.row(z)):
                sums[j]+=part*cost
    a,b,c,d,e=(F(n,denominator*v.SCALE) for n in sums)
    return dict(balanced=(a,(b+2*c)/3,2*d/3),partition=(e,0,0)),count,len(merged)


def series(x,h):
    if h==0:
        return 0,0
    if h is None:
        return 1/(1-x),1/(1-x)**2
    return (1-x**h)/(1-x),(1-h*x**(h-1)+(h-1)*x**h)/(1-x)**2


@lru_cache(None)
def weights(m,h):
    # Fix the current cue. m of the other three have a conclusive prior group.
    all_mass=none=first=0
    for i in range(m+1):
        count=comb(3,m)*comb(m,i)*(-1)**i
        all_mass+=count*series(1-(4-m+i)*P/4,h)[0]
        base,derivative=series((m-i*P)/4,h)
        none+=count*base
        first+=count*derivative*(4-m)*(1-P)/4
    check(0<=none and 0<=first and none+first<=all_mass)
    if h is None:
        check(all_mass==1/P)
    return none,first,all_mass-none-first


def stage(first,weak):
    # The uniformly chosen extra cue lies among the m known words with probability m/4.
    # They are already known perfectly, so all such draws leave the loss unchanged.
    restricted=tuple((4*b-m*first[m])/(4-m) for m,b in enumerate(weak))
    check(all(0<=x<=first[i] for i,x in enumerate(restricted)))
    return first,restricted


def bracket(profile,h):
    raw,weak=profile
    lower=upper=0
    for m in range(3):
        none,one,more=weights(m,h)
        exact=raw[m]*none+weak[m]*one
        lower+=exact
        upper+=exact+weak[m]*more
    return lower,upper


def paid(base,derived,n,old):
    def endpoints(h):
        x,y=bracket(derived,h)
        a,b=bracket(base,h)
        lo=max(0,a-y)-v.UNIT*n
        hi=b-x-v.UNIT*n
        if h is None:
            check(F(old["min_net"])<=lo<=hi<=F(old["max_net"]))
        return lo,hi
    lo,hi=endpoints(None)
    ans=dict(low=lo,high=hi,first_possible=None,first_certain=None)
    if n==0:
        ans.update(low=F(0),high=F(0))
    elif hi>0:
        for t in range(1,65):
            x,y=endpoints(t)
            if y>0 and ans["first_possible"] is None:
                ans["first_possible"]=t
            if x>0:
                ans["first_certain"]=t
                break
    return ans


def run():
    begin=process_time_ns(),perf_counter_ns()
    original=(HERE/"results.json").read_bytes()
    frozen=json.loads(original)
    for key,digest in frozen["files"].items():
        check(sha256((HERE/key).read_bytes()).hexdigest()==digest)
    panels={}
    for label,prices in frozen["panels"].items():
        results={}
        for k,states in v.orders(label=="one_group",len(prices)-1):
            old=prices[str(k)]
            check(len(states)==old["states"])
            more,count,orbits=extra(states)
            notes=dict(expanded=count,orbits=orbits)
            for name in TAGS:
                start=tuple(map(F,old["stages"][name]))
                entry=stage(start,more[name])
                if k==0:
                    base=entry
                else:
                    base=(tuple(map(F,prices["0"]["stages"][name])),results[0][name]["weak"])
                lower,upper=bracket(entry,None)
                notes[name]=dict(weak=entry[1],loss=(lower,upper),
                               net=paid(base,entry,k,old["comparisons"][name]))
            results[k]=notes
        optimum={}
        for name in TAGS:
            lower=max(row[name]["net"]["low"] for row in results.values())
            optimum[name]=[i for i,r in results.items() if r[name]["net"]["high"]>=lower]
        panels[label]=dict(results=results,candidates=optimum)
    return dict(input=sha256(original).hexdigest(),panels=panels),dict(
            total=[process_time_ns()-begin[0],perf_counter_ns()-begin[1]])


if __name__=="__main__":
    check(len(sys.argv)==2)
    data,times=run()
    with Path(sys.argv[1]).open("x") as f:
        print(json.dumps(times,indent=2,sort_keys=True),file=f)
    print(json.dumps(data,indent=2,sort_keys=True,default=str))
