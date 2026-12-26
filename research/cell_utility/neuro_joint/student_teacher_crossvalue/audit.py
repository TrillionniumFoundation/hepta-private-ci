"""Independent coefficient and inclusion-exclusion checks for adapting controls."""
from collections import Counter
from fractions import Fraction as F
from functools import lru_cache
from hashlib import sha256
from itertools import combinations
import json
from math import comb
from pathlib import Path
import sys
from time import perf_counter_ns,process_time_ns

from ..student_teacher_crosspool.audit import one

HERE=Path(__file__).parent
CONFIRM=F(8**12-6**12,8**12)
TERMS=tuple(tuple(i in yes for i in range(4)) for yes in combinations(range(4),2))


def check(ok):
    if not ok:
        raise ArithmeticError("lifetime audit")


@lru_cache(None)
def pair(n):
    d=Counter()
    for k in range(n+1):
        c=comb(n,k)
        for left,x in one(k).items():
            for right,y in one(n-k).items():
                d[left,right]+=c*x*y
    check(sum(d.values())==16**n)
    return d


def histories(n,solo):
    if solo and n:
        d=Counter()
        for i in range(4):
            for t,w in one(n).items():
                key=[0]*4
                key[i]=t
                d[tuple(key)]+=w
        check(sum(d.values())==4*8**n)
        return d
    d=Counter()
    for k in range(n+1):
        c=comb(n,k)
        for left,x in pair(k).items():
            for right,y in pair(n-k).items():
                d[left+right]+=c*x*y
    check(sum(d.values())==32**n)
    return d


@lru_cache(100000)
def regret(same,different):
    if different==0:
        return 0
    ans=0
    for slots in (0,3,6,9):
        for s,n in one(slots).items():
            if s==99:
                continue
            a=same*3**max(s,0)
            b=different*3**max(-s,0)
            ans+=3*n*8**(9-slots)*(int(a==b)+2*int(a<b))
    return ans


@lru_cache(250000)
def predicted(h):
    w=[0]*6
    for i,terms in enumerate(TERMS):
        expo=0
        for j,bit in enumerate(terms):
            consistent=bit==TERMS[0][j]
            sign=h[j] if consistent else -h[j]
            if sign==-99:
                break
            if 0<sign<99:
                expo+=sign
        else:
            w[i]=3**expo
    def cost(pinned,partition):
        a=b=0
        for j,labels in enumerate(TERMS):
            if partition and j not in (0,5):
                continue
            if any(labels[k]!=TERMS[0][k] for k in pinned):
                continue
            if labels[0]:
                a+=w[j]
            else:
                b+=w[j]
        return regret(a,b)
    return [cost((),False),cost((1,),False),cost((2,),False),cost((1,2),False),cost((),True)]


@lru_cache(None)
def factor(j,p,H):
    # Number of visits to exactly j previously certified *other* words before a new cue.
    ans=F(0)
    for missed in range(j+1):
        a=(4-j+missed)*p/4
        term=(1-(1-a)**H)/a if H is not None else 1/a
        ans+=comb(3,j)*(-1)**missed*comb(j,missed)*term
    return ans


def income(x,p,H=None):
    return sum(F(v)*factor(j,p,H) for j,v in enumerate(x))


def margins(ordinary,purchased,price,entry):
    def limits(h):
        lower=income(ordinary,F(1),h)-income(purchased,CONFIRM,h)
        upper=income(ordinary,CONFIRM,h)-income(purchased,F(1),h)
        return max(0,lower)-price,upper-price
    low,high=limits(None)
    check(low==F(entry["min_net"]) and high==F(entry["max_net"]))
    if not price:
        check(entry["result"]=="no_purchase")
        return
    if entry["result"]=="profitable":
        check(low>0)
    elif entry["result"]=="never":
        check(high<=0)
    else:
        check(low<=0<high)
    for idx,label in ((0,"guaranteed_by"),(1,"first_possible")):
        h=entry[label]
        if h is not None:
            check(0<h<=128 and limits(h)[idx]>0)
            check(all(limits(t)[idx]<=0 for t in range(1,h)))
        elif high>0:
            check(all(limits(t)[idx]<=0 for t in range(1,129)))


def run():
    tick=process_time_ns(),perf_counter_ns()
    raw=(HERE/"results.json").read_bytes()
    data=json.loads(raw)
    for k,h in data["files"].items():
        check(sha256((HERE/k).read_bytes()).hexdigest()==h)
    check(all(factor(j,CONFIRM,None)==1/CONFIRM for j in range(4)))
    check(F(data["confirmation"])==CONFIRM)
    verified=0
    for key,series in data["panels"].items():
        for count,record in series.items():
            n=int(count)
            states=histories(n,key=="one_group")
            verified+=len(states)
            check(record["states"]==len(states))
            check(record["denominator"]==sum(states.values())*8**10)
            prices=[0]*5
            for z,w in states.items():
                for j,v in enumerate(predicted(z)):
                    prices[j]+=w*v
            check(prices==record["numerators"])
            a,b,c,d,e=[F(v,record["denominator"]) for v in prices]
            for name,computed in (("balanced",(a,(b+2*c)/3,2*d/3,0)),("partition",(e,0,0,0))):
                check(tuple(map(F,record["stages"][name]))==computed)
                margins(series["0"]["stages"][name],computed,F(2*n,25),record["comparisons"][name])
    check(F(data["total_possible"])<F(2*data["blocks"],25))
    out=dict(digest=sha256(raw).hexdigest(),joint_states=verified,confirmation=str(CONFIRM),
         upper_blocks=data["blocks"],finite_crossings=True)
    return out,dict(total=[process_time_ns()-tick[0],perf_counter_ns()-tick[1]])


if __name__=="__main__":
    check(len(sys.argv)==2)
    data,clock=run()
    with Path(sys.argv[1]).open("x") as f:
        print(json.dumps(clock,sort_keys=True,indent=2),file=f)
    print(json.dumps(data,sort_keys=True,indent=2))
