"""Binary64 reference evaluated one primitive at a time with exact rational arithmetic."""
from fractions import Fraction as F
from functools import lru_cache
from struct import pack,unpack

SIGN = 1<<63
UNIT = 1<<52
ONE = 1023<<52
TWO = 1024<<52
HALF5 = TWO+(1<<50)


def word(x):
    return unpack(">Q",pack(">d",x))[0]


def as_float(u):
    return unpack(">d",pack(">Q",u))[0]


@lru_cache(maxsize=8192)
def rational(u):
    exponent = (u>>52)&2047
    if exponent == 2047:
        raise ValueError("nonfinite")
    bits = u&(UNIT-1)
    if exponent:
        bits += UNIT
    power = max(1,exponent)-1075
    signed = -bits if u&SIGN else bits
    return F(signed<<max(0,power),1<<max(0,-power))


def nearest(value,negative_zero=False):
    if value==0:
        return SIGN if negative_zero else 0
    sign = SIGN if value<0 else 0
    n,d = abs(value.numerator),value.denominator
    exp = n.bit_length()-d.bit_length()
    if (n<<max(0,-exp)) < (d<<max(0,exp)):
        exp -= 1
    step = max(-1074,exp-52)
    den = d<<max(0,step)
    a,r = divmod(n<<max(0,-step),den)
    a += int(2*r>den or (2*r==den and a%2==1))
    if a<UNIT:
        return sign|a
    if a==2*UNIT:
        a,step = UNIT,step+1
    if step>971:
        raise OverflowError("out of domain")
    return sign|((step+1075)<<52)|(a-UNIT)


def add(x,y):
    return nearest(rational(x)+rational(y),x==y==SIGN)


def mul(x,y):
    return nearest(rational(x)*rational(y),bool((x^y)&SIGN))


def pos(w):
    return 0 if w&SIGN else w


def oracle(p,c,t):
    x = add(c,t^SIGN)
    l,r = pos(add(x,ONE)),pos(add(x,ONE^SIGN))
    a = add(ONE,mul(HALF5,add(l,r^SIGN)))
    rho = mul(HALF5,pos(add(ONE,x|SIGN)))
    signed = add(mul(TWO,p),ONE^SIGN)
    z = mul(a,signed)
    return a,rho,add(z^SIGN,rho^SIGN),add(z,rho^SIGN)


def terminal(p,c,t):
    """Unrounded utility at the three real rewards, without using the factored formula."""
    def u(r):
        return r-5*max(-r-t,0)
    good,fail,stop = u(1-c),u(-1-c),u(-c)
    return ((good-fail)/2, stop-(good+fail)/2,
            (1-p)*good+p*fail-stop,p*good+(1-p)*fail-stop)
