"""Explicit public host callbacks. The other process cannot choose a tool or read row paths."""
from collections import defaultdict
from hashlib import sha256
import json
from pathlib import Path
import sys
from time import perf_counter_ns as clock

import numpy as np

from compact import development, moments, q24, solve
from on_trial import table
from pipe_host import Host
from pipe_model import Op
from pipe_native import build, connect
from prefix import (ACTIONS, DOMAINS, HERE, History, encode, file_bytes, partition,
                    project, require)

PRIOR = "b0132b6f924cf8de8f01d67a931bf13a9321c1fed7accb6fee3c029e13b5b2f0"
PROGRAMS = ("PIPE_PLAN.md","pipe_model.py","pipe_native.py","pipe_host.py","pipe_replay.py",
            "bounded_head.hepta","sparse_counts.hepta","native_head.py","count_gate.py",
            "compact.py","prefix.py","sources.json")


def examples(root,d):
    files = json.loads((HERE/"sources.json").read_bytes())["objects"]
    f = [r for r in files if f"_{d}_" in r["name"]][2]
    source = json.loads(file_bytes(root,f))
    cuts = partition(d,{x["id"] for x in source["tasks"]})
    batch = []
    for e in source["simulations"]:
        g,phase = cuts[e["task_id"]]
        if phase=="train":
            batch.append((g,e["trial"],e))
    require(len(batch)==len({(g,u) for g,u,_ in batch}),"unique")
    return sorted(batch)


def next_steps(host,key,d,cols,episode):
    history = History()
    for event in episode["messages"]:
        if event["role"]!="assistant":
            history.context(event)
            continue
        context = history.before()
        if context is not None:
            bits = encode(context)[cols]
            response = host.before(key,bits)
        # Only after the callback returns does the demonstrator reveal this label.
        calls = event.get("tool_calls") or []
        name = calls[0]["name"] if calls else None
        label = ACTIONS[d].index(name if name else "reply")
        parallel = len(calls)>1
        history.observe(label,parallel)
        if context is not None:
            if calls:
                host.observed(key,method="tools/call",name=name)
            else:
                host.observed(key)
            yield bits,response,label,parallel


def grouped(items):
    scores = []
    for group in sorted(items):
        pred = np.asarray(items[group])
        scores.append(table(pred[:,0],[pred[:,1],pred[:,2]]))
    return scores


def metric(groups):
    return [sum((z[2][j][0]+z[2][j][1])/(z[0]+z[1]) for z in groups)/len(groups)
            for j in range(2)]


def target(episode,d,cols):
    rows = list(project(episode,d))
    x = np.stack([encode(channels)[cols] for _,channels,_ in rows])
    x = np.column_stack((x,np.ones(len(x),np.uint8)))
    y = np.asarray([code for _,_,code in rows])
    return x,y


def run(libs,d,cols,prior,runs,ref,width,reverse,partial):
    generation = 0
    state = prior.copy()
    origin = q24(solve(state))
    ready = sha256(origin.tobytes()).digest()
    initial = ready
    cache = {}
    stats,first = defaultdict(list),defaultdict(list)
    digest = sha256()
    multi = predictions = eligible = 0
    with connect(d,cols,prior,libs) as pipe:
        host = Host(d,pipe)
        require(pipe.send(Op.INSPECT)==(0,255,initial),"initial")
        start = clock()
        for offset in range(0,len(runs),width):
            batch = dict(enumerate(runs[offset:offset+width],offset+1))
            views = {}
            saved = defaultdict(list)
            frozen = q24(solve(state))
            for key,(_,_,episode) in batch.items():
                require(host.start(key,may_predict=True)==(generation,ready),"frozen")
                views[key] = next_steps(host,key,d,cols,episode)
            # Interleave one visible position per outstanding trial per round.
            while views:
                for key,it in list(views.items()):
                    row = next(it,None)
                    if row is None:
                        del views[key]
                        continue
                    saved[key].append(row)
            expectations = {}
            for key,(g,trial,episode) in batch.items():
                x,y = target(episode,d,cols)
                produced,z,labels,multis = zip(*saved[key],strict=True)
                require(np.array_equal(np.stack(produced),x[:,:-1]) and np.array_equal(labels,y),
                        "host projection")
                require(np.array_equal((x@frozen).argmax(axis=1),z),"individual prediction")
                triples = list(zip(y.tolist(),(x@origin).argmax(axis=1).tolist(),z,strict=True))
                stats[g].extend(triples)
                if trial==0:
                    first[g].extend(triples)
                digest.update(bytes(z))
                multi += sum(multis)
                predictions += len(y)
                expectations[key] = x,y
                require(host.finish(key,success=None,granted=False)==(generation,ready),"pending")
            for key in sorted(batch,reverse=reverse):
                group,_,episode = batch[key]
                success = episode["reward_info"]["reward"]==1
                grant = not partial or group%3!=0
                if success and grant:
                    x,y = expectations[key]
                    delta = moments(x,y,len(ACTIONS[d]))
                    state += delta
                    cache[key] = delta
                    eligible += len(y)
                    generation += 1
                    ready = sha256(q24(solve(state)).tobytes()).digest()
                require(host.finish(key,success=success,granted=grant)==(generation,ready),"close")
        live = clock()-start
        train = ready.hex()
        require(not host.pending and train==ref["q24"] and len(cache)==ref["accepted_trials"] and
                eligible==ref["accepted_rows"]==host.label_bytes, "learned")
        all_rows,first_rows = grouped(stats),grouped(first)
        if width==1:
            require(all_rows==ref["all"] and first_rows==ref["first"],"serial metrics")
        start = clock()
        for key,delta in reversed(list(cache.items())):
            state -= delta
            generation += 1
            ready = sha256(q24(solve(state)).tobytes()).digest()
            require(host.forget(key)==(generation,255,ready),"withdraw")
        rollback = clock()-start
        require(ready==initial and np.array_equal(state,prior),"restore")
    return dict(trials=len(runs),accepted=len(cache),labels=eligible,prefixes=predictions,
                multi=multi,accepted_q24=train,initial_q24=initial.hex(),restored=True,
                withdrawal=len(cache),prediction_sha256=digest.hexdigest(),all=metric(all_rows),
                first=metric(first_rows),to_worker=pipe.sent,to_host=pipe.received,
                ns=dict(stream_check=live,rollback_check=rollback))


def main(root,*paths):
    old = (HERE/"attribution.json").read_bytes()
    require(sha256(old).hexdigest()==PRIOR,"serial reference")
    baseline = json.loads(old)
    info = dict(serial=PRIOR,native={},
                sources={p:sha256((HERE/p).read_bytes()).hexdigest() for p in PROGRAMS})
    with build(*paths,info["native"]) as libs:
        for d in DOMAINS:
            cols,train,_ = development(root,d)
            prior = train.subset(train.teacher<2)
            start = moments(prior.x,prior.y,prior.actions)
            runs = examples(root,d)
            info[d] = {}
            for name in ("full","restricted"):
                info[d][name] = {}
                for width in (1,8,32):
                    one = run(libs,d,cols,start,runs,baseline[d][name],width,False,name=="restricted")
                    times = [one.pop("ns")]
                    if width>1:
                        other = run(libs,d,cols,start,runs,baseline[d][name],width,True,
                                    name=="restricted")
                        times.append(other.pop("ns"))
                        require(one==other,"completion order")
                    info[d][name][width] = dict(one,ns=times)
    print(json.dumps(info,indent=2,sort_keys=True))


if __name__=="__main__":
    main(*(Path(x).resolve() for x in sys.argv[1:]))
