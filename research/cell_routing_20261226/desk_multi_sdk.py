"""Replay deterministic policies on actual text cards in the local Agents SDK."""
from hashlib import sha256
import asyncio
import json
from pathlib import Path
import sys
from time import perf_counter_ns as clock

from desk_engine import engine
from desk_languages import EXPECTED,LOOK,OBS,TEXT,episodes,stamp
from desk_panel import COLORS,body,digest,require
from open_teacher import import_fixture

ROUTE = ((0,0),(0,1),(1,0),(1,1))
READERS = ("text",)+tuple(a+"_"+b for a in ("raw","chat") for b in ("s","q","m","three","four"))
SOURCES = tuple("1234567")+("oracle",)
run = engine(OBS,EXPECTED)[-1]


def expand(s):
    require(type(s) is str and len(s)==121 and s[0] in "0123" and set(s[1:])<=set("01234"),"reader")
    rule = ROUTE[int(s[0])]
    return [int(s[1+TEXT.index(card[1+rule[COLORS.index(card[0])]])]) for card in OBS]


def load(root):
    names,table = [],[]
    for mode in ("raw","center","rank"):
        readers = json.loads((root/("desk_sem_"+mode+".json")).read_bytes())
        require(set(readers)=={s+"/"+k for s in SOURCES for k in READERS},"reader list")
        for key,row in sorted(readers.items()):
            for title,s in zip(("direct","bp"),row,strict=True):
                names.append(mode+"/"+key+"/"+title)
                table.append(expand(s))
    ref = json.loads((root/"desk_sem_reference.json").read_bytes())
    for k in ("s","q","m"):
        names.append("reference/"+k)
        table.append(expand(ref["no_demo"][k]))
    require(len(names)==len(set(names))==531,"models")
    return names,table


def partition(table):
    groups = {}
    for j,row in enumerate(table):
        groups.setdefault(bytes(row),[]).append(j)
    return list(groups.values())


async def cover(f,path,table,groups):
    pending = groups
    while pending:
        row = table[pending[0][0]]
        event = await run(f,path,lambda card:row[LOOK[card]])
        matched = list(zip(event[0],event[1],strict=True))
        current,remaining = [],[]
        for ids in pending:
            if all(table[ids[0]][j]==a for j,a in matched):
                current.extend(ids)
            else:
                remaining.append(ids)
        require(current and current[0]==pending[0][0],"partition")
        yield event,sorted(current)
        pending = remaining


async def execute(root):
    names,table = load(root)
    groups = partition(table)
    f = import_fixture()
    chain = sha256()
    costs = [0,0,0,0]
    per_id = [[0,0,0] for _ in names]
    sizes = []
    start = clock()
    for i,path in enumerate(episodes()):
        n = 0
        async for event,members in cover(f,path,table,groups):
            chain.update(body([i,event,members])+b"\n")
            n += 1
            calls = len(event[2])
            for j in members:
                per_id[j][0]+=1
                per_id[j][1]+=int(event[3])
                per_id[j][2]+=calls
            for u,v in enumerate((1,calls,len(members),len(members)*calls)):
                costs[u]+=v
        sizes.append(n)
        if (i+1)%384==0:
            print(i+1,costs,flush=True)
    require(len(sizes)==4608 and all(r[0]==4608 for r in per_id),"world coverage")
    return dict(catalog=stamp(),inputs=digest([names,table]),distinct=len(groups),totals=costs,
                cases=per_id,sizes=sizes,observations=chain.hexdigest(),elapsed=clock()-start)


if __name__=="__main__":
    data = body(asyncio.run(execute(Path(__file__).resolve().parent)))+b"\n"
    with Path(sys.argv[1]).open("xb") as f:
        f.write(data)
    print(len(data),sha256(data).hexdigest(),flush=True)
