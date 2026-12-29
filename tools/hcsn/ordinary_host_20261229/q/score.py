"""Fixed four-hour forecast and Q32 score. No model or data import."""
from math import isqrt
Q=1<<24
ORIGINS=(31,35)
SOURCE='f18de3ad269cef59bb07b5438d79bb3042d3be49bdeecf01c1cd6d29695ee066'
GIT='a52c4925778c07c1ef1a2cf6fd01594919717d9e'

def encode(deltas):
    assert len(deltas)==16 and all(x in (-1,0,1) for x in deltas)
    vals=[sign*(Q//2) if j<4 else Q//2+sign*(Q//4) for j,sign in enumerate(deltas)]
    return vals+[isqrt(Q*Q-v*v) for v in vals]

def score(p,s):
    assert type(p) is int and 0<=p<=Q and type(s) is int and 0<=s<=4
    loss=s*(Q-p)**2+(4-s)*p*p
    return (1<<32)-((loss<<32)+2*Q*Q)//(4*Q*Q)
