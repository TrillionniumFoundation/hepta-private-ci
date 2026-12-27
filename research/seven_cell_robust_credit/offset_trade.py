"""Empirical mixture of complete laws at episode start. Never interpolate the CVaRs."""
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from fractions import Fraction as F
import gzip
from hashlib import sha256
import json
import multiprocessing
from pathlib import Path
import sys

from fresh_compare import GRID,metrics
from fresh_splice import COHORTS,LAWS,pin,wire
from strong_pair import BATCH,ORDER
from scale_audit import check

LABELS = ("base","keep","risk","base_risk")
DEN = 32
W = (0,2,4,6,8,9,10,16,32)


def cells():
    return [(Counter(),Counter()) for _ in LABELS]


def batch(job):
    orig,dest,i = job
    meta = json.loads((dest/f"report{i:04d}").read_bytes())
    old = gzip.decompress((orig/f"joint{i:04d}.gz").read_bytes())
    new = gzip.decompress((dest/f"output{i:04d}.gz").read_bytes())
    check(meta["batch"]==i and meta["after"]==pin(new) and meta["before"]==pin(old))
    b,c = json.loads(old),json.loads(new)
    check(len(b)==BATCH and len(c)==2*BATCH)
    out = {(j,t):cells() for j in COHORTS for t in LAWS}
    for m,arms in enumerate(c):
        prior = b[m//2][m%2]["laws"]
        for law in LAWS:
            rows = [prior[law][a] for a in ORDER]+[arms[a][law] for a in reversed(ORDER)]
            for group,sample in zip(out[COHORTS[m%2],law],rows,strict=True):
                for value,n,prob in sample:
                    count = F(prob)*GRID//1
                    group[0][F(value)] += count
                    group[1][n] += count
    return out


def mix(data,n,num):
    base,a,b,rb = data
    total = n*GRID*DEN
    def metric(u,v,w):
        def fill(l,r,atom):
            h = Counter({x:(DEN-w)*l[x]+w*r[x] for x in l.keys()|r.keys()})
            left = total-sum(h.values())
            check(0<=left<n*DEN*1000)
            h[atom] += left
            return h
        lower = [fill(l,r,x) for l,r,x in zip(u,v,(-3,7),strict=True)]
        upper = [fill(l,r,x) for l,r,x in zip(u,v,(1,1),strict=True)]
        tail = 0
        for x in sorted(lower[0]):
            tail += 20*lower[0][x]
            if tail>=total:
                break
        return metrics(*lower,total),metrics(*upper,total),round(-x*10**8)
    low,hi,eta = metric(a,b,num)
    def diff(c,d,w):
        p,q,_ = metric(c,d,w)
        left = [x-y for x,y in zip(low,q,strict=True)]
        right = [x-y for x,y in zip(hi,p,strict=True)]
        check(all(0<=r-l<F(1,10**12) for l,r in zip(left,right,strict=True)))
        return [v*10**14//1 for v in left]
    return dict(q=num,eta=eta,base=diff(base,base,0),matched=diff(base,rb,num))


def run(orig,dest,n):
    check(0<n<=512)
    result = {(j,t):cells() for j in (*COHORTS,"pooled") for t in LAWS}
    with ProcessPoolExecutor(max_workers=4,mp_context=multiprocessing.get_context("spawn")) as workers:
        for part in workers.map(batch,[(orig,dest,i) for i in range(n)]):
            for (split,t),group in part.items():
                for s in (split,"pooled"):
                    for target,src in zip(result[s,t],group,strict=True):
                        for x,y in zip(target,src,strict=True):
                            x.update(y)
    return dict(pairs=n*BATCH,den=DEN,units=10**14,eta_unit=10**8,
                groups={s+"/"+t:[mix(data,n*BATCH*(1+int(s=="pooled")),v) for v in W]
                        for (s,t),data in result.items()})


if __name__=="__main__":
    _,n,*args = sys.argv[1:]
    print(json.dumps(run(Path(args[-3]),Path(args[-1]),int(n)),sort_keys=True,indent=2))
