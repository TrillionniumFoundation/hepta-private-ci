"""Finite counterfactual shifts, direct simplex enumeration and native input boundaries."""
from collections import Counter
from hashlib import sha256
from itertools import combinations_with_replacement,product
from pathlib import Path
from random import Random
import json
import sys

from desk_fosd import HEAD,MAGIC,Native,OUT,PAIR,SCORES,check,encode,limit


def compositions(n,m):
    if m==1:
        yield (n,)
    else:
        for a in range(n+1):
            for rest in compositions(n-a,m-1):
                yield (a,*rest)


def exact(rows):
    # Integer units suffice for the extrema on a uniform TV ball.
    n = len(rows)
    results = [[True,10**9] for _ in range(n+1)]
    for weights in compositions(n,n):
        cost = sum(max(0,x-1) for x in weights)
        old,new = [],[]
        for w,(x,y) in zip(weights,rows,strict=True):
            old.extend([SCORES[x]]*w)
            new.extend([SCORES[y]]*w)
        passed = all(a<=b for a,b in zip(sorted(old),sorted(new),strict=True))
        gain = sum(new)-sum(old)
        for k in range(cost,n+1):
            results[k][0] &= passed
            results[k][1] = min(results[k][1],gain)
    return results


def small():
    for n in range(1,5):
        alphabet = range(8) if n<=2 else (0,5,7)
        yield from combinations_with_replacement(product(alphabet,repeat=2),n)


def corpus():
    full = encode({(x,y):1 for x in range(8) for y in range(8)},17)
    for j in range(len(full)):
        yield full[:j],40
    yield full,42
    yield full+b"x",40
    for n in (0,1,8,32,39):
        yield full,n
    for hdr in ((7,64,17,64),(MAGIC,64,65,64),(MAGIC,0,0,64),(MAGIC,64,17,65),
                (MAGIC,64,17,0),(MAGIC,65535,17,64)):
        yield HEAD.pack(*hdr)+full[8:],40
    for row in ((8,0,1),(0,255,1),(7,0,0),(7,0,65535),(0,7,1)):
        yield full[:-4]+PAIR.pack(*row),40
    yield HEAD.pack(MAGIC,2,0,2)+PAIR.pack(1,1,1)*2,40
    for pair in product(range(8),repeat=2):
        for k in (0,1,65534,65535):
            yield encode({pair:65535},k),40
    gen = Random(529119)
    for j in range(2048):
        rows = Counter()
        for _ in range(gen.randrange(1,65)):
            rows[gen.randrange(8),gen.randrange(8)]+=gen.randrange(1,1001)
        yield encode(rows,gen.randrange(sum(rows.values())+1)),40


def result(folder):
    engine = Native(folder)
    tests = Counter()
    digest = sha256()
    for data,n in corpus():
        status,v = engine.checked(data,n,23)
        tests[status]+=1
        digest.update(sha256(data).digest()+bytes([n,status])+v)
    support = Counter()
    decisions = Counter()
    for pairs in small():
        n = len(pairs)
        support[n]+=1
        c = Counter(pairs)
        last = -1
        for k,(cdf,delta) in enumerate(exact(pairs)):
            a,w,margin,base,worst = engine.judge(encode(c,k))
            check(bool(a)==(cdf and delta>0) and bool(w)==cdf and worst==delta+102*n,
                  "simplex")
            decisions[a,w]+=1
            if a:
                last=k
        check(limit(engine,c)==last,"admission radius")
    return dict(boundaries=dict(tests),digest=digest.hexdigest(),examples=dict(support),
                outcomes=sorted([list(t)+[v] for t,v in decisions.items()]))


if __name__=="__main__":
    print(json.dumps(result(Path(sys.argv[1])),sort_keys=True,separators=(",",":")))
