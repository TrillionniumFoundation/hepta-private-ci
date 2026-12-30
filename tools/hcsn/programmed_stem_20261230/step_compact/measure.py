"""Matched Python CPU timing for exact offsets. No input parsing, hashing or I/O inside timing."""
from statistics import median
from time import perf_counter_ns
from itertools import product
import sys,random,json
from model import N,Field,Packed,Static,direct,need
from forest import Forest


def histories():
    rng=random.Random(94203)
    cases=[]
    for run in range(24):
        perm=list(range(N))
        rng.shuffle(perm)
        e=[]
        for k in range(1,N):
            j=k-1 if run%2==0 else rng.randrange(k)
            e.append((perm[k],perm[j],rng.randrange(-1,2),rng.randrange(-1,2)))
        if run%4>=2:rng.shuffle(e)
        q=list(product(range(N),repeat=2))
        rng.shuffle(q)
        cases.append((e,q))
    return cases


def run(cls,cases,count):
    out=[]
    for edges,queries in cases:
        if cls in (Packed,Forest,Field):engine=cls()
        if count:
            if cls==Static:engine=Static(edges)
            elif cls!=direct:
                for e in edges:engine.add(e)
            for q in queries[:count]:
                out.append(direct(edges,q) if cls==direct else engine.offset(*q))
        else:
            for n,e in enumerate(edges):
                q=queries[n]
                if cls==direct:out.append(direct(edges[:n+1],q))
                else:
                    if cls==Static:engine=Static(edges[:n+1])
                    else:engine.add(e)
                    out.append(engine.offset(*q))
    return out


def main():
    panels=histories()
    methods=[Field,Packed,Forest,Static,direct]
    out={}
    for count in (0,1,8,64,676):
        expected=run(Static,panels,count)
        for m in methods:need(run(m,panels,count)==expected)
        record={m.__name__:[] for m in methods}
        for n in range(5):
            for method in methods[n:]+methods[:n]:
                t=perf_counter_ns()
                ans=run(method,panels,count)
                elapsed=perf_counter_ns()-t
                need(ans==expected)
                record[method.__name__].append(elapsed)
        out['stream' if count==0 else str(count)]=dict(times_ns=record,
            us_per_story={k:round(median(v)/len(panels)/1000.,2) for k,v in record.items()})
    return dict(python=sys.version.split()[0],seed=94203,panels=len(panels),result=out)


if __name__=='__main__':print(json.dumps(main(),sort_keys=True,indent=1))
