"""Locate the first robust integer horizon for a fixed score under per-step constraints."""
from hashlib import sha256
import json
from pathlib import Path
import struct
import sys

from . import kernel as a

HERE,t,check=a.HERE,a.t,a.check
FILES=("PLAN.md","__init__.py","kernel.py","tail.cc","test_kernel.py","scan.py","test_scan.py",
       "../student_teacher_overlap/scan.json","../student_teacher_overlap/verified.json",
       "../student_teacher_ratio/fit.py","../student_teacher_round/rechecked.json",
       "../student_teacher_pilot/price.json")
LOW=944
HIGH=1649


def identity():
    return {k:sha256((HERE/k).read_bytes()).hexdigest() for k in FILES}


def fee(n):
    tree=a.Q(a.old.load("../student_teacher_pilot/price")["tree"])
    wire=a.Q(n*290,48)+166
    cpu=n*(2*tree+a.Q(64,10**6))
    return dict(wire=str(wire),cpu=str(cpu),bill=str(wire/100000+cpu/10))


def ranges(entries,n):
    (u,g),(v,h)=[a.limits(row["state"],row["info"],n) for row in entries]
    maybe=[-u,1+v]
    valid=[-g,1+h]
    check(maybe[0]<=valid[0] and valid[1]<=maybe[1])
    return maybe,valid


def risk(entries,c,n):
    out=[]
    for row,x in zip(entries,(-c,c-1),strict=True):
        info=row["info"]
        check(abs(x)<=info["center"])
        value=int(row["state"][x+info["radius"]])
        out.append(a.interval(value,info,n))
    return out


def measure(rows,size,apply):
    tick=t.start()
    labels,ref=a.source(size)
    entries=[a.guard(size,side,labels,rows) for side in a.SIDES]
    digest=sha256()
    missing=[]
    found=None
    states={}
    prev=None
    for n in range(1,HIGH+1):
        for record in entries:
            apply(record["info"]["side"],*record["kernel"],record["state"])
        if n<LOW:
            continue
        maybe,valid=ranges(entries,n)
        digest.update(struct.pack("<5i",n,*maybe,*valid))
        block=dict(possible=maybe,certified=valid)
        if n==LOW:
            block["single_pair"]=dict(threshold=ref,errors=risk(entries,ref,n))
        if n in (944,1024,1200,1400,1600,HIGH):
            states[n]=block
        if valid[0]<=valid[1]:
            check(n>=LOW)
            found=n
            cut=valid[0]
            block.update(threshold=cut,errors=risk(entries,cut,n),adjacent=risk(entries,cut-1,n))
            for interval,limit in zip(block["errors"],(a.Q(1,1024),a.Q(1,20)),strict=True):
                check(interval[1]<=limit*a.R)
            states[n]=block
            if prev is not None:
                states[n-1]=prev
            break
        if maybe[0]<=maybe[1]:
            missing.append(n)
        else:
            # At the smallest candidate allowed by false positives, the miss is already excessive.
            cut=maybe[0]
            block.update(threshold=cut,errors=risk(entries,cut,n),adjacent=risk(entries,cut-1,n))
            check(block["errors"][1][0]*20>a.R and block["adjacent"][0][0]*1024>a.R)
        prev=block
    return dict(size=size,labels=labels,orientation=[z["info"] for z in entries],
                earliest=found,uncertain=missing,verified_until=n,first=LOW,rows=states,
                digest=digest.hexdigest(),fees=None if found is None else fee(found)),t.elapsed(tick)


def run(raw,packet,sizes):
    now=t.start()
    check(len(sizes)==len(set(sizes))>0 and all(x in a.SIZES for x in sizes))
    files=identity()
    rows=a.original(raw,packet)
    result={}
    clocks={}
    with a.compiled() as (apply,meta):
        for size in sizes:
            result[size],clocks[size]=measure(rows,size,apply)
            print(size,result[size]["earliest"],result[size]["uncertain"],file=sys.stderr,flush=True)
    check(files==identity())
    return dict(files=files,unit=a.R,scale=a.S,variation=str(a.E),compiler=meta,results=result),dict(
        total=t.elapsed(now),grids=clocks)


if __name__=="__main__":
    record,clock=run(Path(sys.argv[2]).read_bytes(),Path(sys.argv[3]).read_bytes(),list(map(int,sys.argv[4:])))
    with Path(sys.argv[1]).open("x") as out:
        print(json.dumps(clock,indent=2,sort_keys=True),file=out)
    print(json.dumps(record,indent=2,sort_keys=True))
