"""Exact reference checks for the repository's Q24 contract under the joint distribution."""
from collections import Counter
import ctypes as ct
from fractions import Fraction as Q
from hashlib import sha256
from pathlib import Path
import json
import random
import struct
import sys

from pair_peer import image
from sense_prepare import HERE,check,digest

ONE=1<<24
MASK=2**64-1
INVALID=2**32-1
SHORT=INVALID-1


def toward(n,d):
    return (1 if n>=0 else -1)*(abs(n)//d)


def exp_delay(t,tau):
    if t>=32*tau:
        return 0
    unit=ONE*ONE
    x=t*unit//tau
    n=0
    while x>unit//2:
        n+=1
        x=(x+1)//2
    v=term=unit
    for i in range(1,17):
        term=toward(-term*x,unit*i)
        v+=term
    for _ in range(n):
        v=v*v//unit
    return round(Q(v,ONE))


def mul(x,y):
    return round(Q(x*y,ONE))


def decay(base,index):
    v=ONE
    while index:
        if index%2:
            v=mul(v,base)
        index//=2
        if index:
            base=mul(base,base)
    return v


def words(*values):
    return struct.pack(f"<{len(values)}Q",*(i&MASK for i in values))


def header(*values):
    check(len(values)<=16,"shape")
    return words(*values).ljust(128,b"\0")


def request(fn,src,expected=None,capacity=128,code=0):
    raw=ct.create_string_buffer(src,len(src))
    guard=b"\x9d"*capacity
    dst=ct.create_string_buffer(guard,capacity)
    n=fn(raw,len(src),dst,capacity,None,0)
    if expected is not None:
        if n!=len(expected) or dst.raw[:n]!=expected:
            raise ValueError(("temporal value",len(src),n,len(expected),
                              list(struct.iter_unpack("<Q",dst.raw[:min(n,capacity)//8*8]))[:12],
                              list(struct.iter_unpack("<Q",expected))[:12]))
        check(dst.raw[n:]==guard[n:],"reply tail")
    else:
        check(n==code and dst.raw==guard,"unchanged on refusal")
    check(raw.raw==src,"read-only input")


def measure(fn):
    rng=random.Random(241225)
    counts=Counter()
    proof=sha256()
    def expect(op,data,out):
        request(fn,data,out,max(len(out)+8,128))
        counts[op]+=1
        proof.update(data+out)
    for i in range(2048):
        edges=(0,1,2,ONE//2,ONE,2**63-1,2**63,MASK)
        signed=(-2**63,-ONE,-1,0,1,ONE,2**63-1)
        t=edges[i%len(edges)] if i<128 else rng.getrandbits(64)
        tau=max(1,edges[i//8%len(edges)]) if i<128 else rng.randrange(1,MASK+1)
        a=signed[i%7] if i<128 else rng.randrange(-2**63,2**63)
        b=signed[i//7%7] if i<128 else rng.randrange(-2**63,2**63)
        r=(0,1,ONE//2,ONE-1,ONE)[i%5] if i<128 else rng.randrange(ONE+1)
        for op,x,y,z,value in ((3,t,tau,0,exp_delay(t,tau)),(4,a,r,0,mul(a,r)),
                               (5,a,b,r,round(Q(a*r+b*(ONE-r),ONE))),(6,t,tau,0,int(t>=tau))):
            expect(op,header(1,op,x,y,z),words(1,op,x,y,z,value,0,0))
    for arm in range(4):
        for groups in (2,4,8):
            zero=[0]*groups
            priors=zero[:]
            for i in range(64):
                e=[rng.randrange(-4*ONE//groups,4*ONE//groups+1) for _ in zero]
                u=[rng.randrange(-ONE,ONE+1) for _ in zero]
                rate=rng.randrange(ONE+1)
                base=(ONE,ONE-1,ONE//2,0,rng.randrange(ONE+1))[i%5]
                lag=(0,1,7,31,MASK)[(i//5)%5]
                rho=decay(base,lag)
                mean=toward(sum(u),groups) if arm==2 else 0
                sig=(u,u[1:]+u[:1],[mean]*groups,zero)[arm]
                result=[old+mul(mul(rate,mul(x,rho)),y) for old,x,y in zip(priors,e,sig,strict=True)]
                source=header(1,1,groups,groups,groups,i,lag,base,rate,ONE,ONE,arm)+words(*e,*u)
                for j in range(groups):
                    unit=[int(k==j)*ONE for k in range(groups)]
                    source+=words(*unit,*unit)
                expect(1,source+words(*priors),words(1,1,groups,i+1,rho,mean,0,0,*result))
                priors=result
                local=ONE//(2+i%3)
                cap=ONE//(1+i%7)
                clipped=[max(-local,min(local,v)) for v in priors]
                l1=sum(map(abs,clipped))
                flag=int(l1>cap)
                projected=[toward(v*cap,l1) if flag else v for v in clipped]
                changes=sum(x!=y for x,y in zip(priors,clipped,strict=True))+flag
                final=header(1,2,groups,0,0,i+1,0,0,0,local,cap,0)+words(*priors)
                expect(2,final,words(1,2,groups,i+1,changes,l1,flag,0,*projected))
    for op in range(3,7):
        data=header(1,op,1,1,0)
        request(fn,data,capacity=63,code=SHORT)
        request(fn,data+b"x",code=INVALID)
        counts["short"]+=1
        counts["invalid"]+=1
    for item in (header(1,3,4,0,0),header(1,4,1,ONE+1,0),header(1,5,1,1,ONE+1),header(1,6,1,0,0)):
        request(fn,item,code=INVALID)
        counts["invalid"]+=1
    return dict(calls={str(k):v for k,v in counts.items()},proof=proof.hexdigest(),source=digest(Path(__file__)))


if __name__=="__main__":
    import os
    item=json.loads((HERE/"temporal_kernel.json").read_bytes())["entry"]
    handles=[]
    try:
        fn=image(Path(sys.argv[1]),item,"f0",handles)
        fn.argtypes=[ct.c_void_p,ct.c_uint64]*3
        fn.restype=ct.c_uint32
        print(json.dumps(measure(fn),sort_keys=True,indent=2))
    finally:
        for fd in handles:
            os.close(fd)
