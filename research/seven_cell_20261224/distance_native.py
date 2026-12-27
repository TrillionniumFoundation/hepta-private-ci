"""Shared L1 and squared L2 accumulation from five 12-bit terms per word."""
import ctypes
from hashlib import sha256
from itertools import product
from pathlib import Path
import random
from struct import pack,unpack
import sys

from disc_data import HERE,check,h,load,js

BAD=(1<<64)-1
SHIFT=1<<18
STEP=1<<48


def row_bytes(width):
    return 8*((width+4)//5)


def encode(row):
    out=[]
    for i in range(0,len(row),5):
        p=row[i:i+5]
        check(all(0<=v<4096 for v in p),"coordinate")
        out.append(sum(int(v)<<(12*j) for j,v in enumerate(p)))
    return pack("<"+"Q"*len(out),*out)


def words(data,width):
    check(1<=width<=48 and row_bytes(width)==len(data),"word size")
    return unpack("<"+"Q"*(len(data)//8),data)


class Kernel:
    def __init__(self,lib):
        p=(lib/"pair_distance.so").resolve()
        expected=load(HERE/"distance_build.json")["modules"]["pair_distance"]
        check(h(p.read_bytes())==expected["shared_sha256"],"HIA")
        self.fn=ctypes.CDLL(str(p)).pair_distance
        self.fn.restype=ctypes.c_uint64
        self.fn.argtypes=[ctypes.c_uint64]*4
        self.calls=self.terms=0
        self.trace=sha256()

    def pairs(self,q,refs,width,starts=None):
        # Pack the trace at the final reference distance, with both metrics.
        shape=[min(5,width-i) for i in range(0,width,5)]
        check(len(q)==len(shape) and all(len(v)==len(shape) for v in refs),"shape")
        if starts is None:
            starts=[0]*len(refs)
        out=[]
        for left,state in zip(refs,starts,strict=True):
            for u,v,n in zip(left,q,shape,strict=True):
                state=self.fn(state,u,v,n)
                if state==BAD:
                    raise ValueError("rejected native state")
            out.append(state)
        self.trace.update(pack("<"+"Q"*len(out),*out))
        self.calls+=len(out)*len(q)
        self.terms+=len(out)*width
        return out

    def report(self):
        return dict(calls=self.calls,terms=self.terms,pairs=self.trace.hexdigest())


def parts(state):
    return state//STEP,state%SHIFT,state%STEP//SHIFT


def valid(s,x,y,n):
    k,a,b=parts(s)
    return (1<=n<=5 and k+n<=48 and max(x,y)<1<<(12*n) and a<=4095*k and
            a<=b<=4095*a and a*a<=b*k and (a+b)%2==0)


def edges(lib):
    K=Kernel(lib)
    trace=sha256()
    ok=refused=0
    def examine(s,x,y,n):
        nonlocal ok,refused
        z=K.fn(s,x,y,n)
        trace.update(pack("<5Q",s,x,y,n,z))
        if not valid(s,x,y,n):
            check(z==BAD,"invalid word")
            refused+=1
            return
        terms=[abs(((x>>e)&4095)-((y>>e)&4095)) for e in range(0,n*12,12)]
        count,a,b=parts(s)
        check(parts(z)==(count+n,a+sum(terms),b+sum(d*d for d in terms)),"unpacked")
        ok+=1
    full=STEP+4095+4095**2*SHIFT
    states=(0,1,SHIFT,STEP,STEP+1,STEP+SHIFT+1,STEP+SHIFT+2,STEP+2*SHIFT+1,
            STEP+3*SHIFT+3,STEP+4097*SHIFT+1,full,43*full,47*full,48*full,BAD)
    limits=(0,1,4095,4096,(1<<48)-1,(1<<60)-1,1<<60,BAD)
    for args in product(states,limits,limits,(0,1,2,3,4,5,6,BAD)):
        examine(*args)
    rng=random.Random(639112)
    for width in range(1,49):
        for _ in range(16):
            a,b=([rng.randrange(4096) for _ in range(width)] for _ in range(2))
            dist=[abs(p-q) for p,q in zip(a,b,strict=True)]
            target=width,sum(dist),sum(k*k for k in dist)
            def advance(u,v,head):
                w=len(u)
                return K.pairs(words(encode(u),w),[words(encode(v),w)],w,[head])[0]
            whole=advance(a,b,0)
            check(parts(whole)==target,"scalar distance")
            if width>1:
                partial=advance(a[::2],b[::2],0)
                check(advance(a[1::2],b[1::2],partial)==whole,"partial sum")
    return dict(cases=ok,rejected=refused,digest=trace.hexdigest(),paired=K.report())


if __name__=="__main__":
    sys.stdout.buffer.write(js(edges(Path(sys.argv[1]))))
