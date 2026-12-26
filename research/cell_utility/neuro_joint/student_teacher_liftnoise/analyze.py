"""One majority per household. Separate a known channel from conditional accuracy floors."""
from fractions import Fraction as Q
from functools import lru_cache
from math import comb
import json

from ..student_teacher_liftscope import policy as old

check=old.check
FLOOR=Q(9,10)
NULL=Q(203,250)
ALTERNATIVE=Q(9,10)
ALPHA=Q(1,40)
POWER=Q(19,20)
SIZES=(1,3,5,7,9,11)
SCENARIOS=("known","conditional","worst")
DIST=10**12
LIMIT=1024


def enclosing(q):
    """Two integer endpoints in units of 1e-12. Comparisons use full integers."""
    scaled=q*DIST
    return [int(scaled//1),int(-(-scaled//1))]


def majority(size,q):
    check(size>=1 and size%2==1 and 0<=q<=1)
    return sum((comb(size,k)*q**k*(1-q)**(size-k) for k in range(1+size//2,size+1)),Q(0))


def length(size,worst):
    """Bellman maximum over adaptively chosen conditional correctness in [0.9,1]."""
    goal=size//2+1
    @lru_cache(None)
    def solve(ok,wrong):
        if max(ok,wrong)==goal:
            return Q(0)
        choices=(FLOOR,Q(1)) if worst else (FLOOR,)
        return 1+max(q*solve(ok+1,wrong)+(1-q)*solve(ok,wrong+1) for q in choices)
    return solve(0,0)


def channel(rate,share):
    return share*rate+(1-share)*(1-rate)


def parameters(size,kind):
    rate=majority(size,FLOOR)
    check(kind in SCENARIOS)
    null=channel(rate,NULL) if kind=="known" else 1-(1-NULL)*rate
    alt=ALTERNATIVE*rate if kind=="worst" else channel(rate,ALTERNATIVE)
    return null,alt


def upper(prob,n,cut):
    """Unreduced tail mass, immediately adjacent mass, and their common denominator."""
    check(0<prob<1 and 1<=cut<=n+1)
    u,v=prob.numerator,prob.denominator
    term=u**n
    total=0
    for k in range(n,cut-1,-1):
        total+=term
        term=term*k*(v-u)//((n-k+1)*u)
    return total,term,v**n


def critical(prob,n,alpha=ALPHA):
    """Smallest deterministic count satisfying the directional size bound."""
    u,v=prob.numerator,prob.denominator
    check(0<u<v and n>0)
    term=u**n
    denominator=v**n
    bound=alpha.numerator*denominator//alpha.denominator
    total=0
    for k in range(n,0,-1):
        if total+term>bound:
            return k+1,total,term,denominator
        total+=term
        term=term*k*(v-u)//((n-k+1)*u)
    return 1,total,term,denominator


def scan(null,alternative,randomized=False,alpha=ALPHA):
    """Find first fixed n passing 95%. Check all smaller n despite discreteness."""
    check(0<null<alternative<1)
    best=(0,1)
    previous=(0,1)
    for n in range(1,LIMIT+1):
        cut,a,b,d=critical(null,n,alpha)
        check(a*alpha.denominator<=alpha.numerator*d<(a+b)*alpha.denominator and cut>n//2)
        num,adj,den=upper(alternative,n,cut)
        if randomized:
            # The residual size buys a fractional decision on the next lower count.
            slack=alpha.numerator*d-alpha.denominator*a
            divisor=alpha.denominator*b
            check(0<=slack<divisor)
            num,den=num*divisor+adj*slack,den*divisor
        if num*POWER.denominator>=POWER.numerator*den:
            check(best[0]*POWER.denominator<POWER.numerator*best[1])
            if not randomized:
                check(upper(null,n,cut)==(a,b,d))
            return dict(n=n,cut=cut,alpha=str(alpha),tail=enclosing(alpha if randomized else Q(a,d)),
                        power=enclosing(Q(num,den)),previous=enclosing(Q(*previous)),
                        highest_previous=enclosing(Q(*best)),
                        adjacent=enclosing(Q(slack,divisor) if randomized else Q(0)))
        if num*best[1]>best[0]*den:
            best=(num,den)
        previous=(num,den)
    raise ArithmeticError("no result in frozen scan")


def payoff(n,cut,prob):
    """Fixed fresh share 0.9. Conditional floors give lower bounds on forward vs backward votes."""
    f,_,d=upper(prob,n,cut)
    r,_,v=upper(1-prob,n,cut)
    front,reverse=Q(f,d),Q(r,v)
    hold=1-front-reverse
    check(hold>=0)
    channel_now=old.Channel()
    values=[old.aggregate(pair,ALTERNATIVE,channel_now).value(4,channel_now)
            for pair in ("FF","LL","XX",("FLX","FLX"))]
    check(values==[Q(9,20),-Q(71,20),-Q(1,50),Q(37,100)])
    net=front*values[0]+reverse*values[1]+hold*values[2]
    return net,net-values[3]


def price(size,n,delta):
    rows={}
    for mode,steps in (("symmetric",length(size,False)),("conditional",length(size,True)),
                       ("maximum",Q(size))):
        calls=n*steps
        bare=calls*old.Channel().price
        full=bare+n*old.PAY
        rows[mode]=dict(questions=str(calls),bare=str(bare),with_profile=str(full),
                        reuse_bare=None if delta<=0 else int(bare//delta)+1,
                        reuse_full=None if delta<=0 else int(full//delta)+1)
    return rows


def analyze(size,scenario):
    null,alt=parameters(size,scenario)
    data=dict(null=str(null),alternative=str(alt),separated=alt>null)
    if alt<=null:
        return data
    stats=scan(null,alt)
    net,delta=payoff(stats["n"],stats["cut"],alt)
    return dict(**data,**stats,net=enclosing(net),gain_vs_point37=enclosing(delta),
                prices=price(size,stats["n"],delta))


def boundary():
    """An observationally identical null and good world under one noisy answer."""
    good=channel(FLOOR,ALTERNATIVE)
    err=(good-NULL)/(1-NULL)
    check(0<=err<=1-FLOOR and NULL+(1-NULL)*err==good)
    # With identical copied answers the entire sequence has the same two possible transcripts.
    cases=dict(symmetric_observed=str(good),null_first_reliable="1",
               null_last_error=str(err),copied_majority=str(FLOOR))
    for kind in (1,3,5,7,9,11):
        check(FLOOR<=majority(kind,FLOOR))
    return cases


def run():
    controls=dict(ideal=scan(NULL,ALTERNATIVE),
                  randomized=scan(NULL,ALTERNATIVE,True),
                  relaxed=scan(NULL,ALTERNATIVE,True,Q(1,20)))
    summary={}
    for size in SIZES:
        rate=majority(size,FLOOR)
        mean=length(size,False)
        worst=length(size,True)
        check(mean<=worst<=min(Q(size),(size//2+1)/FLOOR))
        summary[size]=dict(rate=str(rate),expected=str(mean),worst_expected=str(worst),
                           scenarios={kind:analyze(size,kind) for kind in SCENARIOS})
    return dict(scale=DIST,controls=controls,witness=boundary(),summary=summary)


if __name__=="__main__":
    print(json.dumps(run(),sort_keys=True,indent=2))
