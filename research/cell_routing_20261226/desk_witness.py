"""Partition by actual observed behavior, not full table identity or an unrevealed suffix."""
from hashlib import sha256
import asyncio
import json
from pathlib import Path
import sys
from time import perf_counter_ns as clock

from desk_panel import LOOKUP,PANELS,body,digest,episodes,require,stamp
from desk_sdk import import_fixture,run

MODES = ("raw","center","rank")
POLICIES = ("learnt","known","opposite","blind","add","interaction","bp")


def load(root):
    policies = []
    names = []
    for mode in MODES:
        doc = json.loads((Path(root)/f"desk_{mode}_policies.json").read_bytes())
        require(set(doc)==set("1234567")|{"oracle"},"source coverage")
        for scheme,bank in sorted(doc.items()):
            require(set(bank)==set(POLICIES),"student coverage")
            for title,s in sorted(bank.items()):
                require(type(s) is str and len(s)==480 and set(s)<=set("01234"),"card outputs")
                policies.append(list(map(int,s)))
                names.append([mode,scheme,title])
    require(len(names)==168,"models")
    return names,policies


def divide(ids,table,seen,commands):
    require(len(seen)==len(commands)>0,"trace")
    chosen = []
    remaining = []
    for i in ids:
        (chosen if all(table[i][j]==c for j,c in zip(seen,commands,strict=True)) else remaining).append(i)
    require(chosen and chosen[0]==ids[0],"representative")
    return chosen,remaining


async def cover(f,path,table):
    pending = list(range(len(table)))
    while pending:
        represent = table[pending[0]]
        event = await run(f,path,lambda card:represent[LOOKUP[card]])
        members,pending = divide(pending,table,event[0],event[1])
        yield event,members


async def execute(root):
    names,table = load(root)
    f = import_fixture()
    results = {}
    for label in PANELS[1:]:
        chain = sha256()
        costs = [0,0,0,0]
        per_id = [[0,0,0] for _ in names]
        sizes = []
        start = clock()
        for i,path in enumerate(episodes(label)):
            n = 0
            async for event,members in cover(f,path,table):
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
            if (i+1)%96==0:
                print(label,i+1,costs,flush=True)
        results[label] = dict(totals=costs,cases=per_id,sizes=sizes,
                              observations=chain.hexdigest(),elapsed=clock()-start)
    return dict(catalog=stamp(),inputs=digest([names,table]),results=results)


if __name__=="__main__":
    data = body(asyncio.run(execute(Path(__file__).resolve().parent)))+b"\n"
    with Path(sys.argv[1]).open("xb") as f:
        f.write(data)
    print(len(data),sha256(data).hexdigest(),flush=True)
