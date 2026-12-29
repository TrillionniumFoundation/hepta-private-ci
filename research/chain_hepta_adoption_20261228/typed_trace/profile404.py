"""Enumerate all 96 local row-code layouts, optimize weighted logical archive + read bytes."""
from fractions import Fraction as Q
from io import BytesIO
from pathlib import Path
import hashlib,itertools,json,runpy
P=Path(__file__).resolve().parent
s=runpy.run_path(str(P/"rows404.py"))
need=s["need"]

def feasible(table):
    # Every line is a+rho*b. Compare all lines exactly for rho >= 0.
    out=[]
    for (a,b),path in sorted(table.items()):
        lo=Q(0)
        hi=None
        for c,d in table:
            if c<a and d<=b:break
            if d>b:lo=max(lo,(a-c)/(d-b))
            if d<b:
                upper=(c-a)/(b-d)
                hi=upper if hi is None else min(upper,hi)
        else:
            if hi is None or lo<hi:
                out.append(dict(stored=a,read=str(b),from_ratio=str(lo),through_ratio=str(hi) if hi is not None else None,modes=path))
    return out

def compute():
    archive=(P/"archive404.hrs").read_bytes()
    need(hashlib.sha256(archive).hexdigest()=="56462b74c26ca0c743c659c6f23aa8470e81aa5fdcce102b83d701d8e936e826","archive identity")
    cfg=s["read"](archive,0)[0]
    frames=[s["read"](archive,i)[1] for i in range(4)]
    opts=[s["options"](x,frames[i-1] if i else None,True) for i,x in enumerate(frames)]
    profiles={k:{} for k in ["last","uniform"]}
    n=0
    for parts in itertools.product(*opts):
        body=s["serialize"](cfg,parts)
        reads=[]
        for i in range(4):
            hrq,frame,depth,span,cost=s["read_file"](BytesIO(body),i)
            need(hrq==cfg and frame==frames[i],"exact materialization")
            reads.append(cost)
        n+=1
        modes=[s["MODES"][x[0]] for x in parts]
        for k,b in [("last",Q(reads[-1])),("uniform",Q(sum(reads),4))]:
            profiles[k][(len(body)+32,b)]=modes
    need(n==96,"all dictionary paths")
    return dict(layouts=n,logical_reads_tested=4*n,profiles={k:feasible(data) for k,data in profiles.items()})

if __name__=="__main__":print(json.dumps(compute(),indent=2,sort_keys=True))
