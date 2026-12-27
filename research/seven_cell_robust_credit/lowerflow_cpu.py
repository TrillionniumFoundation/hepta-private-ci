"""Sealed HIA implementation of the signed lower continuation bound."""
from itertools import product
import json
import os
from pathlib import Path
import sys
import numpy as np

from quarter_bare import mapped
from lowerflow_offer import FRESH, SHIFT, campaign
from splitrisk_offer import G, N, check

PIN = "6afc8bd452a5d96f12004143d876f62fa3f8a51f2f7237ef81309b86b0bbda69"


def measure(folder,mode):
    check(mode in ("full","smoke"))
    n,seed = (N,FRESH) if mode=="full" else (64,11907)
    owned = []
    count = cases = refusals = 0
    try:
        fn = mapped(folder,PIN,"lowerflow",owned)["lower_mix"]
        h = SHIFT
        bad = 2**64-1
        edge = [0,1,h-1,h,h+1,2*h-1,2*h,2*h+1,bad]
        for a,b,p in product(edge,edge,(0,1,192,512,832,1023,1024,1025,bad)):
            valid = max(a,b)<=2*h and p<=1024
            z = p*(a-h)+(1024-p)*(b-h)
            expected = h+min(3*z,7*z)//8192 if valid else bad
            check(fn(a,b,p)==expected)
            cases += 1
            refusals += int(not valid)

        def native(a,b,p,reference):
            nonlocal count
            left,right,weight = np.broadcast_arrays(a+h,b+h,p)
            args = zip(left.flat,right.flat,weight.flat,strict=True)
            stream = (fn(int(x),int(y),int(q)) for x,y,q in args)
            actual = np.fromiter(stream,dtype=np.int64,count=weight.size).reshape(weight.shape)-h
            check(np.array_equal(actual,reference))
            count += actual.size
            return actual

        result = campaign(n,seed,native=native)
        check(count==G*n*25*2*10)
        if mode=="smoke":
            check(campaign(n,seed)==result)
        return dict(result=result,manifest=PIN,calls=count,cases=cases,refusals=refusals)
    finally:
        for fd in owned:
            os.close(fd)


if __name__=="__main__":
    print(json.dumps(measure(Path(sys.argv[1]),sys.argv[2]),sort_keys=True,allow_nan=False))
