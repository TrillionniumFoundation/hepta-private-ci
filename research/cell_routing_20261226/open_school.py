"""Replay verified training records, then actually run each student via the same local SDK."""
import asyncio
from hashlib import sha256
import sys
from pathlib import Path

import numpy as np

from open_decoder import body,require
from open_admit import (TEACHERS,FEATURES,LIMIT,MODES,NEURAL,SCHEMES,admitted,bp,data,
                        decisions,digest,incremental,latency,received,withdrawn)
from open_teacher import Check,import_fixture
from open_tasks import LETTERS,TOOLS


def add(table,group,row):
    vector = table.setdefault(group,[0]*len(row))
    for i,v in enumerate(row):
        vector[i] += int(v)


def label(split,goal):
    return split+("_large" if len(goal)>2 else "_small")


def census(items,logs):
    out = {}
    for (split,_,goal),s,q in zip(items,logs["s"],logs["q"],strict=True):
        a,b = s[2],q[2]
        v = [1,a,b,a and b,a or b,len(s[0]),len(q[0])]
        add(out,label(split,goal),v)
        add(out,"train" if split=="train" else "test",v)
    return out


def summary(items,plans,logs):
    out = {}
    require(len(plans)==len(items)-LIMIT,"test rows")
    for i,plan in enumerate(plans,LIMIT):
        split,_,goal = items[i]
        require(split!="train" and plan=="".join(sorted(set(plan))) and
                set(plan)<=set(LETTERS[:4]),"student plan")
        ok = plan==goal
        covered = any(logs[k][i][2] for k in TEACHERS)
        v = [1,ok,len(plan),bool(set(plan)-set(goal)),bool(set(goal)-set(plan)),
             ok and not covered,covered and not ok,not plan]
        add(out,label(split,goal),v)
        add(out,"test",v)
    return out


async def execute(f,items,plans):
    matched = calls = 0
    for i,plan in enumerate(plans,LIMIT):
        goal = items[i][2]
        ledger = f.Books(i)
        names = tuple(TOOLS[LETTERS.index(v)] for v in plan)
        actor = f.actor(f.Script(names),ledger)
        result = await f.execute(actor)
        require(not result.interruptions and names==tuple(ledger.done),"tool order")
        require(result.final_output==str(sum(ledger.values[n] for n in names)),"student values")
        ok = ledger.verify(Check(tuple(TOOLS[LETTERS.index(v)] for v in goal)),result)
        require(ok==(goal==plan),"execution outcome")
        calls += len(ledger.done)
        matched += int(ok)
    return [len(plans),matched,calls]


def fit(items,x,logs,timing=True):
    require(x.shape[0]==len(items)==142 and np.isfinite(x).all(),"features")
    train = items[:LIMIT]
    observed = {k:v[:LIMIT] for k,v in logs.items()}
    query = x[LIMIT:]
    outputs,plans,removed,speed = {},{},{},{}
    def record(kind,pred,metadata):
        choices = decisions(pred)
        plans[kind] = choices
        metrics = summary(items,choices,logs)
        outputs[kind] = dict(coverage=metrics,plans=digest(choices),**metadata)
    for kind in SCHEMES:
        accepted = admitted(kind,train,observed)
        z,y = data(accepted,x)
        before,scores,err,_ = incremental(z,y,query,True)
        meta = dict(rows=len(z),distinct=len({i for i,k,p in accepted}))
        record(kind,scores,dict(**meta,prefix=digest(decisions(before)),error=err))
        if kind in NEURAL:
            record("bp_"+kind,bp(z,y,query),meta)
        if kind in ("both","first","all_both","twice_s","twice_q"):
            removed[kind] = {k:withdrawn(kind,train,observed,x,k) for k in TEACHERS}
        if timing and kind in ("both","gold"):
            speed[kind] = latency(z,y,query)
    base = census(items,logs)
    require(outputs["first"]["rows"]==base["train"][4] and
            outputs["both"]["rows"]==base["train"][1]+base["train"][2],"input counts")
    for obj in outputs.values():
        for name,row in obj["coverage"].items():
            require(row[1]==base[name][4]+row[5]-row[6],"covered changes")
    return dict(census=base,outputs=outputs,withdrawals=removed,ns=speed),plans


async def study(s,q,out):
    items,inputs,logs,locks = received(s,q)
    f = import_fixture()
    out.mkdir(mode=0o700)
    for mode in MODES:
        for feature in FEATURES:
            v,plans = fit(items,inputs[feature],logs[mode])
            for kind,choices in plans.items():
                trial = await execute(f,items,choices)
                obj = v["outputs"][kind]
                require(trial==obj["coverage"]["test"][:3],"student replay")
                obj["sdk"] = trial
            result = dict(mode=mode,feature=feature,width=inputs[feature].shape[1],
                          sources={k:locks[k]["traces"] for k in TEACHERS},
                          vectors={k:locks[k]["embeddings"] for k in TEACHERS},**v)
            name = "school_"+mode+"_"+feature+".json"
            b = body(result)+b"\n"
            (out/name).write_bytes(b)
            print(name,sha256(b).hexdigest(),len(b),flush=True)


if __name__=="__main__":
    asyncio.run(study(sys.argv[1],sys.argv[2],Path(sys.argv[3])))
