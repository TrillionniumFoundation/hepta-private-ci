"""Independent integer references for the five added role kernels."""
from collections import Counter
from itertools import combinations_with_replacement
from pathlib import Path
import json
import random
import sys

from live_roles import Roles, RADIX, ensure
from writers import SCALE, SHIFT


def check(lib):
    r=Roles(lib)
    for labels in combinations_with_replacement(range(10),7):
        a=Counter(labels)
        packed=sum(d << (4*i) for i,d in enumerate(labels))
        output=r.call("PERC",packed)
        expected=(max(a.values())<<30)+sum(a[j]<<(3*j) for j in range(10))
        ensure(output==expected,"histogram")
        for k in range(10):
            ref=sum((a[j]-7*int(k==j))**2 for j in range(10))
            ensure(r.call("VERIFY",output,k)==ref,"loss")
    rng=random.Random(65786)
    for _ in range(25000):
        labels=rng.choices(range(10),k=7)
        code=sum(d << (4*i) for i,d in enumerate(labels))
        a=Counter(labels)
        expected=(max(a.values())<<30)+sum(a[j]<<(3*j) for j in range(10))
        ensure(r.call("PERC",code)==expected,"order")
    for n in range(4097):
        for total in {0,n*196,n*392,rng.randint(0,n*392)}:
            state=n*RADIX+total
            pred=r.call("PRED",state)
            ensure(0<=pred<=2*SHIFT,"prediction range")
            if n==0:
                ensure(pred==SHIFT,"empty")
            else:
                def score(x):
                    return abs(n*(x-SHIFT)-SCALE*(total-196*n)),abs(x-SHIFT)
                ensure(score(pred)<min(score(pred-1),score(pred+1)),"round ties")
            for x in [0,196,392]:
                step=r.call("MEM",state,x)
                want=state+RADIX+x if n<4096 else 1<<34
                ensure(step==want,"memory")
    for n in range(4096):
        for p in {0,n,n//2}:
            for gate in (4,59,61):
                word=n*8192+p
                done=r.call("ACT",word,n,gate)
                ensure(done==(n+1)*8192+p+int(gate!=4),"cursor")
                ensure(r.call("ACT",done,n,gate)==1<<26,"duplicate")
    invalid=0
    for key,bad,inputs in (
            ("PERC",1<<33,[(15<<(4*i),) for i in range(7)]+[(1<<28,),(2**64-1,)]),
            ("VERIFY",99,[(0,0),(7+(6<<30),0),(7+(7<<30),10),((1<<33)+7,5),(2**64-1,2**64-1)]),
            ("MEM",1<<34,[(1,0),(RADIX+393,0),(0,393),(2**64-1,2**64-1)]),
            ("PRED",2*SHIFT+1,[(1,),(RADIX+393,),(4097*RADIX,),(2**64-1,)]),
            ("ACT",1<<26,[(0,0,0),(0,0,62),(0,1,59),(2,0,4),(4096*8192,4096,4),(2**64-1,1,59)])):
        for args in inputs:
            ensure(r.call(key,*args)==bad,("bad accepted",key,args))
            invalid+=1
    return {"calls":dict(r.counts),"total":sum(r.counts.values()),"invalid_inputs_in_total":invalid,
            "vote_multisets":11440,"mismatches":0}


if __name__=="__main__":
    print(json.dumps(check(Path(sys.argv[1])),indent=2,sort_keys=True))
