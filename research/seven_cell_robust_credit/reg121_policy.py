"""Integer gate and independent posterior reference. The final bit predicts, never overrides, Rust."""
from fractions import Fraction as F
from hashlib import sha256
from itertools import product
from pathlib import Path
import json,os,sys
from lineage_arithmetic import sealed_load
from lineage_source import check,wire

BAD=2**64-1
HERE=Path(__file__).resolve().parent
PIN="fec699263c2cd78c2c48ce03b2d9bc793ab6f768ce487076e58eb6045d891529"


def reference(a,b):
    x=F(a+1,5)
    y=F(b+1,7)
    robust=max(1-x,1-y)<max(x,y)
    return [int(v) for v in (2*a>3,2*b>5,2*(a+b)>8,robust,a>=2 and b>=4)]


def apply(fn,a,b):
    mask=fn(a,b)
    check(0<=mask<32)
    slots=[mask>>i&1 for i in range(5)]
    check(slots==reference(a,b))
    return slots


def load(folder):
    doc=(folder/"manifest.json").read_bytes()
    check(sha256(doc).hexdigest()==PIN and (HERE/"reg121_native.json").read_bytes()==doc)
    item=json.loads(doc)["artifacts"]["routecut"]
    check(item["source_sha256"]==sha256((HERE/"routecut.hepta").read_bytes()).hexdigest())
    fds=[]
    fn=sealed_load(folder/"routecut.so",item,fds,{"routecut":2})["routecut"]
    return fds,fn


def sweep(folder):
    fds,fn=load(folder)
    try:
        table=[[a,b,apply(fn,a,b)] for a,b in product(range(4),range(6))]
        histories=0
        ones=[0]*5
        diff=0
        for trial in product([0,1],repeat=9):
            a=sum(trial[:3])
            b=sum(trial[3:-1])
            options=apply(fn,a,b)
            for j,value in enumerate(options):
                ones[j]+=value
            diff+=int(options[-1]!=options[-2])
            histories+=1
        refused=0
        for a,b in product((0,1,2,3,4,5,6,2**32,2**63,BAD),repeat=2):
            if a>3 or b>5:
                check(fn(a,b)==BAD)
                refused+=1
        return dict(table=table,binary_histories=histories,read=ones,
                    robust_disagrees_with_expected=diff,refused=refused)
    finally:
        for fd in fds:
            os.close(fd)


if __name__=="__main__":
    sys.stdout.buffer.write(wire(sweep(Path(sys.argv[1]))))
