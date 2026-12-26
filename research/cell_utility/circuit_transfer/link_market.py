"""Registered replication and data support checks without overriding the null run."""
from collections import Counter
from hashlib import sha256
from itertools import chain,product
import json
from pathlib import Path
import sys

from flight_env import Judge,pinned
from link_calendar import panel
from link_study import (CABINS,HERE,MODES,N,Environment,adaptive,calibrate,check,dump,evaluate,
                        fingerprint,fixed,rank,routes,split)

MARKET="68d8d7730c048cd35230343e383fbd0491d54cb64c0dcb0a5be7b8553987b400"
DAYS=tuple(range(16,28,2))


def status(folder):
    data=json.loads(pinned(folder,"db.json"))["flights"]
    slots=[sum(f["dates"]["2024-05-%02d"%t]["status"]=="available" for f in data.values())
           for t in range(1,31)]
    check(slots==[0]*15+[300]*15,"availability")
    return slots


def groups(env,folder):
    check(sha256((HERE/"LINK_MARKET_PLAN.md").read_bytes()).hexdigest()==MARKET,"replication")
    _,exposed=routes(folder)
    train,held=split(env.airports,exposed)
    def cases(pairs):
        items=[(*d,t,c,n) for p in pairs for d,t,c,n in product((p,p[::-1]),DAYS,CABINS,(5,6))]
        check(len(set(items))==72*len(pairs),"requests")
        return sorted(items,key=rank)
    calibration,panels=cases(train),[cases(held[j::4]) for j in range(4)]
    check(all(len(x)==N for x in panels) and len(calibration)==2*N,"folds")
    return calibration,panels


def supported(row):
    return 0<row["improvable"]<row["opportunities"]


def main(folder,out):
    out.mkdir()
    def save(name,data):
        raw=dump(data)
        with (out/name).open("xb") as f:
            f.write(raw)
        return sha256(raw).hexdigest()
    env=Environment(folder)
    slots=status(folder)
    train,panels=groups(env,folder)
    cal=calibrate(folder,env,train)
    costs=Counter()
    files={}
    gates={}
    for order,seed in product(("forward","reverse"),range(2)):
        cohort=panels if order=="forward" else [q[::-1] for q in panels]
        tag=order+"_"+str(seed)
        outcome={}
        for kind in ("always","cut",*MODES):
            r=(adaptive(folder,env,cohort,kind,seed) if kind in MODES else
               fixed(folder,env,cohort,cal["parameters"],kind))
            outcome[kind]=r
            row=r["total"]
            costs.update({k:row[k] for k in ("n","calls","reference","bytes","pulls","draws")})
            print(tag,kind,row["ok"],row["calls"],row["net"],flush=True)
        verdict=evaluate(outcome)
        for shard in range(4):
            for k in ("mandatory","opportunities","improvable"):
                check(len({r["parts"][shard][k] for r in outcome.values()})==1,"identical support")
        enough=all(map(supported,[cal["source"],*outcome["always"]["parts"]]))
        gates[tag]=dict(metrics=verdict,supported=enough,qualified=enough and verdict["passed"])
        for suffix,names in (("regular",("always","cut",*MODES[:4])),("other",MODES[4:])):
            name="market_"+tag+"_"+suffix+".json"
            files[name]=save(name,{k:outcome[k] for k in names})
    env.unchanged()
    check(env.calls==[0,cal["source"]["calls"]+costs["calls"]],"environment")
    judge=Judge(folder)
    sensitivity=dict(train=panel(judge,train),test=panel(judge,chain.from_iterable(panels)))
    pins={s:sha256((HERE/s).read_bytes()).hexdigest() for s in (
        "link_study.py","link_market.py","link_calendar.py","link_state.py","flight_env.py",
        "paid_policy.py","paid_study.py","flex_data.py")}
    save("market_result.json",dict(code=pins,plan=MARKET,availability=slots,calendar=sensitivity,
                                  calibration=cal,cohort=fingerprint(panels),gates=gates,
                                  files=files,costs=dict(costs),simulator_calls=env.calls[1]))


if __name__=="__main__":
    main(*map(Path,sys.argv[1:]))
