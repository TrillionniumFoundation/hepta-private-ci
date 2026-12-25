"""Integer extrapolation partition. All arithmetic independently checked at the FFI."""
import ctypes as ct
from itertools import product
from pathlib import Path
import random
from struct import pack
import sys

from lag_native import BAD,NA,Native
from room_data import check,digest,encode
from site_data import HERE,read


def reference(prev,now,cut):
    if not 0<cut<NA or max(prev,now)>NA:
        return BAD
    if NA in (prev,now):
        return 3
    delta=now-prev
    if (now<cut and delta<=0) or (now>=cut and delta>=0):
        return 0
    return 1+int((now+delta>=cut)!=(now>=cut))


class Crossing(Native):
    def __init__(self,word,lag,crossing):
        super().__init__(word,lag)
        so=Path(crossing).resolve()/"cross_bin.so"
        expected=read(HERE/"crossing_build.json")["modules"]["cross_bin"]["shared_sha256"]
        check(digest(so.read_bytes())==expected,"crossing kernel")
        self.key=ct.CDLL(str(so)).cross_bin
        self.key.argtypes=[ct.c_uint64]*3
        self.key.restype=ct.c_uint64

    def group(self,x,y,t,edges=False):
        check(all(type(v) is int and 0<=v<=BAD for v in (x,y,t)),"FFI domain")
        z=self.key(x,y,t)
        check(z==reference(x,y,t),"extrapolation bin")
        self.trace.update(b"cross_bin"+pack("<QQQQ",x,y,t,z))
        self.count["cross_bin"]+=1
        if z==BAD:
            check(edges,"unexpected rejection")
            self.rejected["cross_bin"]+=1
        return z


def edges(word,lag,crossing):
    api=Crossing(word,lag,crossing)
    cases=[0]*5
    test=(0,1,2,74999,75000,75001,149999,150000,150001,NA-1,NA,NA+1,BAD)
    def one(x,y,t):
        z=api.group(x,y,t,True)
        cases[4 if z==BAD else z]+=1
    for xyz in product(test,repeat=3):
        one(*xyz)
    for t in (1,75000,150000,NA-1):
        for d in range(-1000,1001):
            x,y=t+2*d,t+d
            for i in (-1,0,1):
                if 0<=x+i<NA and 0<=y<NA:
                    one(x+i,y,t)
    rng=random.Random(404)
    for _ in range(30000):
        one(rng.randrange(NA+2),rng.randrange(NA+2),rng.randrange(NA+2))
    check(min(cases)>0,"branch coverage")
    return dict(cases=cases,native=api.report())


if __name__=="__main__":
    sys.stdout.buffer.write(encode(edges(*sys.argv[1:])))
