"""Two label-free changes to already recorded local scores. Keep the original as a separate arm."""
from bisect import bisect_left,bisect_right
from hashlib import sha256
import asyncio
import json
from pathlib import Path
import sys

from desk_execute import apply
from desk_panel import PANELS,TEACHERS,body,digest,require,stamp
from desk_sdk import import_fixture
from desk_trace import masks,sources,summary

MODES = ("center","rank")


def adjust(scores,kind):
    require(len(scores)==480 and kind in MODES,"fixed calibration")
    require(all(len(r)==5 and r[0]==0 and all(type(v) is int and abs(v)<2**31 for v in r)
                for r in scores),"observations")
    columns = [sorted(x) for x in zip(*scores[:240],strict=True)]
    totals = list(map(sum,columns))
    def choose(row):
        if kind=="center":
            a = [240*r-s for r,s in zip(row,totals,strict=True)]
        else:
            a = [bisect_left(col,r)+bisect_right(col,r) for col,r in zip(columns,row,strict=True)]
        return max(range(5),key=a.__getitem__)
    return [choose(v) for v in scores]


def inputs(src):
    _,ident = sources(src)
    values = {k:json.loads((Path(src)/f"desk_{k}.json").read_bytes())["values"] for k in TEACHERS}
    return {mode:{k:adjust(s,mode) for k,s in values.items()} for mode in MODES},ident


def verify(src,record):
    tables,ident = inputs(src)
    require(record["pinned"]==ident and record["source"]==stamp() and
            record["policies"]==digest(tables) and set(record["results"])==set(MODES),"source")
    cases = {}
    for kind,all_models in tables.items():
        test = {k:{p:summary(bank,p) for p in PANELS} for k,bank in all_models.items()}
        status = {p:masks(test,p)[1] for p in PANELS}
        require(record["results"][kind]==dict(reports=test,coverage=status),"execution")
        cases[kind] = masks(test,"train")[0],all_models
    return cases


async def execute(src):
    f = import_fixture()
    tables,ident = inputs(src)
    results = {}
    for kind,banks in tables.items():
        responses = {}
        for k,table in banks.items():
            row = {}
            for p in PANELS:
                row[p] = await apply(f,p,table)
                print(kind,k,p,row[p]["totals"],flush=True)
            responses[k] = row
        results[kind] = dict(reports=responses,coverage={p:masks(responses,p)[1] for p in PANELS})
    record = dict(source=stamp(),pinned=ident,policies=digest(tables),results=results)
    verify(src,record)
    return record


if __name__=="__main__":
    out = body(asyncio.run(execute(Path(sys.argv[1]))))+b"\n"
    with Path(sys.argv[2]).open("xb") as f:
        f.write(out)
    print(len(out),sha256(out).hexdigest(),flush=True)
