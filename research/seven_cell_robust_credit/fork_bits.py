"""Exhaust the bounded ABI and execute the two-bit read on the frozen panel."""
from itertools import product
import json
from pathlib import Path
import sys

import numpy as np
from artifact_set import sealed_load
from fork_panel import A,B,BLOCKS,check,generate,label,panel,sha

ROOT=Path(__file__).resolve().parent
BAD=(1<<64)-1


def run(native):
    pinned=(ROOT/"fork_bits.json").read_bytes()
    check(pinned==(native/"manifest.json").read_bytes())
    item=json.loads(pinned)["artifacts"]["fork_bits"]
    check(sha((ROOT/item["source"]).read_bytes())==item["source_sha256"])
    keep=[]
    fn=sealed_load(native/"fork_bits.so",item,keep,{"fork_bits":3})["fork_bits"]
    counts=[0,0]
    for s,op,x in product((0,1,2,3,4,5,BAD),repeat=3):
        expected=BAD
        if s<4 and x<2:
            if op==0 and s==0:
                expected=x
            if op==1 and s<2:
                expected=s+2*x
            if op==2:
                expected=s
            if op==3:
                expected=(s//(2**x))%2
        check(fn(s,op,x)==expected)
        counts[int(expected==BAD)]+=1
    pins=json.loads((ROOT/"fork_lock.json").read_bytes())
    check(panel()==pins["panel"])
    answers=[]
    for record in pins["panel"]["cases"]:
        x=generate(record["seed"],record["delay"])
        output=[]
        for episode in x.reshape(-1,*x.shape[-2:]):
            state=0
            for i,row in enumerate(episode):
                if i==0:
                    check(row[5]==-.75 and abs(row[4])==.75)
                if i==1:
                    check(row[5]==.75 and abs(row[4])==.75)
                if i==len(episode)-1:
                    check(row[4]==0 and abs(row[5])==.75)
                    state=fn(state,3,int(row[5]>0))
                else:
                    state=fn(state,min(i,2),int(row[4]>0))
                check(state!=BAD)
            check(state in (0,1))
            output.append(state*2-1)
        a=np.asarray(output,dtype=np.int8).reshape(BLOCKS,2,4)
        check(np.array_equal(a,label(x)))
        answers.append(dict(delay=record["delay"],calls=len(output)*len(episode),
                            rows=len(output),test_rows=a[A+B:].size,sha256=sha(a.tobytes())))
    return dict(accepted=counts[0],refused=counts[1],tasks=answers)


if __name__=="__main__":
    print(json.dumps(run(Path(sys.argv[1])),sort_keys=True))
