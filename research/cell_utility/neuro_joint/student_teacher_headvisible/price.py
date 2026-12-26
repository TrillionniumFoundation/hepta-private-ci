"""What is it worth to request a wording bit after reaching a conflicting state?"""
from fractions import Fraction as F
from itertools import product
from pathlib import Path
import sys

from . import bound as b

m,check=b.m,b.check
TOTAL=138240


def conflicts(items):
    blocks=b.assemble(items)
    support={}
    for t,case in items:
        bucket=support.setdefault(case.features,[0,0,0])
        bucket[t]+=case.mass
    pattern=[]
    for (_,x),(air,left,right) in blocks.items():
        if set(b.greatest(left))&set(b.greatest(right)):
            continue
        a=max(left)
        check(a>0 and left[:2]==[a,a] and sum(left)==2*a and not sum(air))
        check(right[:2]==[a,a] and sum(right)==4*a and right[2 if len(x)==3 else 3]==2*a)
        check(support[x][1:]==[2*a,4*a])
        pattern.append([a,*support[x]])
    return sorted(pattern)


def price(p,e,c):
    check(0<=p<=1 and 0<=e<=F(1,2) and c>=0)
    ask=2*(1+p)*c
    slack=min(p,1-p)
    best=max(1,2*p)
    # Signals are 0 for canonical wording and 1 for an unrecognized alternative.
    fixed=(max((1-p)*(1-e)+p*e,2*p*e)+max((1-p)*e+p*(1-e),2*p*(1-e)))
    check(max(0,fixed-best)==max(0,slack-e))
    # A target-aware channel can flip true canonical singles and true literal pairs.
    # Reduce the noise if necessary so that constant play is a best response at saturation.
    rate=min(e,slack/(1+p))
    first=max((1-p)*(1-rate),2*p*rate)
    second=max((1-p)*rate+p,2*p*(1-rate))
    attainable=max(best,(1+p)*(1-e)-ask)
    check(max(best,first+second-ask)==attainable)
    check(attainable-best==max(0,slack-e*(1+p)-ask))
    return [(1+p)/8,(max(best,fixed-ask)-best)/16,(attainable-best)/16]


def run(repo):
    stamp=m.a.tick()
    rows=b.groups(repo)
    bill={mode+"/"+str(n):conflicts(items) for (mode,n),items in rows.items()}
    check(all(sum(w[0] for w in v)==(TOTAL//16 if k in ("prefix/2","prefix/3") else 0)
              for k,v in bill.items()))
    sample={}
    tests=0
    for i,j,k in product(range(101),range(51),[0,1,2,5,10,20]):
        p,e,c=F(i,100),F(j,100),F(k,100)
        values=price(p,e,c)
        tests+=1
        if i in (0,10,25,50,75,90,100) and j in (0,10,25,50) and k in (0,2):
            sample[str((i,j,k))]=list(map(str,values))
    return dict(rows=bill,columns=("single","air","canonical","literal"),tests=tests,
                inputs=("literal_percent","error_percent","ask_price_percent"),
                outputs=("trigger_fraction","iid_net","target_aware_net"),grid=sample),dict(
                total=m.a.elapsed(stamp))


if __name__=="__main__":
    check(len(sys.argv)==3)
    m.p.emit(*run(Path(sys.argv[2])),Path(sys.argv[1]))
