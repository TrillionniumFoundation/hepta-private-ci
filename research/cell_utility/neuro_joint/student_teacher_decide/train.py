"""Choose bounded whole-panel gates from declared laws only. No replay or utility labels."""
import json
from pathlib import Path
import sys
import zlib

from . import law as a,power as b

x,p,Q,check,HERE=a.x,a.p,a.Q,a.check,a.HERE
LEVELS=(1,5,10,25,50)
GRID=10**15
SIZE=(a.N+7)//8
FILES=("PLAN.md","law.py","laws.json","test_law.py","power.py","test_power.py","train.py",
       "audit.py","test_train.py")


def identity():
    return {name:x.digest((HERE/name).read_bytes()) for name in FILES}


def load(data):
    raw=json.loads((HERE/"laws.json").read_bytes())
    check(raw["files"]==a.identity() and x.digest(data)==raw["mass"])
    check(Q(raw["variation"])==a.EPS and raw["states"]==a.N)
    rows=a.unpack(data)
    check(a.verify(rows,raw["weights"])==raw["moments"]==16)
    return rows


def floor(v):
    check(isinstance(v,Q))
    return v.numerator*GRID//v.denominator


def ceil(v):
    return -floor(-v)


def encode(selected):
    body=bytearray(SIZE)
    for index in selected:
        check(0<=index<a.N and not body[index//8]&(1<<(index%8)))
        body[index//8]|=1<<(index%8)
    return bytes(body)


def read(body):
    check(len(body)==SIZE and a.N%8==1 and body[-1]<2)
    return [bool(body[j//8]>>(j%8)&1) for j in range(a.N)]


def interval(value):
    return [max(0,floor(value-a.EPS)),min(GRID,ceil(value+a.EPS))]


def describe(selected,rows,alpha):
    body=encode(selected)
    check(sum(read(body))==len(selected))
    counts=[sum(column[j] for j in selected) for column in rows]
    check(max(counts[2:])<=a.TOTAL*(alpha-a.EPS))
    rates={k:interval(Q(n,a.TOTAL)) for k,n in zip(a.KINDS,counts,strict=True)}
    return dict(bits=body.hex(),digest=x.digest(body),packed=len(zlib.compress(body,9)),
                active=len(selected),rates=rates)


def solve(rows,index,alpha):
    root=rows[index]
    report=b.bounds(root,*rows[2:],alpha,a.EPS)
    key=a.KINDS[index]
    deterministic=report["deterministic"]
    selected=describe(deterministic.selected,rows,alpha)
    proposal=report["dual"]
    low,high=floor(report["lower"]),ceil(report["upper"])
    check(selected["rates"][key][0]<=low<=high)
    interval_=report["bracket"]
    metadata=dict(weight=str(proposal.weight),pivot=proposal.pivot,lower=low,upper=high,
                  iterations=report["iterations"],deterministic=str(deterministic.weight),
                  interval=list(map(str,interval_)) if interval_ is not None else None,
                  gap=high-selected["rates"][key][0])
    tables={key:selected}
    if index==0:
        tables.update(equal=describe(report["equal"].selected,rows,alpha),
                      strict=describe(report["robust"],rows,alpha))
    return tables,metadata


def run(data):
    files=identity()
    rows=load(data)
    panels={}
    clocks={}
    for level in LEVELS:
        alpha=Q(level,100)
        start=x.source.timestamp()
        records={}
        limits={}
        for index in (0,1):
            extra,bounds=solve(rows,index,alpha)
            limits[a.KINDS[index]]=bounds
            records.update(extra)
        clocks[level]=p.interval(start)
        panels[level]=dict(limits=limits,tables=records)
        print(level,round(clocks[level]["wall"]/1e9,2),file=sys.stderr,flush=True)
    check(files==identity())
    return dict(files=files,levels=panels,scale=GRID,main=5,bytes=SIZE),clocks


if __name__=="__main__":
    result,clock=run(Path(sys.argv[2]).read_bytes())
    with Path(sys.argv[1]).open("x") as out:
        print(json.dumps(clock,indent=2,sort_keys=True),file=out)
    print(json.dumps(result,indent=2,sort_keys=True))
