"""Score local teacher actions. Students can receive only verified whole training sequences."""
import asyncio
from hashlib import sha256
import json
from pathlib import Path
import sys

from ballot_audit import verify_plans
from ballot_learn import measure
from bias_model import PIN as M_PIN
from open_decoder import BASE,body,require
from open_source import file_digest
from open_teacher import import_fixture
from three_panel import ARMS,N,TEACHERS,choose,digest,stamp,streams


def read(directory):
    return {k:json.loads((Path(directory)/("three_"+k+".json")).read_bytes()) for k in TEACHERS}


def valid(key,source,catalog):
    p,v = source["profile"],source["margins"]
    require(key in TEACHERS and p["key"]==key and p["catalog"]==catalog and
            p["source"]==(M_PIN if key=="m" else file_digest(BASE/"open_weights.json")) and
            p["scores"]==digest(v),"receipt")
    require(p["positions"]==2816 and len(v)==704 and len(p["checks"])==4 and
            all(len(x)==4 and all(type(u) is int and abs(u)<2**32 for u in x) for x in v),"position count")
    require(all(0<=a<.001 and 0<=b<.01 for i,n,a,b in p["checks"]) and
            [r[0] for r in p["checks"]]==[0,9,253,255],"cross-checks")
    if key!="m":
        original = json.loads((BASE/("ballot_"+key+".json")).read_bytes())
        require(v[:64]==[[a for a,b in row] for row in original["scores"][1:65]],"unchanged calibration")
    old = list(map(sum,zip(*v[:64],strict=True)))
    return old,v[64:]


def cover(items,plans):
    require(len(plans)==3 and all(len(p)==len(items) for p in plans),"coverage length")
    bins = [0]*8
    successes = [0]*8
    for i,(_,_,g) in enumerate(items):
        mask = sum((p[i]==g)<<j for j,p in enumerate(plans))
        bins[mask] += 1
        for j in range(8):
            successes[j] += bool(j&mask)
    return dict(patterns=bins,unions=successes)


def evaluate(sources):
    catalog = stamp()
    train,held = streams()
    plans = {}
    records = {}
    for key in TEACHERS:
        means,values = valid(key,sources[key],catalog)
        routes = {}
        arms = {}
        for arm in ARMS:
            p = [choose(means,row,arm) for row in values[:N]]
            t = dict(train=measure(p,train),first=digest(p))
            if arm=="tool":
                heldout = [choose(means,row,arm) for row in values[N:]]
                t.update(held=measure(heldout,held),second=digest(heldout))
                p += heldout
            routes[arm] = p
            arms[arm] = t
        plans[key] = routes
        records[key] = dict(file=digest(sources[key]),calibration=means,arms=arms)
    main = [plans[k]["tool"] for k in TEACHERS]
    data = dict(catalog=catalog,methods=records,
                train=cover(train,[p[:N] for p in main]),held=cover(held,[p[N:] for p in main]))
    return plans,data


async def sdk(sources):
    f = import_fixture()
    train,held = streams()
    items = train+held
    plans,record = evaluate(sources)
    for key in TEACHERS:
        for arm in ARMS:
            v = plans[key][arm]
            trials = dict(train=await verify_plans(f,items,v[:N],0))
            if arm=="tool":
                trials["held"] = await verify_plans(f,items,v[N:],N)
            row = record["methods"][key]["arms"][arm]
            require(all(row[k][:3]==q for k,q in trials.items()),"all tool outcomes")
            row["sdk"] = trials
            print(key,arm,trials,flush=True)
    return record


def accepted(sources,observed):
    plans,expected = evaluate(sources)
    copy = json.loads(body(observed))
    for key in TEACHERS:
        for arm in ARMS:
            row = copy["methods"][key]["arms"][arm]
            sets = ("train","held") if arm=="tool" else ("train",)
            require(row.pop("sdk")=={name:row[name][:3] for name in sets},"SDK row")
    require(expected==copy,"verified episode ledger")
    train,_ = streams()
    select = {}
    for key in TEACHERS:
        choices = plans[key]["tool"][:N]
        select[key] = [p if p==g else None for p,(_,_,g) in zip(choices,train,strict=True)]
    return select


if __name__=="__main__":
    result = asyncio.run(sdk(read(sys.argv[1])))
    encoded = body(result)+b"\n"
    with Path(sys.argv[2]).open("xb") as f:
        f.write(encoded)
    print(len(encoded),sha256(encoded).hexdigest(),flush=True)
