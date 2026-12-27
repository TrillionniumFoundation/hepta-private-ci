"""Cross-check the V8 HIA invariant predicate, including an exact counterexample."""
from collections import Counter
from fractions import Fraction as F
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
import random
import sys

from artifact_set import sealed_load
from renewal_exact import Q,ZMAX,check,slack
from renewal_review import calls,run as review,wire

HERE=Path(__file__).resolve().parent
CAP=Q*122//125


def reference(db,g,rb,da,ra):
    if not (max(db+g,da)<=CAP and max(db+g+rb,da+ra)<=Q):
        return 1
    u,v=slack(db,g,da)
    return 2*int(u<0)+4*int(v<0)


def counterexample(op):
    b=Q-937
    m=CAP-2
    args=(m,0,Q-m-22,0,Q)
    part=F(255,256)
    p,g,r=m+part,part,Q-m-22+part
    check(p+g+r<=Q and p+g<=Q*F(122,125))
    check(args==tuple(map(int,(p,g,r,0,Q))) and op(*args)==reference(*args)==4)
    check((m*b+Q//2)//Q+args[2]==b)
    kick=p*b/Q+g+r-b
    limit=kick/(1-p/Q)
    def error(t):
        return limit*(1-(p/Q)**t)
    check(0<kick and error(63)<ZMAX<error(64)<limit<F(875,6))
    return dict(floor=args,constant_word=b,partial=str(part),kick=str(kick),limit=str(limit),
                before=float(error(63)),after=float(error(64)),first=64)


def go(native,where,job):
    info=review(where,job)
    pin=(HERE/"renewalcert.json").read_bytes()
    check(sha256(pin).hexdigest()=="c11ec8d4eb3ddcad40fb1c3b0029199354d971fd744afdbac062563aad6c3b23")
    check(pin==(native/"manifest.json").read_bytes())
    spec=json.loads(pin)["artifacts"]["renewalcert"]
    check(sha256((HERE/spec["source"]).read_bytes()).hexdigest()==spec["source_sha256"])
    keep=[]
    op=sealed_load(native/"renewalcert.so",spec,keep,{"renewalcert":5})["renewalcert"]
    actual=Counter()
    folder=where/"receipts/durable"
    rec=json.loads((folder/"QUALIFICATION.json").read_bytes())
    records=calls(folder/"NATIVE_RETURNS.jsonl",rec,job)
    for (left,_),(right,_) in zip(records,records):
        args=left["arguments"][2:]+right["arguments"][1:]
        code=op(*args)
        check(code==reference(*args))
        actual[code]+=1
    check(sum(actual.values())==info["steps"] and bool(info["inside"])==(actual[0]==info["steps"]))
    counts=Counter()
    def test(args):
        got=op(*args)
        check(got==reference(*args))
        counts[got]+=1
    box=(0,1,Q//2,CAP-1,CAP,CAP+1,Q-1,Q,Q+1,(1<<64)-1)
    for args in product(box,repeat=5):
        test(args)
    rng=random.Random(20261227)
    edge=Q-Q*395//16000
    for i in range(10000):
        row=rng.randrange(CAP+1) if i%2 else CAP-rng.randrange(4096)
        g=rng.randrange(row+1)
        da=rng.randrange(CAP+1) if i%3 else edge+rng.randrange(-2,3)
        test((row-g,g,rng.randrange(Q-row+1),da,rng.randrange(Q-da+1)))
    check(set(counts)=={0,1,2,4,6})
    return dict(samples=counts,archived=actual,call_content=info["call_content"],
                counterexample=counterexample(op))


if __name__=="__main__":
    sys.stdout.buffer.write(wire(go(Path(sys.argv[1]),Path(sys.argv[2]),sys.argv[3])))
