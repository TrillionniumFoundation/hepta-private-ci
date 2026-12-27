"""Predict from the current station's B and a visible roster. No C outcome input."""
from datetime import date
import json
from pathlib import Path
import sys

from threadpoolctl import threadpool_limits

from deferred_check import wire
from fremont_reference import recorded
from grow_learn import batch
from grow_numeric import Machine
from grow_stage import CONTROLS,PATHS,build,delta,encoded,features,start
from grow_temporal import predict,present
from hour_develop import FIXED
from hour_numeric import Kernel,actions,budget,scoring
from scale_audit import check
from settle_split_check import digest


def send(path,record):
    with path.open("xb") as f:
        f.write(wire(record))


def assigned(flags,visible):
    def active(stamp):
        return flags[4*int(date.fromisoformat(stamp[:10]).isoweekday()>5)+int(stamp[-2:])//6]
    return [s for s,x in visible if active(s)]


def regular(request,base,api,observed,teacher,cut,flags):
    days = scoring(request,list(FIXED.values()),base)
    sizes = [len(day) for day in days]
    fourth = [n//4 for n in sizes]
    plans = {}
    for i,label in enumerate(("X",*FIXED)):
        plans[label] = actions(days,fourth,lambda row:row[i])
    old = assigned(flags,request)
    alternative = budget(sizes,len(old),base)
    plans["old"] = old
    plans["same_X"] = actions(days,alternative,lambda row:row[0])
    plans["same_A16"] = actions(days,alternative,lambda row:row[1])
    root = api.compile([])
    fitted = batch(root,observed["full"])
    queries = present(request,cut,base)
    for mode,label in ((3,"M8"),(4,"M4")):
        plans[label] = predict(api,root,fitted,queries,mode)
    stamp = start()
    forecast = encoded(teacher,features(queries,request))
    by_stamp = dict(zip((q[0] for q in request),forecast,strict=True))
    boost = []
    for day,n in zip(queries,fourth,strict=True):
        seq = sorted((-by_stamp[t],t) for t,state,r,dev in day)
        boost.extend(sorted(s for _,s in seq[:n]))
    plans["boost"] = boost
    cost = delta(stamp)
    return plans,queries,dict(quarter=fourth,same=alternative),cost,digest(wire(forecast))


def execute(index,source,visible,base,api):
    report,values,clock = build(index,source,base,api)
    check(wire(report)==wire(recorded(f"grow_stage{index}.json")))
    check(visible["index"]==index and set(visible["requests"])<=set(report["prior"]))
    train,routes,controls,models = values
    orders = {}
    latency = {}
    for key,request in sorted(visible["requests"].items()):
        t = start()
        items,days,caps,timing,x = regular(request,base,api,train[key],models[key],train[key]["cut"],
                                         report["prior"][key]["flags"])
        elapsed = dict(ordinary=delta(t),boost=timing)
        for line,(route,stats) in controls.items():
            items[line] = predict(api,route,stats[key],days)
        for line in PATHS:
            t = start()
            before = api.calls["correct"]
            for i,(route,stats,entry) in enumerate(routes[line]):
                items[f"{line}{i}"] = predict(api,route,stats[key],days)
            elapsed[line] = delta(t)
            check(api.calls["correct"]-before==2*len(request)*len(routes[line]))
        lookup = {t:i for i,(t,v) in enumerate(request)}
        ids = {k:[lookup[s] for s in v] for k,v in items.items()}
        check(all(sorted(set(x))==x for x in ids.values()))
        orders[key] = dict(plans=ids,caps=caps,boost=x)
        latency[key] = elapsed
    return dict(stage=digest(wire(report)),requests=digest(wire(visible)),orders=orders,
                native=[dict(base.calls),dict(api.calls)]),dict(prepare=clock,action=latency)


def main(index,source,roster,native,learn,output,timer):
    visible = json.loads(Path(roster).read_bytes())
    check(all(len(row)==2 and isinstance(row[0],str) and type(row[1])==int
              for seq in visible["requests"].values() for row in seq))
    base,api = Kernel(Path(native)),Machine(Path(learn))
    try:
        with threadpool_limits(limits=1):
            outcome,clock = execute(int(index),Path(source),visible,base,api)
        send(Path(output),outcome)
        send(Path(timer),clock)
        return digest(wire(outcome))
    finally:
        api.close()
        base.close()


if __name__=="__main__":
    print(main(*sys.argv[1:]))
