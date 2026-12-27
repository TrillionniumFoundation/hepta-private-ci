"""Integer lower bounds on paired log wealth, including all continuous CVaR thresholds."""
from collections import Counter
from fractions import Fraction as F
import gzip
from hashlib import sha256
import json
import os
from pathlib import Path
import sys

import numpy as np

from quarter_bare import mapped
from scale_audit import check

PIN = "c963ecbfbb1e117d03870bff9457c5f48bc2bedd22fc71807392ae86d8691b06"
G = 10**8
BIAS = 10*G
D = (11,25,25)
ETA = (118250000,111000000,117625000)
TOP = (152600000,205100000,205100000)
GROUP = ("iid","ood","pooled")
LAWS = ("learned","independent")
SIZES = (8192,32768,65536,131072)
BATCH = 256
LIMIT = 6*G


def lower(values):
    # The native image and vector path both use integer units of 10^-8.
    x = np.minimum(np.asarray(values,dtype=np.int64),G)
    check(x.min()>=-9*G//10)
    scale = 2*np.minimum(G,G+x)
    return x-(x*x+scale-1)//scale


def native(fn,x):
    v = min(G,int(x))
    check(-9*G//10<=v<=G)
    out = fn(G+v)
    check(BIAS-5*G<=out<=BIAS+G//2)
    return out-BIAS


def reduce_laws(base,child,i):
    # Every field is rounded in the direction adverse to improvement.
    def linear(law):
        check(sum(law.values())==1 and min(law.values())>0)
        check(all(-G<=-r*G<=TOP[i] and 1<=c<=7 for r,c in law))
        return (sum(r*p for (r,_),p in law.items()),sum(c*p for (_,c),p in law.items()))
    old,n0 = linear(base)
    new,n1 = linear(child)
    mass = Counter()
    for (r,c),p in base.items():
        mass[-r*G//1] += p*G//1
    hinges = []
    for t in (ETA[i],ETA[2]):
        h = sum(p*max(F(),-r*G-t)*G for (r,_),p in child.items())
        hinges.append(-(-h//1))
    return [(new-old)*G//1,(n0-n1)*G//1,hinges,sorted(mass.items())]


def summary(rows,i):
    grid = {-G,TOP[i]}
    for sample in rows:
        for obs in sample:
            grid.update(x for x,_ in obs[3])
    return sorted(grid)


def scores(rows,i,grid):
    # rows is a list of independent pairs. Each group uses one or two
    # entries per pair, always jointly, with one common t for pooled CVaR.
    width = 1+int(i==2)
    size = len(rows)
    positions = {t:j for j,t in enumerate(grid)}
    check(len(positions)==len(grid) and min(grid)==-G and max(grid)==TOP[i])
    check(grid==sorted(grid))
    values = np.asarray(grid,dtype=np.int64)
    freq = np.zeros((size,len(grid)),dtype=np.int64)
    delta = np.zeros((size,2),dtype=np.int64)
    extra = np.zeros(size,dtype=np.int64)
    for j,sample in enumerate(rows):
        check(len(sample)==width)
        for m,n,hist,points in sample:
            check(abs(m)<=4*G and abs(n)<=6*G)
            h = hist[int(i==2)]
            check(0<=h<=G*(TOP[i]-ETA[i]))
            delta[j,0] += m
            delta[j,1] += n
            extra[j] += h
            check(sum(p for _,p in points)<=G)
            for x,p in points:
                check(0<=p<=G)
                freq[j,positions[x]] += p
    # At integer knot j include losses >= j, the tie coefficient is zero.
    mass = np.cumsum(freq[:,::-1],axis=1)[:,::-1]
    moment = np.cumsum((freq*values)[:,::-1],axis=1)[:,::-1]
    hinge = moment-mass*values
    y = width*G*(values-ETA[i])+20*(hinge-extra[:,None])
    return np.concatenate((delta//np.array([5*width,8*width]),y//(G*D[i]*width)),axis=1)


def certificate(data,fn,chunk=BATCH):
    group = {}
    total = 0
    for i,split in enumerate(GROUP):
        rows = data if i==2 else [sample[i:i+1] for sample in data]
        grid = summary(rows,i)
        values = np.zeros(len(grid)+2,dtype=np.int64)
        for start in range(0,len(data),chunk):
            v = scores(rows[start:start+chunk],i,grid)
            values += lower(v).sum(axis=0)
        j = int(np.argmin(values[2:]))
        checks = [0,0,0]
        for start in range(0,len(data),chunk):
            v = scores(rows[start:start+chunk],i,grid)
            for k,col in enumerate((0,1,2+j)):
                raw = v[:,col]
                got = [native(fn,x) for x in raw]
                check(np.array_equal(got,lower(raw)))
                checks[k] += sum(got)
                total += len(raw)
        check(checks==[int(values[index]) for index in (0,1,2+j)])
        group[split] = dict(knots=len(grid),worst_parent=grid[j],child=ETA[i],
                            log_lower=checks,passed=min(checks)>=LIMIT,
                            vector_sha=sha256(values.astype("<i8").tobytes()).hexdigest())
    return dict(groups=group,pairs=len(data),native_calls=total,
                passed=all(s["passed"] for s in group.values()))


def block(folder,i):
    raw = gzip.decompress((folder/f"subset{i:04d}.gz").read_bytes())
    value = json.loads(raw)
    check(value["batch"]==i and len(value["rows"])==BATCH)
    return value


def read(folder,limit,fn):
    check(limit in SIZES and limit%BATCH==0)
    records = {}
    for law in LAWS:
        rows = []
        for i in range(limit//BATCH):
            subset = block(folder,i)
            rows.extend(v[law] for v in subset["rows"])
        check(len(rows)==limit)
        records[law] = certificate(rows,fn)
    return records


if __name__=="__main__":
    handles = []
    try:
        image = Path(sys.argv[1])
        fn = mapped(image,PIN,"pairlog",handles)["log_lower"]
        print(json.dumps(read(Path(sys.argv[2]),int(sys.argv[3]),fn),indent=2,sort_keys=True))
    finally:
        while handles:
            os.close(handles.pop())
