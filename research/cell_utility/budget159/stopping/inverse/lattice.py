"""Two RN64 operations inverted on the exact lattice of subnormals."""
from struct import pack,unpack
from ...reproduce import require

BIT = 1<<52
SIGN = 1<<63
LIMIT = 2047<<52


def word(x):
    return unpack("<Q",pack("<d",x))[0]


def units(k):
    sign = k>>63
    u = k&(SIGN-1)
    require(0<=k<1<<64 and u<LIMIT,"non-finite value")
    e,v = divmod(u,BIT)
    value = (BIT+v)<<(e-1) if e else v
    return -value if sign else value


def magnitude(n,upper):
    """Smallest binary64 >= n, or largest <= n, measured in units of 2^-1074."""
    require(n>=0,"unsigned length")
    s = max(n.bit_length()-53,0)
    q = n>>s
    k = (s<<52)+q+int(upper and q<<s!=n)
    require(k<LIMIT,"out of range")
    return k


def floor_word(n):
    return magnitude(n,False) if n>=0 else SIGN+magnitude(-n,True)


def predecessor(k):
    if k in (0,SIGN):
        return SIGN+1
    return k+1 if k&SIGN else k-1


def upper_twice(k):
    # Largest integer 2*x that still rounds to <= k, accepting equality iff k is even.
    if k==SIGN:
        k = 0
    return units(k)+units(k-1 if k&SIGN else k+1)-(k&1)


def inverse(u,b,t,strict):
    require(type(strict) is bool,"tie rule")
    k = predecessor(t) if strict else t
    y = floor_word(upper_twice(k)//2-units(u))
    lo = units(b)-upper_twice(y)//2
    return magnitude(max(lo,0),True)
