"""Alternate exact check using Beta integrals, adjacent pattern ratios and integer line searches."""
from fractions import Fraction as F
from functools import lru_cache
from itertools import product
from math import factorial as fact,comb,prod
import sys
from lineage_source import check,digest,wire
from reg82_review import independent
from reg84_calendar import read
from reg84_cases import data,PROJECTS,Q,WEIGHTS,CAL


@lru_cache(None)
def rise(a,b):
    return fact(a+b-1)//fact(a-1)


@lru_cache(None)
def cell(m,y,w,z,r):
    y+=int(F(1,2)+F((z+1)*w,r+2))
    m+=w
    p=round(F(Q*(1+y),m+2))
    return [independent(y+1+t,m-y+2-t,p) for t in (0,1)]


def alternative(obs,batch):
    # Integrate each specific history, without the binomial coefficients.
    groups=[sum(h==g for h in batch) for g in range(len(obs))]
    counts=[(len(t),sum(t)) for t in obs]
    mass=[]
    predict=[[F(0)]*5 for group in groups]
    for k in WEIGHTS:
        den=(1+k)*prod(rise(k+2,n) for n,_ in counts)
        num=[prod(rise(s+1,y)*rise(k-s+1,n-y) for n,y in counts) for s in range(k+1)]
        mass.append(F(sum(num),den))
        for g,(n,y) in enumerate(counts):
            if groups[g]==0:
                continue
            acc=[0]*5
            for s,v in enumerate(num):
                first=s+1+y
                second=k-s+1+n-y
                part=v*rise(second,4)
                acc[0]+=part
                for j in range(1,5):
                    part,remainder=divmod(part*(first+j-1),second+4-j)
                    check(not remainder)
                    acc[j]+=part
            for t,x in enumerate(acc):
                predict[g][t]+=F(x,den*rise(2+k+n,4))
    normal=sum(mass)
    post=[v/normal for v in mass]
    count=sum(a for a,b in counts)
    yes=sum(b for a,b in counts)
    costs=[F(0)]*len(WEIGHTS)
    direct={}
    for g,amount in enumerate(groups):
        if amount==0:
            continue
        q=predict[g]
        check(sum(comb(4,j)*x for j,x in enumerate(q))==normal)
        direct[str(g)]=[round(Q*q[t+1]/(q[t]+q[t+1])) for t in range(4)]
        n,y=counts[g]
        for idx,w in enumerate(WEIGHTS):
            points=cell(n,y,w,yes-y,count-n)
            for a,b,d,c in product(range(2),repeat=4):
                costs[idx]+=amount*q[a+b+d+c]*(points[a][b+d]-c*Q)**2
    return [c/(normal*len(batch)*Q*Q) for c in costs],post,direct


def verify():
    frozen=read("89_step")
    score=read("89_score")
    scale=frozen["scale"]
    check(10**12==scale and list(WEIGHTS)==frozen["levels"])
    n=values=actions=0
    totals={key:[0,0,0] for key in ("new","reused")}
    for i,batches in data():
        key="new" if i in CAL["new"] else "reused"
        active=full=2
        seen=[[] for g in PROJECTS]
        for j,row in enumerate(frozen["records"][str(i)]):
            for g,t in batches[j]:
                seen[g].extend(t[:3])
            future=batches[j+1]
            costs,post,pred=alternative(seen,[g for g,t in future])
            check(row["pin"]==digest([list(map(str,costs)),list(map(str,post))]))
            check(row["posterior"]==[round(v*scale) for v in post])
            check(row["risk"]==[round(v*scale) for v in costs])
            check(pred==row["prediction"] and row["old"]==active)
            for g,t in future:
                p=pred[str(g)][sum(t[:3])]
                totals[key][j]+=p*p+t[-1]*Q*(Q-2*p)
            def choose(start,span):
                return min([start]+[k for k in range(len(costs)) if 0<abs(k-start)<=span],
                           key=lambda k:costs[k])
            active,reset,full=choose(active,1),choose(2,1),choose(full,4)
            check([active,reset,full]==row["win"])
            n+=1
            values+=len(pred)*4
            actions+=3
    check(n==3*23)
    for key,row in totals.items():
        entry=score["parts"][key]
        check(entry["stages"]["direct"]==[str(F(v,98*entry["n"]*Q**2)) for v in row])
    return dict(states=n,predictions=values,decisions=actions,positions=n*98,step=digest(frozen),
                score=digest(score))


if __name__=="__main__":
    sys.stdout.buffer.write(wire(verify()))
