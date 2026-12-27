"""Independent integer projection and sharpness checks against the compiled HIA guard."""
from collections import Counter
from hashlib import sha256
from itertools import product
import json
from math import isqrt
from pathlib import Path
import random
import sys

from artifact_set import sealed_load

Q=1<<32
MAX=Q*Q-1
HERE=Path(__file__).resolve().parent


def check(x):
    if not x:
        raise ValueError("proper loss guard failed")


def load(native):
    pin=(HERE/"sampleguard.json").read_bytes()
    check(sha256(pin).hexdigest()=="ff1133f857edb5d48f9ad2f318c9fe01c8578ac2c7991fe126bd799712f251ec")
    check((native/"manifest.json").read_bytes()==pin)
    item=json.loads(pin)["artifacts"]["sampleguard"]
    check(sha256((HERE/item["source"]).read_bytes()).hexdigest()==item["source_sha256"])
    keep=[]
    op=sealed_load(native/"sampleguard.so",item,keep,{"sampleguard":3})["sampleguard"]
    return keep,op


def project(p,t,c):
    if not (0<=p<=Q and 0<t<Q and 0<=c<=MAX):
        return MAX
    if p<=t:
        return min(t,isqrt(p*p+c))
    return max(t,Q-isqrt((Q-p)**2+c))


def damage(p,x):
    return max((x-y)**2-(p-y)**2 for y in (0,Q))


def run(native):
    keep,op=load(native)
    counts=Counter()
    stream=sha256()
    def test(p,t,c):
        x=op(p,t,c)
        check(x==project(p,t,c))
        stream.update(x.to_bytes(8,"little"))
        if x==MAX:
            counts["invalid"]+=1
            return
        check(min(p,t)<=x<=max(p,t) and damage(p,x)<=c)
        if t!=x:
            check(damage(p,x+(1 if t>x else -1))>c)
        counts["target" if t==x else "held" if p==x else "moved"]+=1
    edge=(0,1,2,Q//4,Q//2,Q*3//4,Q-2,Q-1,Q,Q+1,MAX)
    for args in product(edge,edge,edge+(MAX-1,Q*Q//16)):
        test(*args)
    rng=random.Random(9123)
    for _ in range(20000):
        p=rng.randrange(Q+1)
        t=rng.randrange(1,Q)
        q=rng.randrange(min(p,t),max(p,t)+1)
        c=damage(p,q)
        for budget in (max(0,c-1),c,c+1,rng.randrange(MAX+1),Q*Q//16):
            test(p,t,budget)
    for i in range(257):
        for a,b in product((0,1),repeat=2):
            test(i*(Q//256),(1+a+b)*(Q//4),Q*Q//16)
    # No independent observation assumption is used in this exhaustive small-grid check.
    exhaustive=0
    for p,t,c in product(range(17),range(1,16),range(257)):
        unit=Q//16
        level=c*unit**2
        if level>MAX:
            level=MAX
        best=min((d for d in range(17) if damage(p*unit,d*unit)<=level),key=lambda d:abs(t-d))
        check(project(p*unit,t*unit,level)==op(p*unit,t*unit,level))
        actual=op(p*unit,t*unit,level)
        coarse=actual//unit if p<=t else (actual+unit-1)//unit
        check(coarse==best)
        exhaustive+=1
    return dict(counts=counts,ordered=stream.hexdigest(),sweep=exhaustive,
                calls=sum(counts.values())+2*exhaustive)


if __name__=="__main__":
    print(json.dumps(run(Path(sys.argv[1])),sort_keys=True,separators=(",",":")))
