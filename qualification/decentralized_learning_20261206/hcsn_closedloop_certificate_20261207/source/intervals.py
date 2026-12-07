"""Outward dyadic interval arithmetic and proved exp/tanh/Bernoulli enclosures.

All internal arithmetic is integer. Approximate floats are reporting only.
The scalar reference has exact real exp/tanh, not a NumPy/libm oracle.
"""
from functools import lru_cache

BITS = 256
S = 1 << BITS
N = 48
COUNTS = {"exp_evaluations":0,"bernoulli_evaluations":0,"tanh_evaluations":0}

def ceil_div(a,b):
    assert b > 0
    return -((-a)//b)

class I:
    __slots__ = ("lo","hi")
    def __init__(self,lo,hi=None):
        self.lo,self.hi = int(lo),int(lo if hi is None else hi)
        assert self.lo <= self.hi
    def __add__(self,other):
        return I(self.lo+other.lo,self.hi+other.hi)
    def __neg__(self):
        return I(-self.hi,-self.lo)
    def __sub__(self,other):
        return self+(-other)
    def __mul__(self,other):
        p = (self.lo*other.lo,self.lo*other.hi,self.hi*other.lo,self.hi*other.hi)
        return I(min(p)//S,ceil_div(max(p),S))
    def divide(self,other):
        assert not other.lo <= 0 <= other.hi, "zero denominator interval"
        if other.hi < 0:
            return (-self).divide(-other)
        pairs=[(a*S,b) for a in (self.lo,self.hi) for b in (other.lo,other.hi)]
        return I(min(a//b for a,b in pairs),max(ceil_div(a,b) for a,b in pairs))
    def times_int(self,n):
        return I(self.lo*n,self.hi*n) if n >= 0 else I(self.hi*n,self.lo*n)
    def divide_int(self,n):
        assert n > 0
        return I(self.lo//n,ceil_div(self.hi,n))
    def absolute_upper(self):
        return max(abs(self.lo),abs(self.hi))
    def contains_q(self,value):
        return self.lo <= value <= self.hi
    def nonnegative(self):
        assert self.hi >= 0
        return I(max(0,self.lo),self.hi)

ZERO,ONE = I(0),I(S)

def integer(n):
    return I(n*S)

def fraction(n,d):
    if d < 0:n,d=-n,-d
    assert d > 0
    return I(n*S//d,ceil_div(n*S,d))

@lru_cache(maxsize=65536)
def binary32(bits):
    assert isinstance(bits,int) and 0 <= bits < 2**32
    sign,exponent,mantissa = bits>>31,(bits>>23)&255,bits&0x7fffff
    assert exponent != 255,"nonfinite source"
    power = -149 if exponent==0 else exponent-150
    if exponent:mantissa += 2**23
    value=mantissa << (BITS+power)
    return I(-value if sign else value)

@lru_cache(maxsize=65536)
def exp_positive_point(x):
    """e^(x/S), x>=0, via reduced positive Taylor sum and geometric tail."""
    assert 0 <= x <= 256*S, "positive exp argument outside frozen bound"
    COUNTS["exp_evaluations"] += 1
    if x == 0:return ONE
    m=0
    while ceil_div(x,1<<m) > S//16:m+=1
    y=I(x//(1<<m),ceil_div(x,1<<m))
    assert 0 <= y.lo <= y.hi <= S//16
    total,term=ONE,ONE
    for k in range(1,N+1):
        term=(term*y).divide_int(k)
        total=total+term
    following=(term*y).divide_int(N+1)
    tail=following.divide(ONE-y.divide_int(N+2))
    value=I(total.lo,total.hi+tail.hi)
    for _ in range(m):value=value*value
    assert value.lo > 0
    return value

@lru_cache(maxsize=65536)
def tanh_point(x):
    COUNTS["tanh_evaluations"] += 1
    if x == 0:return ZERO
    if x < 0:return -tanh_point(-x)
    if x >= 128*S:
        # e>2 implies 1-tanh(x)<2*e^(-2x)<2/S for x>=128.
        return I(S-2,S)
    e=exp_positive_point(2*x)
    value=(e-ONE).divide(e+ONE)
    # Analytic 0 <= tanh(x) <= 1, not numerical clipping of native state.
    return I(max(0,value.lo),min(S,value.hi))

def tanh_interval(x):
    # Exact tanh is increasing on the whole real line.
    return I(tanh_point(x.lo).lo,tanh_point(x.hi).hi)

@lru_cache(maxsize=65536)
def bernoulli_point(x):
    COUNTS["bernoulli_evaluations"] += 1
    if x == 0:return ONE
    if x < 0:return bernoulli_point(-x)+I(-x)
    if x <= S >> 120:
        # From -1 <= B'(z) <= 0 and B(0)=1.
        return I(S-x,S)
    e=exp_positive_point(x)
    denominator=e-ONE
    assert denominator.lo > 0
    value=I(x).divide(denominator)
    return I(max(0,value.lo),min(S,value.hi))

def bernoulli_interval(x):
    # B(z)=z/(exp(z)-1), extended by B(0)=1, is decreasing.
    return I(bernoulli_point(x.hi).lo,bernoulli_point(x.lo).hi)

def up_product(a,b):
    assert a >= 0 and b >= 0
    return ceil_div(a*b,S)

def report_q(x):
    return {"q256":str(x),"approx":x/S}

def report_i(x):
    return {"lo_q256":str(x.lo),"hi_q256":str(x.hi),"lo_approx":x.lo/S,"hi_approx":x.hi/S}
