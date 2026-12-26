"""UCI 501 experiment. Numeric transition, child shrinkage and count words."""
from collections import Counter
import ctypes as ct
from hashlib import sha256
from itertools import product
from pathlib import Path
import random
from struct import pack
import sys

from room_data import check,digest,encode
from site_data import HERE,read

BAD=(1<<64)-1
P=1<<20
NA=10_000_001
MASK=(1<<32)-1


def rnd(a,b):
    return (2*a+b)//(2*b)


def direction(prev,now):
    if max(prev,now)>NA:
        return BAD
    if NA in (prev,now):
        return 3
    delta=now-prev
    return 0 if delta<=-5000 else 2 if delta>=5000 else 1


def shrink(word,parent):
    n,k=word&65535,word>>16
    if k>n or parent>P:
        return BAD
    return rnd(P*k+32*parent,n+32)


def step(word,mode):
    n,k=word&65535,word>>16
    if k>n or mode>2 or (n==65535 and mode):
        return BAD
    value=rnd((2*k+1)*P,2*n+2)
    return (value<<32)+word+int(mode>0)+65536*int(mode==2)


class Native:
    def __init__(self,word,lag):
        self.functions={}
        self.trace=sha256()
        self.count=Counter()
        self.rejected=Counter()
        for key,path,report,ref in [("lag_code",lag,"lag",direction),
                                    ("lag_shrink",lag,"lag",shrink),
                                    ("niche_word",word,"word",step)]:
            so=Path(path).resolve()/(key+".so")
            expected=read(HERE/(report+"_build.json"))["modules"][key]["shared_sha256"]
            check(digest(so.read_bytes())==expected,"kernel identity")
            fn=getattr(ct.CDLL(str(so)),key)
            fn.argtypes=[ct.c_uint64]*2
            fn.restype=ct.c_uint64
            self.functions[key]=(fn,ref)

    def call(self,key,a,b,edges=False):
        fn,ref=self.functions[key]
        value=fn(a,b)
        check(value==ref(a,b),"independent integer answer")
        self.count[key]+=1
        self.trace.update(key.encode()+pack("<QQQ",a,b,value))
        if value==BAD:
            check(edges,"unexpected rejection")
            self.rejected[key]+=1
        return value

    def report(self):
        return dict(calls=dict(self.count),rejected=dict(self.rejected),trace=self.trace.hexdigest())


def edges(word,lag):
    api=Native(word,lag)
    values=(0,1,4999,5000,5001,74999,75000,NA-5001,NA-5000,NA-1,NA,NA+1,BAD)
    for x,y in product(values,repeat=2):
        api.call("lag_code",x,y,edges=True)
    x=(0,1,2,31,32,33,65534,65535)
    for n,k in product(x,repeat=2):
        code=n+(k<<16)
        for p in (0,1,P//2,P-1,P,P+1,BAD):
            api.call("lag_shrink",code,p,edges=True)
        for m in (0,1,2,3,BAD):
            api.call("niche_word",code,m,edges=True)
    for code in (1<<32,BAD):
        for key in ("lag_shrink","niche_word"):
            api.call(key,code,0,edges=True)
    rng=random.Random(129081)
    for _ in range(8192):
        n=rng.randrange(65536)
        code=n+(rng.randrange(n+1)<<16)
        api.call("lag_shrink",code,rng.randrange(P+1))
        api.call("lag_code",rng.randrange(NA+1),rng.randrange(NA+1))
        api.call("niche_word",code,rng.randrange(3),edges=True)
    return api.report()


if __name__=="__main__":
    sys.stdout.buffer.write(encode(edges(*sys.argv[1:])))
