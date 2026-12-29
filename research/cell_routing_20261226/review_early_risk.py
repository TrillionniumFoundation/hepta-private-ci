"""Independent finite horizon review using decimal exponentials and surviving state masses."""
from decimal import Decimal as D, localcontext
from fractions import Fraction
from math import comb
from pathlib import Path
import json
import sys


def require(x):
    if not x:
        raise ArithmeticError("cross-check")


def inside(bounds,value,den):
    require(D(bounds[0])/den<=value<=D(bounds[1])/den)


def atom(n,k,p):
    if n<k:
        return D(0)
    return D(comb(n,k))*(p**k if k else 1)*(1-p)**(n-k)


def survival(ns,p):
    alive = {0:D(1)}
    step = 0
    crossed = D(0)
    out = []
    for k,n in enumerate(ns):
        horizon = n-step
        # Any state above the largest viable error count is permanently out.
        step_p = [atom(horizon,j,p) for j in range(len(ns))]
        next_states = {}
        for count in range(k,len(ns)):
            weight = sum((prob*step_p[count-z] for z,prob in alive.items() if z<=count),D(0))
            if count==k:
                crossed += weight
            else:
                next_states[count] = weight
        out.append(crossed)
        alive = next_states
        step = n
    return out


def check_receipt(raw):
    r = json.loads(raw)
    scale = D(r["scale"])
    require(scale==10**84 and r["threshold"]==20)
    p = ((-D(2)/5).exp()-(-D(3)/2).exp())/(D(8).exp()-(-D(3)/2).exp())
    inside(r["p_star"],p,scale)
    require(r["fixed"]==19967 and (1-p)**19967<D("0.05")<(1-p)**19966)
    for n,k in ((19967,"current"),(19966,"previous")):
        inside(r["probability_"+k],(1-p)**n,scale)
    ratios = (D(0),D(1)/16,D(1)/4,D(1)/2,D(3)/4)
    require(r["horizons"]==[19967,30000,60472,100000,250000])
    count = 0
    for tag,coeff in (("zero",(1,0,0,0,0)),("half",(4,1,1,1,1)),("uniform",(1,1,1,1,1))):
        evidence = r["methods"][tag]
        ns = evidence["boundary"]
        require(len(set(ns))==len(ns) and sorted(ns)==ns and ns[-1]<=250000)
        def lr(n,k):
            total = D(0)
            for a,w in zip(ratios,coeff,strict=True):
                total += w*(a**k if k else 1)*((1-p*a)/(1-p))**(n-k)
            return total/sum(coeff)
        for k,n in enumerate(ns):
            require(lr(n-1,k)<20<=lr(n,k))
            for j,m in enumerate((n-1,n)):
                inside(evidence["neighbors"][str(k)][j],lr(m,k),scale)
        require(lr(250000,len(ns))<20)
        inside(evidence["next_at_cap"],lr(250000,len(ns)),scale)
        for rate in ("0","1/16","1/4","1/2","3/4","1","2"):
            weight = Fraction(rate)
            probs = survival(ns,p*weight.numerator/weight.denominator)
            for t,pair in zip(r["horizons"],evidence["probability"][rate],strict=True):
                value = max([D(0)]+[v for n,v in zip(ns,probs,strict=True) if n<=t])
                inside(pair,value,scale)
                count += 1
    return count


if __name__=="__main__":
    with localcontext() as ctx:
        ctx.prec = 135
        print("verified crossing probabilities",check_receipt(Path(sys.argv[1]).read_bytes()))
