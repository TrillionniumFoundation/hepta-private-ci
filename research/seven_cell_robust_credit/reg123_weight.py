"""Rank distance with an independent integer reference and an optional sealed HIA implementation."""
from hashlib import sha256
from itertools import product
from pathlib import Path
import json,os,sys
from lineage_arithmetic import sealed_load
from lineage_source import check,wire

PIN="658e90864eaa5e901d678a2abe1f82ed07d9aec05c14e8c601eb8bd9e5fc3c99"
BAD=(1<<64)-1


def reference(a,b,c,d,k):
    check(0<=min(a,b,c,d) and max(a,b,c,d)<=64 and 0<=k<=3)
    dist=abs(a-c)+abs(b-d)+(0,8,24,32)[k]
    weight=8+max(0,65-dist)**2
    return weight,dist


def native(folder):
    doc=(folder/"manifest.json").read_bytes()
    check(sha256(doc).hexdigest()==PIN and doc==Path("reg123_native.json").read_bytes())
    item=json.loads(doc)["artifacts"]["rankweight"]
    check(item["source_sha256"]==sha256(Path("rankweight.hepta").read_bytes()).hexdigest())
    owned=[]
    fn=sealed_load(folder/"rankweight.so",item,owned,{"rankweight":5})["rankweight"]
    return owned,fn


def evaluate(fn,a,b,c,d,k):
    expected=reference(a,b,c,d,k)
    if fn is None:
        return expected
    code=fn(a,b,c,d,k)
    check(code!=BAD)
    result=divmod(code,256)
    check(result==expected)
    return result


def test(fn):
    accepted=0
    distances=set()
    weights=set()
    attestation=sha256()
    for x,y,k in product(range(-64,65),range(-64,65),range(4)):
        a,c=max(0,x),max(0,-x)
        b,d=max(0,y),max(0,-y)
        w,dist=evaluate(fn,a,b,c,d,k)
        check(evaluate(fn,64-c,64-d,64-a,64-b,k)==(w,dist))
        accepted+=2
        distances.add(dist)
        weights.add(w)
        attestation.update(wire([x,y,k,w,dist]))
    check(distances==set(range(161)) and weights=={8+t*t for t in range(66)})
    refused=0
    for i in range(5):
        for v in ((4,5,64,65,2**32,2**63,BAD) if i==4 else (65,66,2**32,2**63,BAD)):
            for other in ([0,0,0,0,0],[64,64,64,64,3]):
                args=other.copy()
                args[i]=v
                check(fn(*args)==BAD)
                refused+=1
    return dict(legal=accepted,invalid=refused,distances=len(distances),weights=len(weights),
                digest=attestation.hexdigest())


if __name__=="__main__":
    owned,fn=native(Path(sys.argv[1]))
    try:
        sys.stdout.buffer.write(wire(test(fn)))
    finally:
        for fd in owned:
            os.close(fd)
