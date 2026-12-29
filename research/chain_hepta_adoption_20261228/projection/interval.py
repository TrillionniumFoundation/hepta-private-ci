"""Outward-rounded certification of a constant-input segment on encoded rates.
All operations use integers. No state mutation or installation in a live kernel.
"""
from functools import lru_cache

S=1<<102
U=1<<48
H=1<<27
L=H*U


def nearest(n,d):
    q,r=divmod(n,d)
    return q+int(2*r>d or (2*r==d and q%2))


def ceil_div(n,d):
    return -((-n)//d)


@lru_cache(maxsize=128)
def box(p,bits):
    # 0 <= p/2^102 <= 64. The reduced argument has denominator 2^110.
    b=1<<bits
    def polynomial(n):
        lo=hi=b
        for j in range(n,0,-1):
            den=j<<110
            lo,hi=b-ceil_div(p*hi,den),b-p*lo//den
        return lo,hi
    n={160:32,256:48,512:84}[bits]
    lo=max(0,polynomial(n+1)[0])
    hi=min(b,polynomial(n)[1])
    for _ in range(8):
        lo,hi=lo*lo//b,ceil_div(hi*hi,b)
    return lo,hi,b


def one(anchor,drive,rate,dt,coefficient):
    if not all(type(x) is int for x in (anchor,drive,rate,dt)) or not (
        abs(anchor)<=L and abs(drive)<=H and 0<=rate<2**128 and 0<dt<2**64):
        raise ValueError("segment domain")
    p=rate*dt
    t=drive*U
    m=anchor-t
    if p==0 or m==0:
        return (anchor,nearest(anchor,U)),"exact"
    if p>64*S:
        # 2^76 exp(-64) < 1/2. Integer targets are also visible-grid points.
        return (t,drive),"tail"
    def outputs(z,b):
        n=t*b+m*z
        return nearest(n,b),nearest(n,b*U)
    # This path requires the reviewed Q102 coefficient, never an external estimate.
    a=coefficient(rate,dt)
    e=814
    left=outputs(max(0,a-e),S)
    right=outputs(min(S,a+e),S)
    if left==right:return left,"coarse"
    for bits in (160,256,512):
        lo,hi,b=box(p,bits)
        if not 0<=lo<=hi<=b:raise ArithmeticError("interval order")
        left,right=outputs(lo,b),outputs(hi,b)
        if left==right:return left,str(bits)
    return None,"undecided"
