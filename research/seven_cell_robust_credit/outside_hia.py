"""Fixed-point ports for a single-step persistence residual."""
from collections import Counter
import ctypes as ct
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
import random
import struct
import sys

from candidate_peer import Joint
from forecast_hia_peer import Kernel,check,image
from forecast_hia_check import mult,words,Q

HERE=Path(__file__).resolve().parent
H=8*Q
K=4096
ORIGIN=32*Q
LOCK="fce0259169aea870f043b02460daa0e6514c2a12c27328e4e9b9839d6f0f4744"


def trunc(x,d):
    return x//d if x>=0 else -((-x)//d)


def inputs(value,old):
    return (trunc(value,8),trunc(old,8))


def rounded(n,d):
    return round_ratio(n,d) if n>=0 else -round_ratio(-n,d)


def round_ratio(n,d):
    q,r=divmod(n,d)
    return q+int(2*r>d or 2*r==d and q%2!=0)


def dot(x,b):
    return x[0]*b[0]+x[1]*b[1]


def step_packet(idx,phi,error,before):
    req=words([1,1,2,2,1,idx,5,Q,Q//2,Q,2*Q,0,0,0,0,0,*phi,error,Q,0,Q,0,Q,Q,*before])
    after=tuple(old+mult(mult(a,Q//2),error) for old,a in zip(before,phi,strict=True))
    return req,words([1,1,2,idx+1,Q,0,0,0,*after]),after


def finish_packet(n,sums):
    delta=tuple(max(-Q,min(Q,v)) for v in sums)
    changes=sum(a!=b for a,b in zip(sums,delta,strict=True))
    return (words([1,2,2,0,0,n,0,0,0,Q,2*Q,0,0,0,0,0,*sums]),
            words([1,2,2,n,changes,sum(map(abs,delta)),0,0,*delta]),delta)


def packets(rows):
    """Successor at t+1 settles t. Padded IDs sort in the same order as admissions."""
    prior=(0,0)
    for j,((m,phi),(target,_)) in enumerate(zip(rows,rows[1:])):
        req,reply,prior=step_packet(j,phi,trunc(target-m,16),prior)
        yield req,reply
    yield finish_packet(len(rows)-1,prior)[:2]


class Modules:
    def __init__(self,package,credit,extension):
        self.joint=Joint(package)
        self.numeric=Kernel(credit)
        raw=(extension/"manifest.json").read_bytes()
        check(sha256(raw).hexdigest()==LOCK and raw==(HERE/"outside_kernel.json").read_bytes(),"readout pin")
        spec=json.loads(raw)["artifacts"]["outside_readout"]
        check(spec["source_sha256"]==sha256((HERE/spec["source"]).read_bytes()).hexdigest(),"readout source")
        self.f=image(extension/"outside_readout.so",spec,"outside_readout",self.numeric.owned)
        self.f.argtypes=[ct.c_uint64]*5
        self.counts=Counter()

    def close(self):
        self.joint.close()
        self.numeric.close()

    def state(self,x,z):
        check(abs(x)<=H and abs(z)<=H,"temporal range")
        actual=self.joint.temporal(z+H,x+H,10,10)-H
        check(actual==trunc(x+z,2),"temporal drive")
        self.counts["temporal"]+=1
        return actual

    def proposal(self,rows):
        track=sha256()
        for req,expected in packets(rows):
            status,payload=self.numeric.invoke(req)
            check(status==80 and expected==payload,"feedback or projection")
            track.update(req+words([status])+payload)
            self.counts["credit" if len(req)==216 else "project"]+=1
        return struct.unpack("<2q",payload[-16:]),track.hexdigest()

    def read(self,phi,d,rate):
        check(0<=rate<=K and all(abs(v)<=Q for v in (*phi,*d)),"domain")
        value=self.f(*(v+Q for v in (*phi,*d)),rate)-ORIGIN
        check(value==trunc(rate*dot(phi,d),1<<32),"residual")
        self.counts["correction"]+=1
        return value


def verify(api):
    digest=sha256()
    grid=(-Q,-Q+1,-Q//2,-1,0,1,Q//2,Q-1,Q)
    samples=(0,1,3,K//2-1,K//2,K//2+1,K-1,K)
    def probe(p,q,x,z,v):
        ans=api.read((p,q),(x,z),v)
        digest.update(struct.pack("<6q",p,q,x,z,v,ans))
    for args in product(grid,grid,grid,grid,samples):
        probe(*args)
    for i in range(K+1):
        for pair in ((Q,Q,Q,Q),(-Q,Q,Q,-Q),(Q-1,Q,-Q,Q),(-1,1,Q-1,-Q)):
            probe(*pair,i)
    source=random.Random(291618)
    for _ in range(65536):
        probe(*(source.randint(-Q,Q) for _ in range(4)),source.randint(0,K))
    for j in range(5):
        for v in ((2*Q if j<4 else K)+1,2**64-1):
            args=[Q,Q,Q,Q,K]
            args[j]=v
            check(api.f(*args)==2**64-1,"invalid extent")
    return dict(grid=len(grid)**4*len(samples),sweep=4*(K+1),random=65536,invalid=10,
                complete=api.counts["correction"],stream=digest.hexdigest(),manifest=LOCK)


if __name__=="__main__":
    api=Modules(*(Path(n).resolve() for n in sys.argv[1:]))
    try:
        print(json.dumps(verify(api),sort_keys=True,indent=2))
    finally:
        api.close()
