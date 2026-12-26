"""Check upper and lower decision certificates without a binomial CDF or a fitted coin."""
from decimal import Decimal as D, localcontext, ROUND_FLOOR, ROUND_CEILING
from fractions import Fraction as F
from functools import lru_cache
from pathlib import Path
import json
from .support import terms,LEVELS,FULL,check

HERE=Path(__file__).resolve().parent
SLACK=F(1,10**15)
GRID=10**18


@lru_cache(maxsize=1024)
def side(n,a,b,k,above,up):
    # Normalize by P(X=k) and sum the appropriate side outwards. Each
    # successive ratio is smaller, even when the first ones exceed one.
    if not above:
        a,b,k=b-a,b,n-k
    with localcontext() as ctx:
        ctx.prec=50
        ctx.rounding=ROUND_CEILING if up else ROUND_FLOOR
        x=D(1)
        total=D(0)
        for j in range(k,n):
            v=(n-j)*a
            w=(j+1)*(b-a)
            x=x*v/w
            total+=x
            if v<w and x<D("1e-43"):
                if up:
                    total+=x*v/(w-v)
                break
    return F(total)


def parts(n,p,k):
    return tuple(side(n,p.numerator,p.denominator,k,d,u)
                 for d in (True,False) for u in (False,True))


def nearest(n,p,q,k,alpha):
    # Likelihood-ratio constraint at k, in units of its mass.
    x,y,z,w=parts(n,q,k)
    top=alpha*(1+w)-(1-alpha)*x
    bottom=alpha*(1+z)-(1-alpha)*y
    check(0<bottom<=top<1)
    a,b,c,d=parts(n,p,k)
    upper=(b+top)/(1+b+c)
    return bottom,upper,(a,b,c,d)


def verify(record,alpha,q,shared):
    # A universal power upper bound one observation earlier.
    n=record["first"]
    k=record["before"]["threshold"]-1
    _,bound,_=nearest(n-1,FULL,q,k,alpha)
    check(bound<F(19,20))
    # A feasible rational coin, rounded down. In the shared case,
    # reserve SLACK for accidental selection of the inverted channel.
    j=record["at"]["threshold"]-1
    size=alpha-SLACK if shared else alpha
    r,_,(a,b,c,d)=nearest(n,FULL,q,j,size)
    coin=r*GRID//1
    achieved=(a+F(coin,GRID))/(1+a+d)
    check(achieved>=F(19,20))
    if shared:
        # For a channel with success >=1/2, wrong-direction activation
        # needs at least j failures.
        check(2*j>n)
        # Markov at base 2: (3/2)^n / 2^j. Bound in 100-bit blocks.
        check(3**100<2**159 and 100*(n+j)-159*n>=5100 and F(1,2**51)<SLACK)
    return dict(n=n,accept_above=j,coin=coin,attained_lower=achieved*GRID//1,
                earlier_upper=-((-bound*GRID)//1))


def run():
    doc=json.loads((HERE/"power.json").read_bytes())
    results=[]
    for i,row in enumerate(doc["rows"]):
        level=LEVELS[i//2]
        name=("breakeven","pointwise")[i%2]
        q=terms(level)[name]
        check(row["q"]==str(q))
        results.append(dict(criterion=name,level=str(level),
                            shared=verify(row["known"],F(1,1000),q,True),
                            split=verify(row["either"],F(1,2000),q,False)))
    check(len(results)==8)
    return dict(rows=results,unit=GRID,reserved=str(SLACK))


if __name__=="__main__":
    print(json.dumps(run(),sort_keys=True,indent=2))
