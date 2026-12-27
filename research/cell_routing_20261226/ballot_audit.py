"""Reconstruct both proposed plans and whole-episode admission records from public scores."""
import asyncio
import json
from pathlib import Path
import sys

from ballot_inputs import ARMS,accept,confirm,digest
from open_decoder import body,require
from open_tasks import LETTERS,TOOLS,examples
from open_teacher import Check,import_fixture

TEACHERS = ("s","q")


def evidence(key,source):
    profile = source["profile"]
    scores = source["scores"]
    require(profile["key"]==key and profile["trace"]==digest(scores) and profile["manifest"]==confirm(),
            "binding")
    require(len(scores)==143 and profile["positions"]==1144 and len(profile["checks"])==4 and
            profile["ns"][0]==sum(profile["ns"][1:]),"coverage")
    require(profile["answers"][0]!=profile["answers"][1],"readout")
    for _,length,error,diff in profile["checks"]:
        require(0<length<=512 and 0<=error<.001 and 0<=diff<.01,"CPU agreement")
    return {arm:[accept(row,scores[0],arm) for row in scores[1:]] for arm in ARMS}


def bygroup():
    yield "train",range(64)
    yield "test",range(64,142)
    for k,p in enumerate(("near","far","zh")):
        yield p,range(64+26*k,90+26*k)


def statistics(items,plans,ix):
    row = [0]*7
    errors = [[0,0] for j in range(4)]
    for i in ix:
        p = plans[i]
        label = items[i][2]
        v = [1,p==label,len(p),not p,bool(set(p)-set(label)),bool(set(label)-set(p)),p==LETTERS[:4]]
        for j,a in enumerate(v):
            row[j] += int(a)
        for j,c in enumerate(LETTERS[:4]):
            errors[j][0] += int(c in p and c not in label)
            errors[j][1] += int(c not in p and c in label)
    return dict(count=row,errors=errors)


def directions(scores,ix):
    cells = [[0]*6 for _ in range(4)]
    for i in ix:
        for j,(a,b) in enumerate(scores[i+1]):
            row = cells[j]
            row[2*int(a>0)+int(b>0)] += 1
            row[4] += int(a==0 or b==0)
            row[5] += int(a==b)
    return cells


def agree(items,px,ix):
    bins = [0]*4
    for i in ix:
        a,b = [px[key]["paired"][i]==items[i][2] for key in TEACHERS]
        bins[int(a)+2*int(b)] += 1
    return bins


def report(sources):
    items = list(examples())
    require(len(items)==142 and all((k=="train")==(i<64) for i,(k,_,_) in enumerate(items)),"roles")
    for split,ix in list(bygroup())[2:]:
        require(all(items[i][0]==split for i in ix),"language")
    plans = {k:evidence(k,sources[k]) for k in TEACHERS}
    report = {}
    for k in TEACHERS:
        scores = sources[k]["scores"]
        rows = {arm:dict(actions=digest(p),groups={name:statistics(items,p,ix)
                                                  for name,ix in bygroup()}) for arm,p in plans[k].items()}
        report[k] = dict(positions=digest(scores),record=digest(sources[k]),arms=rows,
                         signs={name:directions(scores,ix) for name,ix in bygroup()})
    paired = {name:agree(items,plans,ix) for name,ix in bygroup()}
    useful = min(paired["train"][1:3])>0
    return plans,dict(models=report,paired=paired,both_needed=useful)


async def verify_plans(f,items,plans,start):
    matched = calls = 0
    for i,plan in enumerate(plans,start):
        goal = items[i][2]
        ledger = f.Books(i)
        names = tuple(TOOLS[LETTERS.index(v)] for v in plan)
        actor = f.actor(f.Script(names),ledger)
        result = await f.execute(actor)
        require(not result.interruptions and names==tuple(ledger.done),"tool order")
        require(result.final_output==str(sum(ledger.values[n] for n in names)),"book values")
        ok = ledger.verify(Check(tuple(TOOLS[LETTERS.index(v)] for v in goal)),result)
        require(ok==(goal==plan),"execution outcome")
        calls += len(ledger.done)
        matched += int(ok)
    return [len(plans),matched,calls]


async def run(sources):
    plans,doc = report(sources)
    f = import_fixture()
    items = list(examples())
    # The actor receives only the precomputed tool sequence. Goal verification happens afterwards.
    for key in TEACHERS:
        for name in ARMS:
            info = doc["models"][key]["arms"][name]
            verified = {}
            for block,start,stop in (("train",0,64),("test",64,142)):
                got = await verify_plans(f,items,plans[key][name][start:stop],start)
                require(got==info["groups"][block]["count"][:3],"SDK")
                verified[block] = got
            info["sdk"] = verified
            print(key,name,*verified.values(),flush=True)
    return doc


def load(s,q):
    return {k:json.loads(Path(file).read_bytes()) for k,file in zip(TEACHERS,(s,q),strict=True)}


if __name__=="__main__":
    observed = load(*sys.argv[1:3])
    results = asyncio.run(run(observed))
    payload = body(results)+b"\n"
    with Path(sys.argv[3]).open("xb") as f:
        f.write(payload)
    from hashlib import sha256
    print(len(payload),sha256(payload).hexdigest(),flush=True)
