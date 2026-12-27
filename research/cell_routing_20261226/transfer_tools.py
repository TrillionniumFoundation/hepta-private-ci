"""SDK replay of every plan and per-family paired counts."""
from collections import Counter
from math import factorial
import asyncio
import json
from pathlib import Path
import sys

from open_decoder import body,require
from open_school import execute
from open_tasks import LETTERS
from open_teacher import import_fixture
from transfer_inputs import data,digest,pack


def tally(g,p):
    require(len(g)==len(p) and all(type(v) is int and 0<=v<16 for v in p),"actions")
    weight = [24//factorial(t.bit_count()) for t in g]
    return [len(g),sum(a==b for a,b in zip(g,p,strict=True)),sum(t.bit_count() for t in p),
            sum(bool(b&~a) for a,b in zip(g,p,strict=True)),
            sum(bool(a&~b) for a,b in zip(g,p,strict=True)),p.count(0),
            sum(w for a,b,w in zip(g,p,weight,strict=True) if a==b),sum(weight)]


def split(rows,p):
    goal = [pack(g) for k,x,g in rows]
    total = tally(goal,p)
    by = {}
    for i in range(0,len(goal),64):
        a = tally(goal[i:i+64],p[i:i+64])
        require(a[-1]==360 and len(set(goal[i:i+64]))==15,"targets")
        by[rows[i][0]] = a
    require(len(by)==8 and [sum(z) for z in zip(*by.values(),strict=True)]==total,"sum")
    return dict(overall=total,by=by,plan=digest(p))


def pair(g,a,b):
    effect = Counter((s==v,t==v) for v,s,t in zip(g,a,b,strict=True))
    return [effect[(True,False)],effect[(False,True)],effect[(True,True)],effect[(False,False)]]


def audit(rows,plans):
    goals = [pack(g) for k,x,g in rows]
    tests = {name:split(rows,p) for name,p in plans.items()}
    sparse,dense = tests["raw_23"],tests["raw_63"]
    better = sparse["overall"][6]>dense["overall"][6]
    loss = [key for key in dense["by"] if sparse["by"][key][6]<dense["by"][key][6]]
    pairs = {}
    for name,p in plans.items():
        ref = "raw_63" if name.startswith("raw_") else "text_"+name.split("_")[-1]
        pairs[name] = pair(goals,p,plans[ref])
    return dict(plan=digest(plans),results=tests,loss=loss,pass_rule=better and not loss,paired=pairs)


async def replay(f,items,plans):
    report = audit(items[64:],plans)
    for name,p in plans.items():
        actions = ["".join(t for j,t in enumerate(LETTERS[:4]) if v>>j&1) for v in p]
        result = await execute(f,items,actions)
        require(result==report["results"][name]["overall"][:3],"SDK")
        report["results"][name]["sdk"] = result
        print(name,*result,flush=True)
    return report


def main(path):
    plans = json.loads((path/"plans.json").read_bytes())
    profiles = json.loads((path/"profiles.json").read_bytes())
    items = data()
    require(digest(plans)==profiles["plan"] and digest(items)==profiles["source"]["ordered"],"stored suite")
    f = import_fixture()
    v = asyncio.run(replay(f,items,plans))
    b = body(v)+b"\n"
    with (path/"tools.json").open("xb") as out:
        out.write(b)
    print(len(b),digest(v),flush=True)


if __name__=="__main__":
    main(Path(sys.argv[1]))
