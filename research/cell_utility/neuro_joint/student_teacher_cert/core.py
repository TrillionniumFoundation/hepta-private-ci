"""An integer acceptance test for independently reconstructed H = X^T X + 4I and b = X^T y."""
from pathlib import Path
import struct

import numpy as np

from prefix import Q

HERE=Path(__file__).parent
N=85
CAP=1<<20
LIMIT=8*Q
COARSE=1<<26
LEVELS=(12,16,20,24,28,30)
VECTOR=struct.Struct("<85I")
LOCAL=struct.Struct(f"<{1+3*N+N*N}I")
check_int=lambda v:type(v)==int


def check(value):
    if not value:
        raise ArithmeticError("certificate invariant")


def size(p):
    check(p in LEVELS)
    return 1+VECTOR.size+(p*N+7)//8


def generate(h,b,q,p):
    """One binary64 refinement from an integer residual. No correctness assumption on the refinement."""
    check(p in LEVELS)
    residual=Q*np.asarray(b,dtype=np.int64)-np.asarray(h,dtype=np.int64)@np.asarray(q,dtype=np.int64)
    z=np.linalg.solve(h,residual)
    check(np.isfinite(z).all() and max(abs(z))<2)
    return tuple(np.rint(z*(1<<p)).astype(np.int64).tolist())


def encode(q,f,p):
    check(p in LEVELS and len(q)==len(f)==N)
    check(all(check_int(v) and abs(v)<=LIMIT for v in q))
    check(all(check_int(v) for v in f))
    # Reserve zero to invalidate either endpoint or any offset outside the open half-grid.
    half=1<<(p-1)
    tag=lambda value:value+half if -half<value<half else 0
    bits=sum(tag(value)<<(p*j) for j,value in enumerate(f))
    return bytes([p])+VECTOR.pack(*(LIMIT+v for v in q))+bits.to_bytes((N*p+7)//8,"little")


def decode(wire):
    """Independent bounded shift register. No unconsumed high bit may be set."""
    check(len(wire)>0 and wire[0] in LEVELS and len(wire)==size(wire[0]))
    p=wire[0]
    q=VECTOR.unpack_from(wire,1)
    data=iter(wire[1+VECTOR.size:])
    pending=available=0
    offsets=[]
    for _ in range(N):
        while available<p:
            pending+=next(data)<<available
            available+=8
        offsets.append(pending%(1<<p))
        pending//=1<<p
        available-=p
    check(not pending and not list(data))
    return p,q,tuple(offsets)


def local(context,wire):
    p,words,offset=decode(wire)
    check(len(context)==LOCAL.size-4-2*VECTOR.size)
    return struct.pack("<I",p)+VECTOR.pack(*words)+VECTOR.pack(*offset)+context


def context(h,b):
    check(len(h)==len(b)==N and all(len(row)==N for row in h))
    check(all(check_int(v) and 0<=v<CAP for row in h for v in row))
    check(all(check_int(v) and 0<=v<CAP for v in b))
    check(all(h[i][i]>=4 and all(h[i][j]==h[j][i] for j in range(i)) for i in range(N)))
    # Shape and symmetry checks do not prove provenance. Use only with the local Gram reconstruction.
    return VECTOR.pack(*b)+b"".join(VECTOR.pack(*row) for row in h)


def status(frame):
    """Match the native order of checks with unbounded Python integers."""
    if len(frame)!=LOCAL.size:
        return 100
    p,*values=LOCAL.unpack(frame)
    if p not in LEVELS:
        return 101
    scale=1<<p
    q=values[:N]
    f=values[N:2*N]
    b=values[2*N:3*N]
    gap=scale
    for x,y in zip(q,f,strict=True):
        if x>2*LIMIT:
            return 101
        if y==0 or y>=scale:
            return 102
        gap=min(gap,2*min(y,scale-y))
    norm=0
    for i,v in enumerate(b):
        row=values[(3+i)*N:(4+i)*N]
        if v>=CAP or max(row)>=CAP:
            return 101
        coarse=sum(x*(y-LIMIT) for x,y in zip(row,q,strict=True))-Q*v
        if abs(coarse)>=COARSE:
            return 103
        residual=coarse*scale+sum(x*(y-scale//2) for x,y in zip(row,f,strict=True))
        norm+=residual**2
        if norm>=4*gap**2:
            return 104
    return 0


def proof(h,b,q,f,p):
    """The direct, unscaled-by-bias theorem check. Keep the two sums independent of the codec."""
    s=1<<p
    g=s-2*max(map(abs,f))
    z=[u*s+v for u,v in zip(q,f,strict=True)]
    r=[sum(a*v for a,v in zip(row,z,strict=True))-s*Q*y for row,y in zip(h,b,strict=True)]
    return g,sum(x*x for x in r)
