from contextlib import closing
from hashlib import sha256
from fractions import Fraction
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

import numpy as np

from host import Controller
from host.adapter.receiver import Endpoint
from prefix import ACTIONS,DOMAINS,Prefix,read,root,split
from stream_owner import heads,require
from ..direct_observe.measure import register
from ..direct_observe.run import TEACHERS,delta,learn_audit,select,stream,tick
from ..direct_registry.catalog import METRICS,at,choose,groups,masses,masks,prepare,ratio,results,zeta
from ..direct_registry.run import HERE as PREVIOUS,lock as prior
from .path import describe,select_paths


HERE = Path(__file__).resolve().parent
FILES = ("PLAN.md","PROOF.md","run.py","path.py","test_path.py","test_tables.py","../direct_observe/test_measures.py",
         "../direct_registry/source.json","../direct_registry/results.json")


def lock():
    require(prior()==json.loads((PREVIOUS/"source.json").read_bytes()),"previous lock")
    return {name:sha256((HERE/name).read_bytes()).hexdigest() for name in FILES}


def replay(domain,episodes,readout):
    # Offline full-registry reference on the pinned simulations, no host permissions inferred.
    outputs = []
    for _,ep in episodes:
        prefix = Prefix()
        values = {}
        for i,event in enumerate(ep["messages"]):
            role = event["role"]
            if role=="user":
                require(not event.get("tool_calls"),"user invocation")
                x = np.array((*prefix.before("user"),1),dtype=np.int64)
                scores = readout@x
                best = np.flatnonzero(scores==scores.max())
                values[i] = int(best[0]) if len(best)==1 else None
            elif role=="assistant":
                calls = event.get("tool_calls") or []
                require(all(c["requestor"]=="assistant" for c in calls),"unsupported caller")
                y = ACTIONS[domain].index(calls[0]["name"]) if calls else 0
                prefix.observe_action(y,len(calls)>1)
            else:
                require(role=="tool" and event["requestor"]=="assistant","role")
        outputs.append((None,values))
    return outputs


def table(domain,episodes,weights,bits):
    start = tick()
    outputs = replay(domain,episodes,weights)
    ready = tick()
    records = prepare(episodes,bits,outputs)
    histogram,denom = masses(records)
    data = zeta(histogram,len(bits))
    return histogram,data,denom,dict(episodes=len(episodes),targets=sum(r[2] for r in records),
                                     user_inputs=sum(len(v) for _,v in outputs)),dict(
                                     readout=delta(start,ready),mass_and_transform=delta(ready,tick()))


def paths(info,rank):
    ordered = [rank[i] for i in range(1,len(rank)+1)]
    result = {k:v["path"] for k,v in info.items()}
    result.update({name:[d[name] for d in ordered] for name in ("official","frequent")})
    result.update({k+"_static":v["static"] for k,v in info.items() if k in ("rows","correct")})
    require(result["rows_static"]==[d["chosen"] for d in ordered],"prior coverage optimization")
    return result


def compare(data,denom,orders,primary,static):
    records,correct = {},{}
    k = len(orders["rows"])
    scale = k*denom[3]
    for name,order in orders.items():
        sums = [sum(row[mask] for mask in order) for row in data]
        values = [at(data,denom,mask) for mask in order]
        records[name] = dict(half=values[primary-1],
                             mean=ratio(sums,[k*v for v in denom]),
                             trace=[[v["rows"],v["charged"]] for v in values])
        correct[name] = sums[3]
    uniform = [static[i]["policies"]["uniform"] for i in range(1,k+1)]
    bags = groups(k)[1:]
    expectation = {}
    for name,row,d in zip(METRICS,data,denom,strict=True):
        expectation[name] = sum(Fraction(sum(row[s] for s in bag),len(bag)*d*k) for bag in bags)
    expectation["charged"] = 1-expectation["correct"]
    records["uniform"] = dict(half=uniform[primary-1],
                              mean={key:float(v) for key,v in expectation.items()},
                              trace=[[v["rows"],v["charged"]] for v in uniform])
    margins = {key:(correct[key]-correct["correct"])/scale for key in ("rows","frequent")}
    passed = all(v<0 for v in margins.values())
    bounds = {}
    for name,idx in (("rows",1),("correct",3)):
        diagnostic = describe(data[idx],denom[idx])
        bounds[name] = {k:diagnostic[k] for k in ("mean","upper","gap","drops")}
    return dict(records=records,margins=margins,passed=passed,hindsight=bounds)


def study(archive,domain,folder,old):
    start = tick()
    tasks,gpt = read(archive,domain,"gpt")
    train,held = split(tasks)
    support,calibration = train[:8],train[8:]
    previous = old["manifest"]
    require([root(x) for x in (support,calibration,held)]==
            [previous[k] for k in ("support","calibration","held")],"split")
    bits = masks(ACTIONS[domain][1:])
    k = len(bits)
    rows = select(gpt,domain,support)
    registry = register((ep for _,ep in rows),bits)
    with closing(Controller(Path(folder)/domain,domain,clock=lambda:1,create=True)) as host:
        _,trained,_,source = stream(Endpoint(host,registry),rows,"gpt","training",True)
        reference = learn_audit(domain,rows)
        require(trained==old["training"] and np.array_equal(host._store._read()[2],reference),"fit")
        weights = np.array(heads(reference)["after_user"],np.int64)
        ready = tick()
        training,audits,times = [],{},{}
        full = {}
        for t in TEACHERS:
            if t=="gpt":
                episodes = gpt
            else:
                roster,episodes = read(archive,domain,t)
                require(roster==tasks,"roster")
            full[t] = episodes
            hist,values,d,audits[t],times[t] = table(domain,select(episodes,domain,calibration),weights,bits)
            training.append((values,d))
            if t=="gpt":
                ranking = choose(hist,values,k)
                require(all(rank[name]==old["choices"][str(b)][name]["mask"]
                            for b,rank in ranking.items() for name in rank),"earlier decisions")
        measured = tick()
        decisions = select_paths(training)
        orders = paths(decisions,ranking)
        locked = tick()
        scored,clocks = {},{}
        for teacher in TEACHERS:
            hist,values,d,audit,cost = table(domain,select(full[teacher],domain,held),weights,bits)
            prior_row = old["panels"][teacher]
            static = results(hist,values,d,ranking,k)
            require({str(b):v for b,v in static.items()}==prior_row["policies"],"all static budgets")
            require(at(values,d,previous["old_mask"])==prior_row["prior"],"earlier receiver")
            scored[teacher] = dict(compare(values,d,orders,previous["primary"],static),audit=audit)
            clocks[teacher] = cost
        require(host.withdraw(source)==1 and not host._store._read()[2].any(),"withdraw")
    info = dict(manifest=previous,calibration=audits,decisions=decisions,orders=orders,panels=scored)
    clock = dict(fit=delta(start,ready),calibration=delta(ready,measured),solve=delta(measured,locked),
                 calibration_cost=times,held_cost=clocks,evaluation=delta(locked,tick()))
    return info,clock


def run(archive,clock):
    start = tick()
    source = lock()
    require(source==json.loads((HERE/"source.json").read_bytes()),"source")
    old = json.loads((PREVIOUS/"results.json").read_bytes())
    require(old["source"]==prior(),"previous")
    data,times = {},{}
    with TemporaryDirectory() as folder:
        for d in DOMAINS:
            data[d],times[d] = study(archive,d,folder,old["domains"][d])
    success = all(p["passed"] for v in data.values() for p in v["panels"].values())
    times["total"] = delta(start,tick())
    Path(clock).write_text(json.dumps(times,sort_keys=True,indent=1))
    return dict(source=source,domains=data,success=success)


if __name__=="__main__":
    v = lock() if len(sys.argv)==1 else run(*sys.argv[1:])
    print(json.dumps(v,sort_keys=True,allow_nan=False,separators=(",",":")))
