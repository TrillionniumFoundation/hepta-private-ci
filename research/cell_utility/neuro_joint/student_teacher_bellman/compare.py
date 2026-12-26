"""Resolve differences between independently rounded integer exclusion intervals."""
from hashlib import sha256
import json
from pathlib import Path
import struct
import sys

from . import scan as low
from . import verify as high

HERE,t,check=low.HERE,low.t,low.check
np=low.a.np
FILES=("PLAN.md","kernel.py","tail.cc","upper.py","upper.cc","scan.py","verify.py","compare.py",
       "test_compare.py","scan_64.json","scan_128.json","scan_256.json",
       "verified_64.json","verified_128.json","verified_256.json")


def identity():
    return {k:sha256((HERE/k).read_bytes()).hexdigest() for k in FILES}


def intersection(left,right):
    maybe=[max(left[0][0],right[0][0]),min(left[0][1],right[0][1])]
    known=[min(left[1][0],right[1][0]),max(left[1][1],right[1][1])]
    check(maybe[0]<=known[0] and known[1]<=maybe[1])
    return maybe,known


def check_all(lows,highs,n):
    # Both arrays represent lower or upper measures in their respective units.
    points=0
    maxgap=None
    for row,other in zip(lows,highs,strict=True):
        data,params=other
        width=params["center"]
        start=row["info"]["radius"]-width
        offset=params["cut"]-width
        a=row["state"][start:start+2*width+1].astype(np.int64)
        b=data[-1][offset:offset+2*width+1].astype(np.int64)
        check(high.a.U==16*low.a.S)
        gap=b-16*a
        check(gap.min()>=0)
        upper=n*(1+row["info"]["terms"])*16+params["floor"]+n*(1+params["terms"])
        upper+=-((-(params["edge"]+row["info"]["edge"])*high.a.U)//high.a.R)
        check(int(gap.max())<=upper)
        points+=len(a)
        maxgap=max(maxgap or 0,int(gap.max()))
    return points,maxgap


def trial(d,source,other,down,up):
    initial=high.read("scan_"+str(d))["results"][str(d)]
    final=high.read("verified_"+str(d))["results"][str(d)]
    check(initial["earliest"]==final["earliest"] and initial["uncertain"]==final["uncertain"]==[])
    labels=initial["labels"]
    lows=[low.a.guard(d,side,labels,source) for side in (75,95)]
    highs=[high.a.build(other,labels,side,d) for side in (75,95)]
    heads=[sha256(),sha256()]
    points=gap=0
    differences={}
    for n in range(1,initial["earliest"]+1):
        for item in lows:
            down(item["info"]["side"],*item["kernel"],item["state"])
        for args,_ in highs:
            up(*args)
        if n<944:
            continue
        left=low.ranges(lows,n)
        right=high.bounds(highs,n)
        for digest,record in zip(heads,(left,right),strict=True):
            digest.update(struct.pack("<5i",n,*record[0],*record[1]))
        size,peak=check_all(lows,highs,n)
        points+=size
        gap=max(gap,peak)
        possible,required=intersection(left,right)
        if n<initial["earliest"]:
            check(possible[0]>possible[1])
        else:
            check(required[0]<=required[1])
        if left!=right:
            differences[n]=dict(down=left,up=right,possible=possible,certified=required)
    check([x.hexdigest() for x in heads]==[initial["digest"],final["digest"]])
    return dict(differences=differences,both=n-943,points=points,largest_gap=gap,first=n)


def run(raw,packet,grids):
    clock=t.start()
    files=identity()
    rows=low.a.original(raw,packet)
    laws=high.a.source(raw,packet)
    result={}
    times={}
    with low.a.compiled() as (down,first),high.a.compiled() as (up,second):
        for d in grids:
            stamp=t.start()
            result[d]=trial(d,rows,laws,down,up)
            times[d]=t.elapsed(stamp)
            print(d,len(result[d]["differences"]),file=sys.stderr,flush=True)
    check(files==identity())
    return dict(files=files,unit=high.a.U,compiler=[first,second],results=result),dict(
        total=t.elapsed(clock),timings=times)


if __name__=="__main__":
    record,clock=run(Path(sys.argv[2]).read_bytes(),Path(sys.argv[3]).read_bytes(),list(map(int,sys.argv[4:])))
    with Path(sys.argv[1]).open("x") as out:
        print(json.dumps(clock,indent=2,sort_keys=True),file=out)
    print(json.dumps(record,indent=2,sort_keys=True))
