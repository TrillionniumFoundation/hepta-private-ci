"""Read-only subtraction of one local paired count and Q20 estimation."""
import ctypes as ct
from hashlib import sha256
from itertools import product
from pathlib import Path
from random import Random
from struct import pack
import sys

from lag_native import P,BAD,MASK,rnd
from room_data import check,digest,encode
from site_data import HERE,read

MAXN=12*65535


def estimate(aggregate,local):
    n,h=aggregate&MASK,aggregate>>32
    m,s=local&65535,local>>16
    if not (n<=MAXN and 0<=s<=m<=n and 0<=h-s<=n-m):
        return BAD
    return rnd((2*(h-s)+1)*P,2*(n-m+1))


class Rate:
    def __init__(self,root):
        path=Path(root).resolve()/"cohort_rate.so"
        info=read(HERE/"cohort_build.json")["modules"]["cohort_rate"]
        check(digest(path.read_bytes())==info["shared_sha256"],"native group kernel")
        self.fn=ct.CDLL(str(path)).cohort_rate
        self.fn.argtypes=[ct.c_uint64]*2
        self.fn.restype=ct.c_uint64
        self.calls=0
        self.invalid=0
        self.trace=sha256()

    def call(self,total,own,edge=False):
        check(all(type(v) is int and 0<=v<=BAD for v in (total,own)),"counter words")
        result=self.fn(total,own)
        check(result==estimate(total,own),"integer reference")
        self.trace.update(pack("<QQQ",total,own,result))
        self.calls+=1
        if result==BAD:
            check(edge,"invalid aggregate")
            self.invalid+=1
        return result

    def report(self):
        return dict(calls=self.calls,rejected=self.invalid,trace=self.trace.hexdigest())


def edges(root):
    rate=Rate(root)
    values=[0,1,2,65534,65535,65536,MAXN-1,MAXN,MAXN+1,MASK]
    for n,h,m,s in product(values,repeat=4):
        if m<65536:
            rate.call(n+(h<<32),m+(s<<16),True)
    for u,v in product([0,1,MASK,BAD],repeat=2):
        rate.call(u,v,True)
    rng=Random(117)
    for _ in range(20000):
        m=rng.randrange(65536)
        s=rng.randrange(m+1)
        a=rng.randrange(MAXN-m+1)
        b=rng.randrange(a+1)
        y=rate.call((a+m)+((b+s)<<32),m+(s<<16))
        check(y==rate.call(a+(b<<32),0),"own contribution cancels")
    return rate.report()


if __name__=="__main__":
    sys.stdout.buffer.write(encode(edges(sys.argv[1])))
