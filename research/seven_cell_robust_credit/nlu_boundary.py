"""Compare the native guard to set inclusion; verify the inclusive threshold search by full enumeration."""
from collections import Counter
from itertools import product
import json
import os
from pathlib import Path
from random import Random
import sys

from nlu_score import guard,sweep,ONE
from nlu_source import HERE,check,digest
from quarter_bare import mapped

LIMIT=(1<<62)-1
LOCK="7637bacf0671b8e53caeb9835d87172768e7a03bb47ffb7493339eae23f2e74a"


def verify(fn):
    rng=Random(73685)
    counts=Counter()
    edges=[0,1,2,3,7,1<<31,(1<<32)-1,1<<39,1<<47,1<<60,1<<61,LIMIT-1,LIMIT,LIMIT+1,1<<63,(1<<64)-1]
    def run(a,b,s):
        if max(a,b,s)>LIMIT:
            expected=(1<<64)-1
            counts["refusal"]+=1
        else:
            ok=(a.bit_count()<2 or a==b) and not (b&s&~a)
            counts["allow" if ok else "deny"]+=1
            expected=int(ok)+2*int(b.bit_count()>1)
        check(fn(a,b,s)==expected,"native protection")
    for args in product(edges,repeat=3):
        run(*args)
    for _ in range(50000):
        a,b,s=[rng.getrandbits(62) for _ in range(3)]
        j=1<<rng.randrange(62)
        run(a,b,s)
        run(a,a,s)
        run(j,b,j)
        run(0,b,s)
        run(0,b,j)
    alphabet="abcde"
    for _ in range(1200):
        batch=[]
        for i in range(rng.randint(1,16)):
            p={k:rng.choice([0,0,3,3,ONE//2,ONE//2+1,ONE]) for k in alphabet}
            old={k for k,v in p.items() if v*2>=ONE}
            y={k for k in alphabet if rng.randrange(3)==0}
            batch.append((old,y,p))
        for protected in (True,False):
            calculated=sweep(batch,"a",protected)
            def key(t):
                n=size=0
                for x,y,p in batch:
                    act={k for k,v in p.items() if v>=t}
                    if protected and (len(x)>1 or "a" in act-x):
                        act=x
                    n+=int(act==y)
                    size+=len(act)
                return n,-size,t
            # Every boundary, both sides, the endpoints, and a point strictly inside a long gap.
            ref=max(map(key,[0,1,2,3,4,5,ONE//2-1,ONE//2,ONE//2+1,ONE//2+2,ONE-1,ONE,ONE+1]))
            check((calculated["correct"],-calculated["emitted"],calculated["threshold"])==ref,"full search")
            counts["sweeps"]+=1
    return dict(code=digest(Path(__file__)),scoring=digest(HERE/"nlu_score.py"),gate=LOCK,counts=counts)


if __name__=="__main__":
    owned=[]
    try:
        print(json.dumps(verify(mapped(Path(sys.argv[1]),LOCK,"nlu",owned)["nlu_allowed"]),sort_keys=True,indent=2))
    finally:
        for fd in owned:
            os.close(fd)
