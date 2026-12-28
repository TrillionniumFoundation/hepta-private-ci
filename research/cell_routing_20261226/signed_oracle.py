"""Finite binary64 exact arithmetic and an independent nearest-even integer encoder."""
from fractions import Fraction as Q

TOP = 1<<63
MASK = TOP-1
HIDDEN = 1<<52
INF = 2047<<52


def number(word):
    e, m = divmod(word&MASK,HIDDEN)
    if e == 2047:
        raise ValueError("nonfinite")
    numerator = (m+HIDDEN if e else m)*(-1 if word&TOP else 1)
    # Interpret every number as an integer multiple of the minimum subnormal.
    return Q(numerator << max(0,e-1),1<<1074)


def encode(value,negative_zero):
    if value==0:
        return TOP if negative_zero else 0
    sign = TOP if value<0 else 0
    a,b = abs(value.numerator), value.denominator
    e = a.bit_length()-b.bit_length()
    if (a<<max(0,-e)) < (b<<max(0,e)):
        e -= 1
    precision = max(-1074,e-52)
    denominator = b<<max(0,precision)
    m,r = divmod(a<<max(0,-precision),denominator)
    m += int(2*r>denominator or (2*r==denominator and m%2))
    if m == 2*HIDDEN:
        m //= 2
        precision += 1
    if precision > 971:
        return sign|INF
    return sign | ((precision+1074)*HIDDEN+m)


def expected(op,a,b):
    if (a&MASK)>=INF or (b&MASK)>=INF or op>3 or (op==3 and b&MASK==0):
        return 2,None
    x,y = number(a),number(b)
    if op in (0,1):
        z = x+y if op==0 else x-y
        # Same-sign negative zero only. Exact opposite cancellations round to +0.
        negative = not x and not y and a&TOP and ((b^(op<<63))&TOP)
    else:
        z = x*y if op==2 else x/y
        negative = (a^b)&TOP
    answer = encode(z,negative)
    return (3,None) if (answer&MASK)>=INF else (0,answer)
