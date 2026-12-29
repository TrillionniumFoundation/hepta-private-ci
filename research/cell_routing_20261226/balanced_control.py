"""Logarithmic search under the symmetric four-channel finite law only."""
from dataclasses import dataclass
from functools import cache
import math

MODES = ("complete","deadline")


def require(a):
    if not a:
        raise ValueError("outside the symmetric reference profile")


def peak(lo,hi,fn):
    """Leftmost maximum on an integer interval with decreasing differences."""
    require(0<=lo<=hi)
    while lo<hi:
        m = (lo+hi)//2
        if fn(m)<fn(m+1):
            lo = m+1
        else:
            hi = m
    return lo


def balanced(n):
    q,r = divmod(n,4)
    return tuple(q+int(j<r) for j in range(4))


def implicit(v):
    """Default A(u) = 1.2 u + 0.075 logcosh(u), with A' >= 1.125."""
    u = v/1.2
    for _ in range(8):
        err = 1.2*u+.075*math.log(math.cosh(u))-v
        if abs(err)<2e-15:
            return u
        u -= err/(1.2+.075*math.tanh(u))
    raise ArithmeticError("root residual")


@dataclass(frozen=True)
class Answer:
    early: tuple
    late: tuple
    value: float


def solve(k,mode):
    # The upstream runtime permits 1..32. Large K is handled only in the
    # separate high-precision mathematical model, not by this interface.
    require(type(k) is int and 1<=k<=32 and mode in MODES)
    alpha = 51/160
    base = -math.expm1(-alpha)
    c = .15/k

    @cache
    def output(j):
        return -math.expm1(-alpha*j/k)/base

    def late_value(j):
        return -(1-output(j))**2-c*j

    best = peak(0,k,late_value)

    @cache
    def candidate(n):
        x = balanced(n)
        remaining = k-n
        e,l,acts = [],[],[]
        for j,a in enumerate(x):
            other = -math.fsum(output(b)**2 for i,b in enumerate(x) if i!=j)
            e.append(other-(1-output(a))**2)
            b = min(a+remaining,max(a,best))
            l.append(implicit(other+late_value(b)+c*a))
            acts.append(x[:j]+(b,)+x[j+1:])
        de,dl = math.fsum(e)/4,math.fsum(l)/4
        mean = .35*de+.65*dl
        var = .35*.65*(de-dl)**2
        if mode=="complete":
            var += (.35*math.fsum((v-de)**2 for v in e)
                    +.65*math.fsum((v-dl)**2 for v in l))/4
        arg = mean-c*n-.15*(2*var/(math.sqrt(1+2*var)+1))
        return Answer(x,tuple(acts),implicit(arg))

    by_residue = []
    for r in range(min(k+1,4)):
        q = peak(0,(k-r)//4,lambda i:candidate(4*i+r).value)
        by_residue.append(candidate(4*q+r))
    chosen = max(by_residue,key=lambda a:a.value)
    return chosen,best,candidate.cache_info().misses,tuple(by_residue)
