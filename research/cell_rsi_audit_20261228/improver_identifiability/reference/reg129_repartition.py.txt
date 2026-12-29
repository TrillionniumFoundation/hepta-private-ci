"""Exact expectation over all independent within-generation repartitions, conditional on fixed pooled tasks."""
from math import comb
from fractions import Fraction
from collections import defaultdict
from itertools import combinations
from functools import cache
from pathlib import Path
import sys,json
from lineage_source import check,wire,digest
from reg125_cold import restore,materialize
from reg124_freeze import GEN,data,rows

N,B,C=840,320,520
DEN=comb(N,B)
SCALE=10**9


def scaled(x):
    return round(SCALE*x)


@cache
def choose(n,k):
    return comb(n,k) if 0<=k<=n else 0


@cache
def moments(n,b,w,l):
    count=take=first=delta=0
    for x in range(min(b,w)+1):
        for y in range(min(l,b-x)+1):
            ways=choose(w,x)*choose(l,y)*choose(n-w-l,b-x-y)
            count+=ways
            delta+=ways*(x-y)
            if x>y:
                take+=ways
                first+=ways*(x-y)
    check(count==choose(n,b) and n*delta==b*(w-l)*count)
    check(n*first>=b*(w-l)*take)
    return take,first


def validation():
    cases=draws=0
    for n in range(2,10):
        for b in range(1,n):
            for w in range(n+1):
                for l in range(n-w+1):
                    outcomes=(1,)*w+(-1,)*l+(0,)*(n-w-l)
                    a=f=0
                    for draw in combinations(range(n),b):
                        gap=sum(outcomes[i] for i in draw)
                        a+=int(gap>0)
                        f+=max(0,gap)
                        draws+=1
                    check(moments(n,b,w,l)==(a,f))
                    cases+=1
    return [cases,draws]


def inputs(v,bank,key,g,labels):
    def flags(version):
        seq=bank[version][key]
        pred="".join(materialize(v,seq,g,k)[1] for k in ("b","c"))
        return [int(x==y) for x,y in zip(pred,labels,strict=True)]
    new=flags(g)
    out=[]
    for p in range(g):
        old=flags(p)
        w=sum(a>b for a,b in zip(new,old,strict=True))
        l=sum(a<b for a,b in zip(new,old,strict=True))
        u=sum(old)
        z=sum(new[:B])-sum(old[:B])
        check(u+w-l==sum(new))
        out.append([w,l,u,z,sum(old[B:])])
    return out


def model(v,bank,key,labels,actual,sel):
    parent=0
    measure=[1]
    accum=[Fraction(0)]*6
    by=[]
    raw=[]
    transitions=[]
    for g,truth in enumerate(labels,1):
        options=inputs(v,bank,key,g,truth)
        raw.append(options)
        count=sum(measure)
        check(len(measure)==g and count==DEN**(g-1))
        val=defaultdict(int)
        next_mass=[0]*(g+1)
        for p,(w,l,u,z,old_c) in enumerate(options):
            q=measure[p]
            a,f=moments(N,B,w,l)
            transitions.append([g,p,str(a),str(f)])
            next_mass[g]+=q*a
            next_mass[p]+=q*(DEN-a)
            d=w-l
            val["old"]+=q*C*u*DEN
            val["share"]+=q*C*d*a
            val["paid"]+=q*(N*f-B*d*a)
            val["taken"]+=q*N*a
            val["net"]+=q*(C*u*DEN+N*(d*a-f))
            val["direct"]+=q*C*(u+d)*DEN
        check(sum(next_mass)==count*DEN and val["old"]+val["share"]-val["paid"]==val["net"])
        out=[Fraction(val[k],N*count*DEN) for k in ("old","share","paid","taken","net","direct")]
        check(0<=out[4]<=C and 0<=out[5]<=C and 0<=out[3]<=1)
        accum=[a+b for a,b in zip(accum,out,strict=True)]
        w,l,u,z,old_c=options[parent]
        verify=sel["path"][g-1][key][:4]
        take=g if z>0 else parent
        check(verify==[parent,u-old_c,u-old_c+z,take])
        check(actual["by"][g-1]==old_c+((w-l)-z if z>0 else 0))
        by.append([scaled(x) for x in out])
        parent=take
        measure=next_mass
    check(parent==actual["versions"][-1] and sum(measure)==DEN**8)
    tally=[scaled(x) for x in accum]
    return dict(raw=raw,by=by,total=tally,actual=actual["total"],
            final_distribution=[scaled(Fraction(x,DEN**8)) for x in measure],
            exact=digest([[str(x.numerator),str(x.denominator)] for x in accum]),
            transitions=digest(transitions))


def run():
    v=rows()
    s=data("reg125_selection")
    b=data("reg125_b")
    c=data("reg125_c")
    cold=data("reg125_cold")
    check(c["frozen"]==digest([s["training"],s,cold]) and s["reference"]==digest(b))
    labels=[x+y for x,y in zip(b["labels"],c["labels"],strict=True)]
    check(len(labels)==8 and all(len(x)==N for x in labels))
    scores=data("reg125_score")["scores"]
    bank,_,pins=restore(None,v)
    check(pins==s["training"])
    items={k:model(v,bank,k,labels,scores[k],s) for k in ("carry","full_trees","full_lr","reset_both")}
    fixed=sum(items["carry"]["raw"][i][0][2] for i in range(8))
    return dict(scale=SCALE,draws=str(DEN),checks=validation(),frozen=scaled(Fraction(C*fixed,N)),items=items)


if __name__=="__main__":
    sys.stdout.buffer.write(wire(run()))
