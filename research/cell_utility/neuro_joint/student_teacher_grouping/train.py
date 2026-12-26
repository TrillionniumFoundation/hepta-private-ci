"""Blind allocation and native reductions. Conditions enter only the simulator and controls."""
from hashlib import sha256
import json
from pathlib import Path
import platform
import sys
from time import perf_counter_ns

import numpy as np
import scipy

from . import capacity as a,neighbors as m

n,d,t,check = m.n,m.d,m.d.t,m.check
HERE = Path(__file__).parent
FIT = dict(all="all",first="last",last="first")
FILES = ("PLAN.md","train.py","capacity.py","neighbors.py","test_capacity.py","test_neighbors.py","test_train.py",
         "../student_teacher_sharing/selection.json","../student_teacher_sharing/train.py",
         "../student_teacher_sharing/devices.py","../student_teacher_sharing/native.py",
         "../student_teacher_sharing/aggregate.hepta")


def identity():
    return {k:sha256((HERE/k).read_bytes()).hexdigest() for k in FILES}


def prior():
    seal = json.loads((m.base.HERE/"selection.json").read_bytes())
    check(seal["files"]==m.base.identity())
    raw = (t.HERE/"seed.txt").read_bytes()
    selection = json.loads((t.HERE/"selection.json").read_bytes())
    check(sha256(raw).hexdigest()==selection["seed"])
    return t.parse(raw),seal


def split(sequence):
    check(sorted(sequence)==list(range(48)))
    return tuple(tuple(sequence[j:j+16]) for j in (0,16,32))


def route(evidence,paths):
    # Tables are indexed by pre-shuffled opaque tickets, never by source, law or stream identifier.
    permutations = m.orders()
    allocation,certificates = {},{}
    for view,features in evidence.items():
        choice,best,report = a.optimize([features[j] for j in permutations[0]])
        prices = []
        central = []
        for order in permutations:
            grouped,witness = a.locate([features[j] for j in order],choice,best)
            prices.append(witness)
            central.append(tuple(tuple(order[j] for j in members) for members in grouped))
        certificates[view] = dict(report,duals=prices)
        models = allocation[view] = dict(central=central)
        for signal in m.SIGNALS:
            for stage in m.STAGES:
                models[f"{signal}_{stage}"] = [split(paths[view,signal,j,stage]) for j in range(16)]
        check(models["both_0"]==models["request_0"]==[split(order) for order in permutations])
    return allocation,certificates


def reduction(model_rows,groups,length,kernel,requests):
    members = [None]*m.COUNT
    leaders = []
    points = 0
    for k,group in enumerate(groups):
        check(len(group)==16)
        data = kernel.aggregate([model_rows[ticket] for ticket in group])
        requests.append((group,data))
        pick = n.winner(data)
        points += data[pick]-10*length*len(group)
        leaders.append(pick)
        for ticket in group:
            check(members[ticket] is None)
            members[ticket] = k
    check(all(v is not None for v in members))
    return dict(members=bytes(members).hex(),leaders=leaders,points=points)


def choices(sheet):
    return tuple(sheet["leaders"][j] for j in bytes.fromhex(sheet["members"]))


def deploy(evidence,allocation,kernel,binary):
    records,rust,locals_ = {},{},{}
    handles = m.order_map()
    for view,panels in allocation.items():
        model_rows = evidence[FIT[view]]
        width = 128 if view=="all" else 64
        requests = []
        local = []
        for ticket,row in enumerate(model_rows):
            out = kernel.aggregate([row])
            requests.append(((ticket,),out))
            local.append(n.winner(out))
        locals_[view] = bytes(local).hex()
        # Deliberately labeled baselines are constructed only after all blind allocations.
        known = m.base.permutations()
        reference = {s:[split([handles.index(tick) for tick in known[s]])] for s in ("homogeneous","mixed")}
        batches = records[view] = {}
        for name,sets in {**panels,**reference}.items():
            batches[name] = [reduction(model_rows,groups,width,kernel,requests) for groups in sets]
        rust[view] = n.rust(binary,model_rows,requests)
    return records,locals_,rust


def verify(evidence,old,seed,records,local):
    handles = m.order_map()
    def installed(text):
        plain = bytes.fromhex(text)
        return tuple(plain[j] for j in handles)
    check(tuple(bytes.fromhex(local["all"]))==installed(old["local"]["128"]))
    prior_groups = old["choices"]["per_128"]["16"]
    for label,source in prior_groups.items():
        record = records["all"]["request_0"][int(label.split("_")[1])] if label.startswith("random_") else records["all"][label][0]
        check(choices(record)==installed(source))
    # Full-authorization replay is independent of the device's single-bit decoder.
    for ticket,slot in enumerate(handles):
        condition,index = d.source(slot)
        learner = d.i.c.Learner()
        for j,world in enumerate(t.s.stream(seed,condition,index,128),1):
            learner.feedback(d.i.c.probe(t.s.Device(world,True),True))
            if j in (64,128):
                ref = tuple(s+10*j for s in learner.scores[:n.ARMS])
                check(evidence["first" if j==64 else "all"][ticket]==ref)
    return dict(cold=48*2,groups=len(prior_groups),local=48)


def run(chain,hepta,compiler,binary):
    files = identity()
    seed,previous = prior()
    check(sha256(binary.read_bytes()).hexdigest()==previous["rust_binary"])
    start = perf_counter_ns()
    model = d.frozen()
    setup = perf_counter_ns()
    evidence,paths,wire = m.run(seed,model)
    transfers = perf_counter_ns()
    allocation,certificates = route(evidence,paths)
    assigned = perf_counter_ns()
    with n.compile_hia(chain,hepta,compiler) as kernel:
        check(kernel.info==previous["hia"])
        records,locals_,rust = deploy(evidence,allocation,kernel,binary)
    native = perf_counter_ns()
    audit = verify(evidence,previous,seed,records,locals_)
    finish = perf_counter_ns()
    check(files==identity() and kernel.calls==sum(v["vectors"] for v in rust.values()))
    return (dict(files=files,environment=dict(scipy=scipy.__version__,numpy=np.__version__,python=platform.python_version()),
                 traffic=wire,groups=records,local=locals_,certificates=certificates,audit=audit,
                 native=dict(hia=kernel.info,rust_binary=previous["rust_binary"],vectors=kernel.calls,rust=rust)),
            dict(total=finish-start,setup=setup-start,processes_and_transfers=transfers-setup,
                 allocation=assigned-transfers,native_and_checks=native-assigned,
                 hia_only=kernel.ticks,cold=finish-native))


if __name__=="__main__":
    report,times = run(*map(Path,sys.argv[1:5]))
    if len(sys.argv)>5:
        with Path(sys.argv[5]).open("x") as handle:
            json.dump(times,handle,sort_keys=True,indent=2)
            handle.write("\n")
    print(json.dumps(report,sort_keys=True,indent=2,allow_nan=False))
