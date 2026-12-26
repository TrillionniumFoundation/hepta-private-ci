"""Reconstruct the entire path by exact integer intervals. Unrelated to the CUDA dense implementation."""
import base64
from itertools import accumulate
import json
from pathlib import Path
import sys
import zlib

from dialogue_folds import STEPS,summary,stats
from sense_prepare import HERE,check,digest,pin,put


def compare(data):
    terms=stats(data)
    change=[0]*(STEPS+1)
    traffic=[0]*(STEPS+1)
    for _,a,b,q,d in terms:
        # a + b*k > 0 over integer 0 <= k < STEPS.
        if b>0:
            left,right=min(STEPS,max(0,(-a)//b+1)),STEPS
        elif b<0:
            left,right=0,min(STEPS,max(0,(a-1)//(-b)+1))
        elif a>0:
            left,right=0,STEPS
        else:
            left,right=0,0
        for k in (0,32,STEPS-1,left-1,left,right-1,right):
            if 0<=k<STEPS:
                check((a+k*b>0)==(left<=k<right),"breakpoint")
        change[left]+=d
        change[right]-=d
        traffic[left]+=q
        traffic[right]-=q
    grid=list(accumulate(change))
    counts=list(accumulate(traffic))
    check(grid.pop()==counts.pop()==0,"closed intervals")
    return summary(data,terms,grid,counts)


def run(src,task):
    book=HERE/"dialogue_a.json"
    data=(src/"shards.bin").read_bytes()
    check(pin(data)==json.loads(book.read_bytes())["panels"],"paired summaries")
    run=HERE/"dialogue_folds.py"
    code=b"import base64,zlib\nDATA=zlib.decompress(base64.b85decode("+repr(base64.b85encode(zlib.compress(data,9))).encode()+b"))\n"
    put(task,code+run.read_bytes())
    return dict(result=compare(data),kernel=digest(run),task=digest(task),source=digest(Path(__file__)),training=digest(book))


if __name__=="__main__":
    print(json.dumps(run(*map(Path,sys.argv[1:])),sort_keys=True,indent=2))
