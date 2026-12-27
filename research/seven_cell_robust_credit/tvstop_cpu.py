"""Evaluate robustness by summing gain levels. Tables use the deployed HIA instructions."""
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
import sys

import numpy as np

from scale_audit import check
from tvstop import Guard


def test(api,k,n):
    p = np.array([x for x in product(range(n+1),repeat=k) if sum(x)==n],dtype=np.int16)
    pay = np.array(list(product(range(3),repeat=2*k)),dtype=np.int16)
    b,c = pay[:,:k],pay[:,k:]
    # The crossing check depends only on the two group masses and whether a down path exists.
    truth = np.zeros((n+1,n+1,n+1,2),dtype=np.uint8)
    cap = np.zeros((n+1,n+1),dtype=np.int16)
    stop = np.zeros((2,2*n+1,4*n+1),dtype=np.uint8)
    for r in range(n+1):
        for u in range(n+1):
            cap[r,u] = api.invoke("debit",min(u,r),1,0)
            for d in range(n+1-u):
                for a in range(int(d>0),2):
                    result = api.invoke("crossing",u,d,a,r,n)
                    check(result==int(not a or u-d>=2*r))
                    truth[r,u,d,a] = result
    for ok,credit,cost in product(range(2),range(2*n+1),range(4*n+1)):
        result = api.invoke("stop_if",3,0,ok,credit,cost)
        check(result==(0 if ok and credit>cost else 3))
        stop[ok,credit,cost] = int(result==0)
    passed = []
    h = sha256()
    for r in range(n+1):
        count = 0
        for j in range(0,len(pay),1536):
            x,y = b[j:j+1536],c[j:j+1536]
            def total(mask):
                return mask.astype(np.int16)@p.T
            ok = np.ones((len(x),len(p)),dtype=np.uint8)
            for t in (0,1):
                lo = (y<=t)&(t<x)
                ok &= truth[r,total((x<=t)&(t<y)),total(lo),np.any(lo,axis=1).astype(int)[:,None]]
            g = y-x
            raw = g@p.T
            offset = g.min(axis=1)[:,None]
            cost = np.zeros_like(raw)
            free = offset*n
            for a in (-1,0,1,2):
                mass = total(g>=a)
                cost += cap[r,mass]*(offset<a)
                free = free+np.maximum(mass-r,0)*(offset<a)
            check(np.array_equal(free,raw-cost))
            cho = stop[ok,np.maximum(raw,0),cost]
            check(np.array_equal(cho,(free>0)&(ok==1)))
            count += int(cho.sum())
            h.update(np.stack([free+32,ok],-1).astype(np.uint8).tobytes())
        passed.append(count)
    return dict(k=k,n=n,atoms=len(p),payouts=len(pay),cases=(n+1)*len(pay)*len(p),
                shape=[n+1,len(pay),len(p),2],passed=passed,digest=h.hexdigest())


if __name__=="__main__":
    api = Guard(Path(sys.argv[1]))
    try:
        batches = [test(api,*args) for args in ((3,5),(4,8),(5,5))]
        print(json.dumps(dict(results=batches,table_calls=api.calls),indent=2,sort_keys=True))
    finally:
        api.close()
