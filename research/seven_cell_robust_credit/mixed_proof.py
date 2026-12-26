"""Verify the compiled predicate on all live domains and cover large changes by structured boundaries."""
from collections import Counter
import json
import os
from pathlib import Path
import sys
from quarter_bare import mapped
from sense_prepare import HERE,check,digest

LOCK="a9b13f7979ce0938f2127001fc792b200f541c2875652518417e649ec29b4344"


def validate(gate,domain):
    record=HERE/("mixed_"+domain+"_a.json")
    labels=json.loads(record.read_bytes())["model"]["vocabulary"]
    n=len(labels)
    sensitive=sum(2**i for i,w in enumerate(labels) if w=="BookRestaurant")
    total=1<<n
    singles=[0]+[1<<i for i in range(n)]
    full=total-1
    groups=Counter()
    calls=0
    accepted=0
    for old in range(total):
        # Every admissible pair is evaluated explicitly. For large old sets,
        # changing any single bit, the entire complement or taking 0 or full
        # also challenges the equality check. All 7-bit pairs are covered.
        if n==7 or old in singles:
            proposed=range(total)
        else:
            proposed=sorted({old,0,full,full-old}|{old^mask for mask in singles})
        for y in proposed:
            result=gate(old,y,sensitive)
            required=(old.bit_count()<2 or y==old) and not (y & sensitive & ~old)
            if result!=int(required)+2*(y.bit_count()>1):
                raise ValueError("compiled predicate disagrees with set semantics")
            calls+=1
            accepted+=int(required)
            groups[result]+=1
    k=sensitive.bit_count()
    possible=(total-n-1)+(n+1-k)*(1<<(n-k))+2*k*(1<<(n-k))
    check(possible==accepted,"analytical total")
    return dict(source=digest(record),width=n,sensitive=sensitive,pairs=total*total,
                tested=calls,legal=accepted,rejected=calls-accepted,status=dict(groups))


def main(lib):
    owned=[]
    try:
        gate=mapped(lib,LOCK,"mixed",owned)["set_wide"]
        results={d:validate(gate,d) for d in ("MixATIS","MixSNIPS")}
        faults=0
        for k in range(3):
            for invalid in [1<<17,1<<32,1<<63,(1<<64)-1]:
                args=[0,3,1]
                args[k]=invalid
                check(gate(*args)==(1<<64)-1,"outside 17 bits")
                faults+=1
        return dict(code=digest(Path(__file__)),manifest=LOCK,rejected_bad_inputs=faults,results=results)
    finally:
        for fd in owned:
            os.close(fd)


if __name__=="__main__":
    print(json.dumps(main(Path(sys.argv[1])),sort_keys=True,indent=2))
