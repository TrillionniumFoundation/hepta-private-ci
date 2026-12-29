"""Exact rational exponential enclosure for bounded saved log-policy words.

This is a proof utility. It does not import or execute the scientific model.
No floating exp/log or platform libm result is used as an interval endpoint.
"""
from fractions import Fraction as F

TERMS=96
DYADIC_BITS=200
ABS_INPUT_BOUND=F(16)

def down(x,bits=DYADIC_BITS):
    x=F(x);d=1<<bits
    return F((x.numerator*d)//x.denominator,d)

def up(x,bits=DYADIC_BITS):
    x=F(x);d=1<<bits
    return F(-((-x.numerator*d)//x.denominator),d)

def exp_interval(x):
    """Closed enclosure by positive Taylor series and a geometric tail.

    For |x|<=16, S=sum(k=0..96)|x|^k/k!. The first omitted
    term is t97; all subsequent term ratios are at most |x|/98<1.
    For x<0 invert the positive enclosure, reversing the endpoints.
    All rounding to a dyadic grid is directed using integer arithmetic.
    """
    x=F(x)
    if abs(x)>ABS_INPUT_BOUND:
        raise ValueError('Saved log word is outside the declared proof range')
    if x==0:
        return F(1),F(1)
    y=abs(x);term=F(1);total=term
    for k in range(1,TERMS+1):
        term=term*y/k;total+=term
    omitted=term*y/(TERMS+1)
    ratio=y/(TERMS+2)
    lo,hi=total,total+omitted/(1-ratio)
    if x<0:
        lo,hi=1/hi,1/lo
    return down(lo),up(hi)

def exp_hex_interval(word):
    """Interpret an original F64 hex string as an exact real number."""
    if word=='-inf':return F(0),F(0)
    value=float.fromhex(word)
    if value.hex()!=word:
        raise ValueError('Canonical finite F64 hex word required')
    return exp_interval(F.from_float(value))

def mass_interval(words):
    if not words or len(words)>3:
        raise ValueError('One to three original action entries required')
    intervals=[exp_hex_interval(w) for w in words]
    lo=sum((x[0] for x in intervals),F())
    hi=sum((x[1] for x in intervals),F())
    if lo<=0:
        raise ValueError('At least one positive supported action required')
    return lo,hi

def log_mass_abs_bound(lo,hi):
    """|log W|<=epsilon/(1-epsilon) from the integral of 1/x."""
    lo,hi=F(lo),F(hi)
    if lo<=0 or lo>hi:
        raise ValueError('Positive ordered mass enclosure required')
    epsilon=max(abs(lo-1),abs(hi-1))
    if epsilon>=1:
        raise ValueError('Mass enclosure must lie strictly inside (0,2)')
    return epsilon/(1-epsilon)
