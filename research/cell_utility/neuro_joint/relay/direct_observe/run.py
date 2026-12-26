"""Synthetic host approvals for pinned public episodes only. No network."""
from collections import Counter
from contextlib import closing
from hashlib import sha256
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

import numpy as np

from host import Controller,LEARN,SHADOW
from host.adapter.receiver import Endpoint
from prefix import ACTIONS,DOMAINS,Prefix,read,root,split,task_root
from stream_owner import require
from ..direct_moments.replay import delta,tick
from .measure import register,score
from .observer import Observation,Unregistered,compact


HERE = Path(__file__).resolve().parent
TEACHERS = ("gpt","claude","o4")
FILES = ("PLAN.md","PROOF.md","observer.py","measure.py","run.py","test_observer.py","test_measures.py",
         "../direct_moments/replay.py","../../../prefix.py","../../../inputs.json","../../../stream_owner.py",
         "../../../moments.py","../../../host/controller.py","../../../host/adapter/receiver.py",
         "../../../host/adapter/projection.py","../../../host/adapter/demo.py")


def lock():
    return {name:sha256((HERE/name).read_bytes()).hexdigest() for name in FILES}


def select(episodes,domain,keys):
    wanted = set(keys)
    rows = []
    for ep in episodes:
        key = task_root(domain,ep["task_id"])
        if key in wanted:
            rows.append((key,ep))
    require(Counter(k for k,_ in rows)=={k:4 for k in keys},"matching trials")
    return rows


def learn_audit(domain,episodes):
    """Build the cue-free moments independently from the selected public episodes."""
    total = np.zeros((2,65,65+len(ACTIONS[domain])),np.int64)
    for _,ep in episodes:
        if ep["reward_info"]["reward"]!=1:
            continue
        prefix = Prefix()
        previous = None
        for m in ep["messages"]:
            if m["role"]=="assistant":
                calls = m.get("tool_calls") or []
                y = ACTIONS[domain].index(calls[0]["name"]) if calls else 0
                if previous in ("tool","user"):
                    x = np.array((*prefix.before(previous),1),np.int64)
                    total[x[0],:,:65] += np.outer(x,x)
                    total[x[0],:,65+y] += x
                prefix.observe_action(y,len(calls)>1)
            previous = m["role"]
    return total


def stream(endpoint,episodes,teacher,profile,learn=False):
    start = tick()
    source = root(["direct-observe",endpoint.domain,teacher,profile])
    token = endpoint.grant(source,LEARN if learn else SHADOW,approved=True,until=100)
    mode = dict(learn=token) if learn else dict(shadow=token,expected=endpoint.host.version(source,token))
    ready = tick()
    results = []
    counts = Counter()
    for key,ep in episodes:
        channel = endpoint.start(source,root([teacher,key]),ep["trial"],**mode)
        observer = Observation(channel)
        hints = {}
        denied = None
        try:
            for i,event in enumerate(ep["messages"]):
                try:
                    hint = observer.push(i,lambda:compact(event),accepted=True)
                except Unregistered:
                    require(not learn and observer.done,"unexpected failure")
                    denied = i
                    counts["denied"] += 1
                    break
                if event["role"]=="user":
                    hints[i] = hint
            if denied is None:
                terminal = observer.finish(len(ep["messages"]),lambda:ep["reward_info"]["reward"]==1,accepted=True)
                require(terminal in (("learned","failed") if learn else ("observed",)),"outcome")
                counts[terminal] += 1
            if learn:
                require(all(v is None for v in hints.values()),"unauthorized advice")
            else:
                results.append((denied,hints))
            counts["episodes"] += 1
            counts["bytes"] += observer.octets
            counts["frames"] += observer.frames
            counts["parallel"] += observer.parallel
            counts["max_bytes"] = max(counts["max_bytes"],observer.maximum)
        finally:
            observer.abort()
    end = tick()
    return results,dict(counts),dict(approval=delta(start,ready),stream=delta(ready,end)),source


def study(folder,archive,domain,phase):
    start = tick()
    tasks,all_gpt = read(archive,domain,"gpt")
    train,held = split(tasks)
    support = train[:8]
    require(len(support)==8 and set(train).isdisjoint(held),"tasks")
    rows = select(all_gpt,domain,support)
    complete = {k:k for k in ACTIONS[domain][1:]}
    subset = register((ep for _,ep in rows),complete)
    manifest = dict(support=root(support),held=root(held),full=len(complete),subset=len(subset),
                    registry=root(subset),overlap=0,held_tasks=len(held))
    panels,times = {},{}
    with closing(Controller(Path(folder)/domain,domain,clock=lambda:1,create=True)) as host:
        limited = Endpoint(host,subset)
        full = Endpoint(host,complete)
        init = tick()
        _,training,clocks,owner = stream(limited,rows,"gpt","training",True)
        training_end = tick()
        _,revision,actual,version = host._store._read()
        require(np.array_equal(actual,learn_audit(domain,rows)),"training audit")
        require(revision==training["learned"],"terminal versions")
        training.update(after_user=int(actual[0,64,64]),after_tool=int(actual[1,64,64]),revision=revision)
        ready = tick()
        for idx,teacher in enumerate(TEACHERS):
            cycle = tick()
            if teacher=="gpt":
                events = all_gpt
            else:
                roster,events = read(archive,domain,teacher)
                require(tasks==roster,"teacher tasks")
            selected = select(events,domain,held)
            runs,counters,timings = {},{},{}
            begin = tick()
            controls = [("full",full),("limited",limited)]
            if (idx+phase)%2:
                controls.reverse()
            for name,endpoint in controls:
                runs[name],counters[name],timings[name],_ = stream(endpoint,selected,teacher,name)
                require(host._store._read()[-1]==version,"evaluation changed learning")
            end = tick()
            outcome = score(selected,runs["full"],runs["limited"],subset)
            require(counters["limited"].get("denied",0)==outcome["counts"].get("rejected",0),"censoring")
            panels[teacher] = dict(outcome,profiles=counters)
            times[teacher] = dict(order=list(runs),load=delta(cycle,begin),audit=delta(end,tick()),**timings)
        before = tick()
        require(host.withdraw(owner)==1 and not host._store._read()[2].any(),"withdrawal")
    audit = dict(init=delta(start,init),training=clocks,train_audit=delta(training_end,ready),panels=times,
                 withdrawal=delta(before,tick()),total=delta(start,tick()))
    return dict(manifest=manifest,training=training,panels=panels,withdrawn=True),audit


def run(archive,clock,phase):
    start = tick()
    source = lock()
    require(source==json.loads((HERE/"source.json").read_bytes()),"lock")
    require(phase in ("0","1"),"counterbalance")
    records,times = {},{}
    with TemporaryDirectory() as folder:
        for i,domain in enumerate(DOMAINS):
            records[domain],times[domain] = study(folder,archive,domain,int(phase)+i)
    times["total"] = delta(start,tick())
    Path(clock).write_text(json.dumps(times,sort_keys=True,indent=1))
    success = all(p["pass_panel"] for d in records.values() for p in d["panels"].values())
    return dict(source=source,domains=records,success=success)


if __name__=="__main__":
    value = lock() if len(sys.argv)==1 else run(*sys.argv[1:])
    print(json.dumps(value,sort_keys=True,indent=1,allow_nan=False))
