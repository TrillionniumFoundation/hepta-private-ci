"""One HIA leaf plus deterministic residual allocation on the host."""
from hashlib import sha256
import json
from pathlib import Path
from random import Random
import sys

from lineage_arithmetic import sealed_load
from lineage_source import check,digest,wire
from reg67_pool import W,BAD,CAP

ROOT=Path(__file__).resolve().parent
PIN="2c6b23ee59a9115301380b76245a4f7d8a91040292f3e580a97778d13fd08b45"


def leaf(folder):
    raw=(folder/"manifest.json").read_bytes()
    check(sha256(raw).hexdigest()==PIN and raw==(ROOT/"reg70_native.json").read_bytes())
    record=json.loads(raw)["artifacts"]["poolshare"]
    check(sha256((ROOT/record["source"]).read_bytes()).hexdigest()==record["source_sha256"])
    handles=[]
    fn=sealed_load(folder/"poolshare.so",record,handles,{"poolshare":2})["poolshare"]
    return handles,fn


def share(fn,weights):
    check(len(weights)==16 and all(type(w) is int and w>0 for w in weights))
    total=sum(weights)
    check(total<CAP)
    parts=[divmod(fn(total,w),CAP) for w in weights]
    check(all(0<=r<total and (a-W//32)*total+r==(W//2)*w
              for (a,r),w in zip(parts,weights,strict=True)))
    q=[a for a,r in parts]
    left=W-sum(q)
    check(0<=left<16)
    for i in sorted(range(16),key=lambda i:(-parts[i][1],i))[:left]:
        q[i]+=1
    check(min(q)>=W//32 and sum(q)==W)
    return tuple(q)


def test(native):
    from reg69_init import initialize
    handles,f=leaf(native)
    check(handles)
    bad=[(0,0),(0,1),(1,0),(1,2),(CAP,1),(CAP,CAP),(BAD,BAD),(CAP-1,BAD)]
    for a,b in bad:
        check(f(a,b)==BAD)
    count=0
    for n in [*range(1,513),W-1,W,W+1,CAP-1]:
        for w in (range(1,n+1) if n<=512 else [1,2,n//2,n-1,n]):
            q,r=divmod(f(n,w),CAP)
            check((q-W//32,r)==divmod((W//2)*w,n))
            count+=1
    rnd=Random(70116)
    cases=[[1]*16,[W//16]*16,[CAP-16]+[1]*15,[1]*15+[CAP-16]]
    cases.extend([[u]*15+[v] for u in range(1,17) for v in range(1,33)])
    cases.extend([[rnd.randrange(1,CAP//16) for _ in range(16)] for _ in range(4096)])
    results=[]
    for v in cases:
        out=share(f,v)
        check(out==initialize(v,8))
        results.append(out)
    refused=0
    for v in [[1]*15,[True]*16,[0]*16,[1]*15+[0],[CAP//16]*16,[1.0]*16]:
        try:
            share(f,v)
        except ValueError:
            refused+=1
    check(refused==6)
    return dict(valid=count,invalid=len(bad),priors=len(cases),
                rejected=refused,sha256=digest(results))


if __name__=="__main__":
    sys.stdout.buffer.write(wire(test(Path(sys.argv[1]))))
