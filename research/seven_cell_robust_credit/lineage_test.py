"""Independent raw loss and chronological visibility probes. All labels are synthetic."""
from fractions import Fraction as F
from itertools import combinations_with_replacement,product
from random import Random
import sys

from lineage_rule import BASE,D,GRID,PARENT,S,choose,distance,fit,inputs,loss,output,predict
from lineage_source import check,wire


def raw(rows,w):
    return sum((sum(a*b for a,b in zip(p,w,strict=True))-D*y)**2 for p,y in rows)


def test():
    rng=Random(75129)
    alt=sorted(tuple(indices.count(j) for j in range(6))
               for indices in combinations_with_replacement(range(6),6))
    check(alt==list(GRID))
    def random_time():
        return [(h,rng.randrange(2),rng.randrange(2),rng.randrange(2),rng.randrange(2)) for h in range(24)]
    base=[random_time() for _ in range(14)]
    model=fit(base)
    verified=0
    for h,w,x,z in product(range(24),range(2),range(2),range(2)):
        ps=predict(model,(h,w,x,z))
        for i,match in enumerate((
            lambda t:t[0]==h,lambda t:True,lambda t:t[2:4]==(x,z),
            lambda t:t[:2]==(h,w),lambda t:(t[0],*t[2:4])==(h,x,z),
            lambda t:(t[1],t[0]//6,*t[2:4])==(w,h//6,x,z))):
            obs=[row[-1] for day in base for row in day if match(row)]
            a,n=sum(obs),len(obs)
            rate=F(2*a+1,2*n+2) if i<4 else (F(a)+4*F(ps[0 if i==4 else 2],S))/(n+4)
            check(ps[i]==int(rate*S))
            verified+=1
        v=output(ps,x,z,{"base":PARENT})
        check(v["base"]==ps[0]*6 and F(v["Jeffreys"],D)==F(x+z+F(1,2),3))
    checks=0
    def matrix(rows):
        return tuple(sum((p[j]-S*y)**2 for p,y in rows) for j in range(6))+distance([p for p,y in rows])
    for n in (1,7,24,48,72):
        rows=sum(inputs(model,[random_time() for _ in range(3)]),[])[:n]
        t=matrix(rows)
        for w in GRID:
            check(loss(t,w)==raw(rows,w))
            checks+=1
    zero=(0,)*21
    transitions=0
    for flags in product((False,True),repeat=5):
        good=(True,)+flags
        valid=tuple(0 if v else None for v in good)+(0,)*15
        pick=choose(zero,valid,BASE)
        check(not pick["accepted"] and pick["used"]==PARENT)
        legal=[u for u in alt if all(ok or not a for ok,a in zip(good,u,strict=True))]
        check(pick["grid"]==len(legal))
        check(pick["proposed"]==min(legal,key=lambda u:sum((v-1)**2 for v in u)))
        transitions+=1
    left=matrix([((0,S,S,S,S,S),1)])
    right=matrix([((0,S,S,S,S,S),0)])
    yes=choose(left,left,None)
    no=choose(left,right,None)
    check(yes["accepted"] and yes["saved"]==D*D)
    check(not no["accepted"] and no["saved"]==-D*D)
    return dict(fits=verified,exact_losses=checks,all_masks=transitions,positive=yes,negative=no)


if __name__=="__main__":
    sys.stdout.buffer.write(wire(test()))
