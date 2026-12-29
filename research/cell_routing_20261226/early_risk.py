"""One-sided, all-times, finite-mixture decisions. Nonnegative interval arithmetic."""
from dataclasses import dataclass
from fractions import Fraction as Q
from pathlib import Path
import json
import sys


S = 10**84
T = 250000
HORIZONS = (19967,30000,60472,100000,T)
GRID = tuple(map(Q,("0","1/16","1/4","1/2","3/4")))
RATES = GRID+(Q(1),Q(2))
METHODS = {"zero":(Q(1),)+(Q(0),)*4,"half":(Q(1,2),)+(Q(1,8),)*4,
           "uniform":(Q(1,5),)*5}


def ceil(n,d):
    return -(-n//d)


@dataclass(frozen=True)
class Interval:
    lo: int
    hi: int

    def __post_init__(self):
        if type(self.lo)!=int or type(self.hi)!=int or not 0<=self.lo<=self.hi:
            raise ValueError("invalid nonnegative endpoints")

    @classmethod
    def exact(cls,x):
        q = Q(x)*S
        return cls(q.numerator//q.denominator,ceil(q.numerator,q.denominator))

    def __add__(self,y):
        return Interval(self.lo+y.lo,self.hi+y.hi)

    def __mul__(self,y):
        return Interval(self.lo*y.lo//S,ceil(self.hi*y.hi,S))

    def __truediv__(self,y):
        if y.lo<=0:
            raise ValueError("denominator")
        return Interval(self.lo*S//y.hi,ceil(self.hi*S,y.lo))

    def __pow__(self,n):
        if type(n)!=int or n<0:
            raise ValueError("exponent")
        base,acc = self,ONE
        while n:
            if n&1:
                acc = acc*base
            base = base*base
            n >>= 1
        return acc

    def difference(self,y):
        # Used only where a separate set inclusion proves nonnegativity.
        return Interval(max(0,self.lo-y.hi),self.hi-y.lo)

    def pair(self):
        return [str(self.lo),str(self.hi)]


ZERO,ONE = Interval.exact(0),Interval.exact(1)


def exp_positive(x,n=132):
    if not (0<x<n+2):
        raise ValueError("series")
    term = lower = Q(1)
    for j in range(1,n+1):
        term *= x/j
        lower += term
    upper = lower+term*x/(n+1)/(1-x/(n+2))
    return Interval(Interval.exact(lower).lo,Interval.exact(upper).hi)


def switch():
    a,b = exp_positive(Q(11,10)),exp_positive(Q(19,2))
    return a.difference(ONE)/b.difference(ONE)


class Test:
    def __init__(self,p,weights,threshold=20):
        if not 0<p.lo<=p.hi<S or len(weights)!=len(GRID) or sum(weights)!=1 or min(weights)<0:
            raise ValueError("law")
        if type(threshold)!=int or threshold<=1:
            raise ValueError("threshold")
        self.target = threshold*S
        ratio = p/ONE.difference(p)
        self.components = [(Interval.exact(w),Interval.exact(a),
                            ONE+Interval.exact(1-a)*ratio)
                           for a,w in zip(GRID,weights,strict=True) if w>0]

    def value(self,n,k):
        if not 0<=k<=n:
            raise ValueError("count")
        return sum((w*(a**k)*(good**(n-k)) for w,a,good in self.components),ZERO)

    def passes(self,n,k):
        v = self.value(n,k)
        if v.lo>=self.target:
            return True
        if v.hi<self.target:
            return False
        raise ArithmeticError("indeterminate integer boundary")

    def boundary(self,limit):
        ns = []
        for k in range(limit+1):
            if not self.passes(limit,k):
                break
            l,r = k,limit
            while r-l>1:
                m = (l+r)//2
                if self.passes(m,k):
                    r = m
                else:
                    l = m
            if self.passes(r-1,k) or not self.passes(r,k) or (ns and r<=ns[-1]):
                raise ArithmeticError("boundary")
            ns.append(r)
        if len(ns)>limit or self.passes(limit,len(ns)):
            raise ArithmeticError("truncation")
        return ns


def binom(n,k,p):
    if not 0<=k<=n:
        return ZERO
    # Pair each small factor with its combinatorial multiplier before rounding.
    v = ONE
    for j in range(k):
        v = v*(Interval.exact(Q(n-j,j+1))*p)
    return v*(ONE.difference(p)**(n-k))


def stops(ns,p):
    # First crossing at n_k must have exactly k bad observations.
    mass = []
    for k,n in enumerate(ns):
        previous = sum((v*binom(n-ns[j],k-j,p) for j,v in enumerate(mass)),ZERO)
        mass.append(binom(n,k,p).difference(previous))
    return mass


def calculate():
    p = switch()
    fail = ONE.difference(p)
    test = Test(p,METHODS["zero"])
    fixed = test.boundary(T)[0]
    if (fail**(fixed-1)).lo*20<=S or (fail**fixed).hi*20>S:
        raise ArithmeticError("prior bracket")
    result = {}
    for name,weights in METHODS.items():
        trial = Test(p,weights)
        ns = trial.boundary(T)
        certs = {}
        for k,n in enumerate(ns):
            certs[str(k)] = [trial.value(n-1,k).pair(),trial.value(n,k).pair()]
        stats = {}
        for rate in RATES:
            masses = stops(ns,p*Interval.exact(rate))
            values = [sum((m for m,n in zip(masses,ns,strict=True) if n<=t),ZERO)
                      for t in HORIZONS]
            if rate>=1 and values[-1].hi*20>S:
                raise ArithmeticError("crossing probability")
            if max(v.hi-v.lo for v in values)>S//10**25:
                raise ArithmeticError("wide interval")
            stats[str(rate)] = [v.pair() for v in values]
        result[name] = dict(boundary=ns,neighbors=certs,
                            next_at_cap=trial.value(T,len(ns)).pair(),probability=stats)
    return dict(scale=str(S),threshold=20,p_star=p.pair(),horizons=HORIZONS,
                fixed=fixed,probability_previous=(fail**(fixed-1)).pair(),
                probability_current=(fail**fixed).pair(),methods=result,
                source="analytic paths only",requests=0,qualified_for_use=False)


if __name__=="__main__":
    with Path(sys.argv[1]).open("x") as f:
        json.dump(calculate(),f,indent=2)
        f.write("\n")
