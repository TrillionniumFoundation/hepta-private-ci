"""Register the frozen point forecasts for two disjoint issue populations."""
from fractions import Fraction as F
import json
from pathlib import Path
import sys

from lineage_source import check,digest,wire
from reg79_finite import Q,box

ROOT=Path(__file__).resolve().parent
P=3*Q//4


def read(name):
    return json.loads((ROOT/(name+".json")).read_bytes())


def nearest(n,d):
    return round(F(Q*n,d))


def panel(N):
    intervals=box(F(1,N-3),F(1,N-3))
    result=[]
    for left,right in intervals:
        check(nearest(left.numerator,left.denominator)==nearest(right.numerator,right.denominator))
        result.append(nearest(left.numerator,left.denominator))
    r,v,w,z=result
    check(0<r<Q//4<v<Q//2<w<P<z<Q and v+w<Q)
    return [[r,v,P],[v,w,z]]


def make():
    data=read("reg80_frame")
    prev=set(read("reg70_frame")+read("reg72_frame"))
    names={p.split("/")[2] for p,_,_ in read("reg70_inventory")+read("reg72_inventory")}
    counts={}
    for name in ("multilingual","multimodal"):
        sub=data[name]
        items=sub["submissions"]
        ids=sub["ids"]
        check(ids==sorted(set(ids)))
        check(all(p.startswith("evaluation/"+name+"/") for p,_,_ in items))
        fresh=[k for k in ids if k not in prev]
        press=[i for i,(p,h,n) in enumerate(items) if p.split("/")[2] not in names]
        n=len(fresh)
        check(n>=10)
        counts[name]=dict(n=n,old=len(ids)-n,directories=len(press),unused=[i for i in range(len(items)) if i not in press],
                          admissible=press,issues=digest(fresh),panel=panel(n))
        prev.update(ids)
        names.update(p.split("/")[2] for p,h,n in items)
    return dict(source=digest(data),populations=counts)


if __name__=="__main__":
    sys.stdout.buffer.write(wire(make()))
