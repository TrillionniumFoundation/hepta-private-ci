"""Native Q20 maximal prefix-feasible step, checked against a direct integer root."""
import ctypes as ct
from hashlib import sha256
from itertools import product
from math import isqrt
from pathlib import Path
from random import Random
from struct import pack
import sys

from lag_native import P,BAD
from room_data import check,digest,encode
from site_data import HERE,read

B=P*P


def closed(p,q,r,allow,unit=P):
    if not (0<=p<=unit and 0<=q<=unit and 0<=r<=unit**2 and allow in (0,1)):
        return BAD
    lo=max(0,unit-isqrt((unit-p)**2+r))
    hi=min(unit,isqrt(p*p+r))
    if not allow:
        if p*2>=unit:
            lo=max(lo,unit//2)
        else:
            hi=min(hi,unit//2-1)
    return max(lo,min(q,hi))


def worst(p,x,unit=P):
    return max((x-y)**2-(p-y)**2 for y in (0,unit))


class Clip:
    def __init__(self,root):
        path=Path(root).resolve()/"prefix_clip.so"
        sha=read(HERE/"prefix_build.json")["modules"]["prefix_clip"]["shared_sha256"]
        check(digest(path.read_bytes())==sha,"module")
        self.fn=ct.CDLL(str(path)).prefix_clip
        self.fn.argtypes=[ct.c_uint64]*4
        self.fn.restype=ct.c_uint64
        self.calls=self.rejected=0
        self.trace=sha256()

    def call(self,p,q,r,allow,edge=False):
        check(all(type(v) is int and 0<=v<=BAD for v in (p,q,r,allow)),"domain")
        z=self.fn(p,q,r,allow)
        self.calls+=1
        self.trace.update(pack("<5Q",p,q,r,allow,z))
        check(z==closed(p,q,r,allow),"integer root vs native bisection")
        if z==BAD:
            self.rejected+=1
            check(edge,"invalid input")
        return z

    def report(self):
        return dict(calls=self.calls,rejected=self.rejected,trace=self.trace.hexdigest())


def edges(root):
    api=Clip(root)
    grid=0
    for unit in (2,4,8,16):
        for p,r,a in product(range(unit+1),range(unit*unit+1),(0,1)):
            pool=[z for z in range(unit+1) if worst(p,z,unit)<=r and
                  (a or ((2*p>=unit)==(2*z>=unit)))]
            for q in range(unit+1):
                check(closed(p,q,r,a,unit)==min(pool,key=lambda z:abs(z-q)),"enumerated optimum")
                grid+=1
    values=(0,1,P//2-1,P//2,P//2+1,P-1,P,P+1,BAD)
    for p,q,r,a in product(values,values,(0,1,P-1,P,B//4,B-1,B,B+1,BAD),(0,1,2,BAD)):
        api.call(p,q,r,a,edge=True)
    rng=Random(1573)
    for _ in range(50000):
        p,q=rng.randrange(P+1),rng.randrange(P+1)
        x=rng.randrange(P+1)
        d=worst(p,x)
        r=rng.choice((rng.randrange(B+1),d,max(0,d-1),min(B,d+1)))
        allow=rng.randrange(2)
        z=api.call(p,q,r,allow)
        check(worst(p,z)<=r and min(p,q)<=z<=max(p,q) and
              (allow or ((p*2>=P)==(z*2>=P))),"prefix")
        if z!=q:
            n=z+(1 if z<q else -1)
            check(worst(p,n)>r or (not allow and (p*2>=P)!=(n*2>=P)),"adjacent infeasible")
    return dict(native=api.report(),small_grid=grid)


if __name__=="__main__":
    sys.stdout.buffer.write(encode(edges(Path(sys.argv[1]))))
