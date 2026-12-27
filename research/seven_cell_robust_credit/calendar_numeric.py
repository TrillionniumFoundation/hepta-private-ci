"""The host retains the scoring ledger. Native HIA controls saturated steps and replacement."""
from collections import Counter
from fractions import Fraction as F
from hashlib import sha256
from itertools import product
import json
import os
from pathlib import Path
import random
import sys

from hour_numeric import MAX,BAD
from quarter_bare import mapped
from scale_audit import check

PIN = "e54103d8b8bf826e78dbf4f71925272dc4292b5cf25b60b39ac519ff6b24fc0a"
SUB = 65536
SHIFT = 8*MAX*SUB
CAP = 18_000_000_000


def reference(key,args):
    if key=="adjust":
        x,d,n = args
        if x<=MAX and d<=2*SHIFT and n<=8:
            v = x+((d-SHIFT)*n+4*SUB)//(8*SUB)
            return max(0,min(MAX,v))
    elif key=="admit":
        a,b,c,d,w = args
        if max(a,b,c,d)<=CAP and w<=10:
            return int(b<a and d<c and w>=5)
    return BAD


class Device:
    def __init__(self,image):
        self.fds = []
        self.calls = Counter()
        self.lib = mapped(image,PIN,"calendar",self.fds)
        check(set(self.lib)=={"adjust","admit"})

    def raw(self,k,*args):
        check(all(type(x)==int and 0<=x<=BAD for x in args))
        result = self.lib[k](*args)
        check(result==reference(k,args))
        self.calls[k] += 1
        return result

    def __call__(self,k,*args):
        result = self.raw(k,*args)
        check(result!=BAD)
        return result

    def close(self):
        while self.fds:
            os.close(self.fds.pop())


def cases(api):
    rejected = 0
    h = sha256()
    rng = random.Random(715)
    for x,d,g in product((0,1,MAX//2,MAX-1,MAX,MAX+1,BAD),
                 (0,SHIFT-4*SUB-1,SHIFT-4*SUB,SHIFT-4*SUB+1,SHIFT-1,SHIFT,SHIFT+1,
                  SHIFT+4*SUB-1,SHIFT+4*SUB,SHIFT+4*SUB+1,2*SHIFT,2*SHIFT+1,BAD),
                 (*range(10),BAD)):
        v = api.raw("adjust",x,d,g)
        h.update(v.to_bytes(8))
        rejected += v==BAD
    for _ in range(16384):
        x,d,g = rng.randint(0,MAX),rng.randint(0,2*SHIFT),rng.randint(0,8)
        v = api("adjust",x,d,g)
        r = F(x)+(F(d,8*SUB)-MAX)*g+F(1,2)
        check(v==max(0,min(MAX,r//1)))
        h.update(v.to_bytes(8))
    for fees in product((0,1,2,CAP,CAP+1,BAD),repeat=4):
        for n in (0,4,5,6,10,11,BAD):
            v = api.raw("admit",*fees,n)
            h.update(v.to_bytes(8))
            rejected += v==BAD
    return dict(calls=api.calls,trace=h.hexdigest(),rejected=rejected)


if __name__=="__main__":
    api = Device(Path(sys.argv[1]))
    try:
        print(json.dumps(cases(api),indent=2,sort_keys=True))
    finally:
        api.close()
