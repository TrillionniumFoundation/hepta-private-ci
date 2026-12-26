"""Loss risk at a fixed number of deliveries even when the true better direction is known."""
from fractions import Fraction as F
import json
from ..simultaneous import binomial,up
from ..regret import service
from ...power import tails
from ...support import LEVELS,FULL,margin,counts,integrate,TOTAL,check
from .twenty import B,OWNERS,PILOT

D=10**15


def moments(level):
    rows=[(c,f,k) for c,f,k in counts() if margin(c,f,level)>0]
    good=sum(k*(100-f) for c,f,k in rows)
    bad=sum(k*f for c,f,k in rows)
    def mean_var(pairs):
        n=sum(v for x,v in pairs)
        if n==0:
            return F(),F()
        e=F(sum(x*v for x,v in pairs),n)
        return e,F(sum(x*x*v for x,v in pairs),n)-e*e
    delivered=[(c,(100-f)*k) for c,f,k in rows]
    failures=[(48+6*c,f*k) for c,f,k in rows]
    c,v=mean_var(delivered)
    h,u=mean_var(failures)
    r=F(bad,good)
    overhead=r*h
    variance=r*u+r*(1+r)*h*h
    pos=(752-c-overhead,v+variance)
    neg=(-4848-6*c-overhead,36*v+variance)
    rate=F(good,100*TOTAL)
    check((FULL*pos[0]+(1-FULL)*neg[0])*rate==800*integrate(level,FULL)["support"])
    if level==FULL:
        check(FULL*pos[0]+(1-FULL)*neg[0]==800*service(FULL)["correct"])
    return pos,neg,rate,F(bad,good+bad)


def cantelli(mean,var):
    check(var>=0)
    if var==0:
        return (F(int(mean<0)),)*2
    t=mean**2/(mean**2+var)
    return (t,F(1)) if mean<0 else (F(0),1-t)


def lower(x):
    return x.numerator*D//x.denominator


def upper(x):
    return up(x.numerator*D,x.denominator)


def risk(level):
    pos,neg,rate,fail=moments(level)
    # Conditional on n deliveries the wrong count is binomial for the oracle.
    mass,lo,hi=binomial(B,1-FULL)
    lo_sum=hi_sum=0
    cutoff=None
    for w,(a,b) in enumerate(mass):
        m,v=[(B-w)*x+w*y for x,y in zip(pos,neg,strict=True)]
        if m<0 and cutoff is None:
            cutoff=w
        x,y=cantelli(m,v)
        lo_sum+=a*lower(x)
        hi_sum+=b*upper(y)
    lower_zero=F(lo_sum,hi[-1]*D)
    upper_zero=min(F(1),F(hi_sum,lo[-1]*D))
    # With sufficiently many arrivals and few costly outcomes, tick zero maximizes J.
    busy=tails(39999,rate,B-1)[0][1]
    wrong=tails(B,1-FULL,1000)[0][1]
    delays=tails(B+1000,fail,1000)[0][1] if fail else F()
    excluded=busy+wrong+delays
    individual=lower_zero-excluded
    no_start=1-tails((OWNERS-1)*PILOT,FULL,119)[0][0]
    check(0<individual<=upper_zero<=1)
    any_loss=1-(1-individual)**OWNERS
    check(any_loss>=no_start)
    return dict(positive=list(map(str,pos)),negative=list(map(str,neg)),
                rate=str(rate),failure=str(fail),first_negative_mean=cutoff,
                excluded_upper=upper(excluded),loss_lower=lower(individual),
                loss_upper_oracle=upper(upper_zero),any_loss_lower=lower(any_loss-no_start),
                owner_after_stop_lower=max(0,lower(individual-no_start)),
                pilot_stop_upper=upper(no_start),expected_arrivals=str(B/rate))


def run():
    return dict(rows={str(t):risk(t) for t in LEVELS},denominator=D,
                n=B,m=OWNERS,p=str(FULL),payment=False,finite_cap=False)


if __name__=="__main__":
    print(json.dumps(run(),sort_keys=True,indent=2))
