"""Independent optimizer. Search the integer lattice by forward differences."""
from fractions import Fraction as F
from functools import lru_cache
from hashlib import sha256
from itertools import product
from pathlib import Path
import json
import sys
from lineage_source import check,digest,wire

Q=2**32
P=3*Q//4


def fetch(name):
    return json.loads((Path(__file__).resolve().parent/(name+".json")).read_bytes())


def bottom(f,x,y):
    check(x<=y)
    while x<y:
        z=(x+y)//2
        if f(z)<=f(z+1):
            y=z
        else:
            x=z+1
    return x


@lru_cache(None)
def independent(a,b,p=P,q=Q):
    # Return outcomes sorted by count, irrespective of the proposal order.
    if 2*p<q:
        return tuple(q-v for v in independent(b,a,q-p,q)[::-1])
    d=a+b+2
    def low(x):
        return b*(b+1)*(d*x-q*a)**2
    def middle(x):
        return 2*a*b*(d*x-q*(a+1))**2
    def top(x):
        return a*(a+1)*(d*x-q*(a+2))**2
    h=bottom(top,p,q)
    l=bottom(low,0,p)
    center=q//2
    if p==center:
        return l,p,h
    options=[]
    # On the upper half, a single value can win both, or the lower
    # forecast must be across the reflection boundary. Include ties.
    for lo,hi,limit in [(center,p,lambda m:m),
                        (center,p,lambda m:min(l,q-m)),
                        (q-p+1,center,lambda m:min(l,m))]:
        m=bottom(lambda x:low(limit(x))+middle(x),lo,hi)
        x=limit(m)
        options.append((low(x)+middle(m),x,m))
    _,x,m=min(options,key=lambda r:r[0])
    check(tuple(min((p,m,x,h),key=lambda z:abs(2*z-q*i)) for i in range(3))==(x,m,h))
    return x,m,h


def old(a,b):
    candidates=[P]+[round(F((a+j)*Q,a+b+2)) for j in (1,0,2)]
    return [min(candidates,key=lambda x:abs(2*x-j*Q)) for j in range(3)]


def review():
    domain=sha256()
    for n in range(121):
        for u,x in product(range(n+1),range(2)):
            a=u+1+x
            b=n+3-a
            before=old(a,b)
            after=independent(a,b)
            for j in range(3):
                domain.update(wire([n,u,x,j,before[j],after[j],round(F(Q*(a+j),n+5))]))
    check(domain.hexdigest()==fetch("reg82_check")["domain_sha256"])
    check(independent.cache_info().currsize==7502)
    out={}
    evidence=fetch("reg82_score")
    for name,records in fetch("reg81_subset")["records"].items():
        plan=fetch("reg80_calendar")[name]["stages"]
        ids=fetch("reg80_frame")[name]["ids"]
        results=evidence[name]
        rows=0
        tally=[0,0,0,0]
        for record in records:
            if record["status"]!="complete":
                continue
            ref=results["details"][str(record["index"])]
            table=dict(zip(ids,map(int,record["bits"]),strict=True))
            traces=[]
            for i,batch in enumerate(plan):
                history=[table[item[0]] for group in plan[:i] for item in group]
                m,u=len(history),sum(history)
                for part,group in enumerate((batch,plan[0])):
                    costs=[0]*4
                    for case in group:
                        a,r,s,y=[table[t] for t in case]
                        l=u+1+a
                        h=m+3-l
                        j=r+s
                        predictions=[old(l,h)[j],independent(l,h)[j],old(1+a,2-a)[j],round(F(Q*(l+j),m+5))]
                        costs=[t+(z-y*Q)**2 for t,z in zip(costs,predictions,strict=True)]
                        if i and part==0:
                            traces.append([m,u,a,r,s,y,*predictions])
                            rows+=1
                    check(costs[1]==ref["project"][i][part])
                    if i and part==0:
                        tally=[a+b for a,b in zip(tally,costs,strict=True)]
            check(digest(traces)==ref["rows"])
        check(rows==results["n"])
        for key,loss in zip(("carry","project","reset","direct"),tally,strict=True):
            check(F(loss,rows*Q**2)==F(results["new"]["mean"][key]))
        out[name]=rows
    return dict(domain=domain.hexdigest(),rows=out,evidence=digest(evidence))


if __name__=="__main__":
    sys.stdout.buffer.write(wire(review()))
