"""Exact branch exposure after removing the old order and all reverse duplicates."""
from collections import Counter
from fractions import Fraction as F
from hashlib import sha256
from pathlib import Path
from math import comb,factorial as fact
from time import perf_counter_ns,process_time_ns
import json
import resource
import sys

from .native import inventory
from .orders import FRESH
from .routes import HERE,CASES,encode,valid


def ready(triple):
    return min(triple)>=24


def bounded_prefixes(lengths):
    """Ordered prefixes whose first ready point uses at most 117 opportunities."""
    totals=list(map(sum,lengths))
    valid(all(size>0 for size in totals))
    limit=max(k for k in range(len(totals)+1) if sum(sorted(totals)[:k])<=117)
    valid(2*limit<=len(lengths))
    patterns=Counter()
    def grow(taken,counts):
        if ready(counts):
            patterns[taken]+=1
            return
        for i,row in enumerate(lengths):
            bit=1<<i
            if taken&bit or sum(counts)+totals[i]>117:
                continue
            grow(taken|bit,tuple(a+b for a,b in zip(counts,row)))
    grow(0,(0,0,0))
    return patterns


def classes(lengths,mode):
    """Count classes with zero, one, two left orientations before exclusions."""
    n=len(lengths)
    if mode=="count":
        patterns=bounded_prefixes(lengths)
        # Count right, then right in both orientations.
        right=sum(m*fact(n-mask.bit_count()) for mask,m in patterns.items())
        both=sum(a*b*fact(n-(j|k).bit_count()) for j,a in patterns.items()
                 for k,b in patterns.items() if not j&k)
    else:
        valid(mode in ("short","long") and n>=2)
        q=sum(ready(v)==(mode=="long") for v in lengths)
        right=q*fact(n-1)
        both=q*(q-1)*fact(n-2)
    valid(0<=both<=right<=fact(n) and both%2==0)
    answer=(both//2,right-both,(fact(n)-2*right+both)//2)
    valid(min(answer)>=0 and sum(answer)==fact(n)//2)
    return answer


def is_left(sequence,mode):
    x=y=z=0
    for k,(a,b,c) in enumerate(sequence,1):
        x,y,z=x+a,y+b,z+c
        if ready((x,y,z)):
            return {"count":x+y+z>117,"short":k==1,"long":k>1}[mode]
    raise ValueError("no active turn")


def weights(classes,draws):
    """Exact common-denominator coefficient vector for K left outcomes."""
    a,b,c=classes
    n=a+b+c
    valid(1<=draws<=n and min(classes)>=0)
    choose=[[comb(v,j) for j in range(draws+1)] for v in classes]
    mass=[0]*(draws+1)
    for split in range(draws+1):
        ways=choose[1][split]<<(draws-split)
        toss=[comb(split,i) for i in range(split+1)]
        for agree in range(draws-split+1):
            value=ways*choose[2][agree]*choose[0][draws-split-agree]
            for j,count in enumerate(toss):
                mass[agree+j]+=count*value
    total=comb(n,draws)<<draws
    valid(sum(mass)==total)
    # Marginal and two-draw factorial moments under sampling without replacement.
    valid(sum(i*w for i,w in enumerate(mass))*2*n==total*draws*(b+2*c))
    expected=draws*(draws-1)*((b+2*c)**2-b-4*c)
    valid(sum(i*(i-1)*w for i,w in enumerate(mass))*4*n*(n-1)==total*expected)
    return total,mass


def describe(lengths,mode,law):
    n=len(lengths)
    a,b,c=classes(lengths,mode)
    full=F(b+2*c,fact(n))
    valid(full==F(law["left"]))
    removed=is_left(lengths,mode)+is_left(lengths[::-1],mode)
    valid(removed==1)
    retained=(a,b-1,c)
    total,mass=weights(retained,FRESH)
    mean=F(sum(i*m for i,m in enumerate(mass)),total)
    var=F(sum(i*i*m for i,m in enumerate(mass)),total)-mean*mean
    def percentile(t):
        running=0
        for i,m in enumerate(mass):
            running+=m
            if running*40>=total*t:
                return i
        raise ValueError("quantile")
    # Report outward intervals on a 1e-12 grid. The exact integers are reproducible.
    def scaled(m):
        return [m*10**12//total,-(-m*10**12//total)]
    return dict(classes=list(map(str,retained)),full_left=str(full),left=str(mean/FRESH),
                mean=str(mean),variance=str(var),quantiles=[percentile(i) for i in (1,20,39)],
                vector_sha256=sha256(encode([total,mass])).hexdigest(),
                profile_1e12=list(map(scaled,mass)),
                exclusion_tv_bound=str(F(FRESH*(FRESH+1),fact(n))))


def run(repo):
    law=json.loads((HERE/"cold_law.json").read_bytes())["laws"]
    out={}
    for topic,blocks in inventory(repo).items():
        sizes=[tuple(sum(t==i for _,t,_,_ in batch) for i in range(3)) for batch in blocks]
        (mode,)={v[5] for v in CASES.values() if v[0]==topic}
        out[topic]=describe(sizes,mode,law[topic])
    return out


if __name__=="__main__":
    start,cpu=perf_counter_ns(),process_time_ns()
    data=run(Path(sys.argv[1]))
    sys.stdout.buffer.write(encode(dict(exposure=data,cpu_ns=process_time_ns()-cpu,
                                       wall_ns=perf_counter_ns()-start,
                                       peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)))
