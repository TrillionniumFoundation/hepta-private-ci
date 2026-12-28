"""Post-reveal analysis only. Never change the scoring tie break or rerelease the outputs."""
from collections import Counter
from fractions import Fraction
from math import isqrt
from itertools import permutations
from reg112_base import read,check,ALL,wire,Q,digest
import sys


def diagnostics(p,used,y):
    dist=Counter({0:1})
    deterministic=ties=flat=hits=best=bound=oracle=exact=allq=0
    for i in range(0,len(y),4):
        n=min(4,len(y)-i)
        chosen=tuple(used[i:i+n])
        # Work on the eligible leading square including the smaller last group.
        P=[r[:n] for r in p[i:i+n]]
        Y=[r[:n] for r in y[i:i+n]]
        positions=tuple(permutations(range(n)))
        def value(x,a):
            return sum(x[t][j] for t,j in enumerate(a))
        top=max(value(P,b) for b in positions)
        equal=[a for a in positions if value(P,a)==top]
        check(chosen==min(equal))
        current=value(Y,chosen)
        potential=max(value(Y,b) for b in positions)
        ties+=len(equal)>1
        flat+=len(equal)==len(positions)
        best+=max(value(Y,b) for b in equal)
        deterministic+=current
        oracle+=potential
        combined=Counter()
        for a in equal:
            for z,t in dist.items():
                combined[z+value(Y,a)]+=t
        dist=combined
        # The squared norm of n^2 times the two-way centred error. All integers.
        E=[[Q//4*label-q for q,label in zip(pa,ya,strict=True)] for pa,ya in zip(P,Y,strict=True)]
        col=list(map(sum,zip(*E)))
        avg=sum(col)
        W=[[n*n*e-n*sum(row)-n*col[j]+avg for j,e in enumerate(row)] for row in E]
        check(all(sum(r)==0 for r in W) and all(sum(r)==0 for r in zip(*W)))
        norm=sum(v*v for r in W for v in r)
        raw=n**4*sum(v*v for r in E for v in r)
        check(norm<=raw)
        exact+=norm*(144**2//n**4)
        allq+=raw*(144**2//n**4)
        cap=0
        for other in positions:
            h=sum(t!=u for t,u in zip(chosen,other,strict=True))
            gap=top-value(P,other)
            diff=value(Y,other)-current
            delta=value(W,other)-value(W,chosen)
            check(delta==n*n*(diff*(Q//4)+gap) and delta*delta<=2*h*norm)
            cap=max(cap,min(4*h,(isqrt(2*h*norm)-n*n*gap)//(n*n*(Q//4))))
        check(potential-current<=cap)
        bound+=cap
        hits+=int(current==potential)
    den=sum(dist.values())
    def rational(a,b):
        t=Fraction(a,b)
        return [t.numerator,t.denominator]
    check(min(dist)<=deterministic<=max(dist)==best<=oracle)
    return dict(fixed=deterministic,oracle=oracle,groups_at_oracle=hits,tied_groups=ties,flat_groups=flat,
                range=[min(dist),best],mass=sorted(dist.items()),mean=rational(sum(k*v for k,v in dist.items()),den),
                probability_at_oracle=rational(dist.get(oracle,0),den),
                pure_tie_loss=best-deterministic,forced_loss=oracle-best,upper=bound,
                centered_error=exact,total_mean_error=allq,scale=144**2*Q*Q)


def main():
    release=read("reveal")
    result=read("score")
    check(digest(release)==result["reveal"])
    y=release["counts"]
    summary={}
    for k in ALL:
        doc=read(k)
        check(digest(doc)==read("clock")[k]["sha"])
        sequence=doc["trace"]
        audit=[diagnostics(*step["panels"][1],y[24:]) for step in sequence]
        h=diagnostics(sum((step["panels"][0][0] for step in sequence),[]),
                      sum((step["panels"][0][1] for step in sequence),[]),y[:24])
        check(h["fixed"]==result["methods"][k]["hcast"]["success"])
        check(audit[-1]["fixed"]==result["methods"][k]["transfer"]["success"])
        summary[k]=dict(hcast=h,transfer=audit[-1])
        if k=="carry":
            summary[k]["trajectory"]=audit
    return summary


if __name__=="__main__":
    sys.stdout.buffer.write(wire(main()))
