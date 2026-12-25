"""Deterministic black-box functional comparison of the two-group readout ABI."""
from collections import Counter
from fractions import Fraction as F
from hashlib import sha256
import json
from pathlib import Path
import random
import struct
import sys

from forecast_hia_peer import Kernel,check,NAME,PIN

Q=1<<24


def mult(x,y):
    return round(F(x*y,Q))


def power(x,lag):
    v=Q
    for bit in reversed(bin(lag)[2:]):
        if bit=="1":
            v=mult(v,x)
        x=mult(x,x)
    return v


def scale(v,cap,total):
    return (1 if v>=0 else -1)*(abs(v)*cap//total)


def words(row):
    return struct.pack("<"+"Q"*len(row),*(x%(1<<64) for x in row))


def test(root):
    implementations=[Kernel(root/tag/(NAME+".so")) for tag in ("joint","candidate")]
    trace=sha256()
    rng=random.Random(240652)
    count=Counter()

    def verify(name,request,reply,capacity=80):
        raw=words(request)
        expected=words(reply) if reply is not None else b"\xa5"*capacity
        code=80 if reply is not None else 4294967294
        for kernel in implementations:
            result,observed=kernel.invoke(raw,capacity)
            check(result==code and observed==expected,name)
        count[name]+=1
        trace.update(raw)
        trace.update(expected)
        trace.update(code.to_bytes(8,"little"))

    def finish(n,a,b,group,budget):
        clipped=[max(-group,min(group,v)) for v in (a,b)]
        norm=sum(map(abs,clipped))
        over=int(norm>budget)
        times=over+int(a!=clipped[0])+int(b!=clipped[1])
        deltas=[scale(q,budget,norm) for q in clipped] if over else clipped
        request=[1,2,2,0,0,n,0,0,0,group,budget,0,0,0,0,0,a,b]
        verify("projection",request,[1,2,2,n,times,norm,over,0,*deltas])
        count["group_clips"]+=times-over
        count["global_clips"]+=over
        return request

    def step(n,inputs,m,lag,decay,rate,group,budget,arm,prior):
        request=[1,1,2,2,1,n,lag,decay,rate,group,budget,arm,0,0,0,0,
                 *inputs,m,Q,0,Q,0,Q,Q,*prior]
        factor=power(decay,lag)
        new=[old+mult(mult(mult(x,factor),rate),m) for x,old in zip(inputs,prior,strict=True)]
        if arm==3:
            new=prior
        verify("feedback",request,[1,1,2,n+1,factor,0,0,0,*new])
        return request,new

    try:
        first=finish(0,0,0,Q,2*Q)
        initial,_=step(0,[Q//2,Q//2],Q//4,5,Q,Q//2,Q,2*Q,0,[0,0])
        for size in range(80):
            verify("short",first,None,size)
            verify("short",initial,None,size)
        points=(-Q,-Q+1,-Q//2,-3,-1,0,1,3,Q//2,Q-1,Q)
        for x in points:
            for y in points:
                for m in points:
                    for arm in (0,3):
                        _,a=step(0,[x,y],m,1,Q,Q//2,Q//5,Q//7,arm,[0,0])
                        finish(1,*a,Q//5,Q//7)
        for i in range(128):
            n=(1,2,7,16,31,63,64,1024)[i%8]
            group,budget=rng.randint(1,Q),rng.randint(1,Q)
            prior=[0,0]
            mode=3 if i%13==0 else 0
            for k in range(n):
                x,y,m=(rng.randint(-Q,Q) for _ in range(3))
                decay=(Q,Q-1,Q//2,0,rng.randint(0,Q))[k%5]
                lag=(0,1,4,5,200,2**64-1)[(k+i)%6]
                _,prior=step(k,[x,y],m,lag,decay,rng.randint(0,Q),group,budget,mode,prior)
            finish(n,*prior,group,budget)
            count["chains"]+=1
        return dict(manifest=PIN,images=len(implementations),cases=dict(count),protocol=trace.hexdigest(),
                    code=sha256(Path(__file__).read_bytes()).hexdigest(),authority=False)
    finally:
        for k in implementations:
            k.close()


if __name__=="__main__":
    print(json.dumps(test(Path(sys.argv[1]).resolve()),sort_keys=True,indent=2))
