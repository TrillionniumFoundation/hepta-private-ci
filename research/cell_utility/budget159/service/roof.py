"""A uniform upper bound on the benefit of moving the shared CVaR threshold."""
from fractions import Fraction as F
from functools import lru_cache
import json
from .support import counts,margin,terms,integrate,check,LEVELS,TOTAL,FULL

R=(F(3,5),F(3,4),F(9,10))
GRID=1<<40


def scenario(c,f,n,r):
    """Maximizer of the change between the two positive parts, for all t>=0."""
    p=min(r,F(4800*(101-f)+600*c,(100-f)*(5600+5*c)))
    a,b=p.numerator,p.denominator
    constant=margin(c,f,p)*b
    check(constant.denominator==1 and constant<=0)
    return (c,n,b,constant.numerator,5*f*b,5*(100-f)*(b-a))


def bound(cases,u):
    # Threshold u/800. Scale the cost difference by 80000*GRID.
    lower=upper=0
    for c,n,b,constant,failed,wrong in cases:
        diff=max(0,constant+failed*min(c,u)+wrong*min(800+c,u))
        floor,partial=divmod(diff*GRID,b)
        lower+=n*floor
        upper+=n*(floor+bool(partial))
    divisor=GRID*100*TOTAL*u
    return F(lower,divisor),F(upper,divisor)


@lru_cache(maxsize=1)
def envelope():
    cases=[scenario(c,f,n,r) for c,f,n in counts() for r in R]
    events={c+i for c,_,_ in counts() for i in (0,800)}
    estimates={u:bound(cases,u) for u in sorted(events)}
    at=max(events,key=lambda u:estimates[u][1])
    low,high=estimates[at]
    other=max(b for k,(a,b) in estimates.items() if k!=at)
    check(other<low<=high<F(1,4))
    return dict(cost_classes=len(counts()),cases=len(cases),breaks=len(events),maximum_at=at,
                ratio_lower=low,ratio_upper=high,next_upper=other,gap=F(1,4)-high)


def service():
    results=[]
    for p in LEVELS:
        result=integrate(p,p)
        check(result["negative"]<F(1,20) and result["gain"]==result["support"])
        results.append(dict(design=p,terms=terms(p),at_design=result,at_decoder=integrate(p,FULL)))
    return dict(envelope=envelope(),total=TOTAL,menus=results,
                low_max=max(margin(c,f,R[1]) for c,f,n in counts()),payment=False)


if __name__=="__main__":
    print(json.dumps(service(),default=str,indent=2,sort_keys=True))
