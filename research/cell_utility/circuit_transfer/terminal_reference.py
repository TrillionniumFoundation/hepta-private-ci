"""Exact rational references, including signed-zero and tie handling."""
from fractions import Fraction as F
import struct

SIGN = 1 << 63
ONE = 0x3ff0000000000000
TWO = 0x4000000000000000
GAIN = 0x4004000000000000
ACTIONS = (0,4,5)


def bits(x):
    return struct.unpack("<Q", struct.pack("<d", x))[0]


def value(word):
    sign = -1 if word & SIGN else 1
    e = (word >> 52) & 2047
    if e == 2047 or not 0 <= word < 2**64:
        raise ValueError("nonfinite or invalid word")
    mant = word & ((1 << 52)-1)
    if e:
        mant |= 1 << 52
    power = max(e, 1)-1075
    return F(sign * mant << max(0,power), 1 << max(0,-power))


def nearest(x, negative_zero=False):
    x = F(x)
    sign = SIGN if x < 0 or (not x and negative_zero) else 0
    if not x:
        return sign
    a, b = abs(x.numerator), x.denominator
    e = a.bit_length()-b.bit_length()
    e -= (a << max(-e,0)) < (b << max(e,0))
    unit = max(e-52,-1074)
    scale = b << max(unit,0)
    q,r = divmod(a << max(-unit,0), scale)
    q += 2*r > scale or (2*r == scale and q%2)
    if q == 1 << 53:
        unit += 1
        q //= 2
    if unit > 971:
        raise OverflowError
    return sign | (((unit+1074) << 52)+q)


def add(a,b):
    return nearest(value(a)+value(b), a == b == SIGN)


def mul(a,b):
    return nearest(value(a)*value(b), bool((a ^ b) & SIGN))


def positive(a):
    return a if value(a) > 0 else 0


def best(scores):
    return ACTIONS[max(range(3), key=scores.__getitem__)]


def machine(p,c,t):
    x = add(c, t^SIGN)
    hi, lo = positive(add(x,ONE)), positive(add(x,ONE^SIGN))
    scale = add(ONE, mul(GAIN,add(hi,lo^SIGN)))
    rho = mul(GAIN,positive(add(ONE,x | SIGN)))
    z = mul(scale,add(mul(TWO,p),ONE^SIGN))
    scores = (0,add(z^SIGN,rho^SIGN),add(z,rho^SIGN))
    return scale,rho,*scores,best(tuple(map(value,scores)))


def utility(outcome, c, t):
    actual = outcome - c
    return actual - 5 * max(F(0), -actual-t)


def real(p,c,t):
    # From primitive returns, without using a hinge-form score generator.
    w, m, l = (utility(F(k),c,t) for k in (1,0,-1))
    submit = p*w + (1-p)*l
    put = p*l + (1-p)*w
    scores = (F(0),put-m,submit-m)
    ordered = sorted(scores,reverse=True)
    return ((w-l)/2,m-(w+l)/2,*scores),best(scores),ordered[0]-ordered[1]
