"""Seal matched successful labels, with every phase using the same supervision budget."""
from hashlib import sha256
import json
from pathlib import Path
import sys

from prefix import DOMAINS,root
from . import adapter as h, cell

FILES = ("PLAN.md","adapter.py","cell.py","train.py","test_train.py",
         "../student_teacher_lift/gateway.py","../student_teacher_stream/train.py",
         "../student_teacher_stream/lock.json","../../student/search/host.py",
         "../../host/controller.py","../../host/adapter/receiver.py",
         "../../host/adapter/projection.py","../../host/adapter/replay.py",
         "../../host/adapter/demo.py","../../prefix.py","../../inputs.json")


def paired(groups,domain,count):
    lessons = []
    for key,owner,records in groups:
        if not all(records):
            count["excluded_companion_slots"] += 1
            continue
        depth = min(len(r.actions) for r in records)
        count["alignment_surplus"] += sum(len(r.actions)-depth for r in records)
        uid = root(["post-tool-matched-1",domain,*key])
        for i in range(depth):
            observations = tuple((r.actions[i].bucket,r.actions[i].truth) for r in records)
            lessons.append((i,uid,owner,observations))
    choices = sorted(lessons)
    count["aligned_available"] = len(choices)
    return choices


def fit(lessons,budget,counts):
    approved = lessons[:budget]
    counts["label_budget"] = budget
    counts["matched_slots_used"] = len({k for _,k,_,_ in approved})
    counts["owners_used"] = len({n for _,_,n,_ in approved})
    counts["max_within_slot_ordinal"] = 1+max(i for i,_,_,_ in approved)
    records = [z for _,_,_,z in approved]
    singles = [cell.cell(row[i] for row in records) for i in range(3)]
    models = []
    for offset in range(3):
        ordered = [((i+offset)%3,row[(i+offset)%3]) for i,row in enumerate(records)]
        local = [cell.cell(z for t,z in ordered if t==j) for j in range(3)]
        packets = [cell.WIRE.pack(*v) for v in local]
        replicas = [cell.WIRE.unpack(v) for v in packets]
        original = cell.cell([z for _,z in ordered])
        half = cell.cell([z for _,z in ordered[:budget//2]])
        h.check(cell.merge(replicas)==cell.merge(replicas[::-1])==original)
        h.check(all(sum(v)==budget//3 for v in replicas))
        models.append(dict(central=original,half=half,shards=replicas))
    h.check(cell.merge(singles)==cell.merge([model["central"] for model in models]))
    counts["count_payload_per_phase"] = 3*cell.WIRE.size
    counts["raw_pair_bytes_per_phase"] = budget
    return dict(single=singles,mixed=models)


def run(repo):
    tick = h.now()
    seals = {p:sha256((h.HERE/p).read_bytes()).hexdigest() for p in FILES}
    inventory,available,runtime = {},{},{}
    for domain in DOMAINS:
        when = h.now()
        groups,items = h.replay(repo,domain,True,lambda x:None)
        available[domain] = paired(groups,domain,items)
        inventory[domain] = items
        runtime[domain] = h.elapsed(when)
    budget = min(map(len,available.values()))//6*6
    h.check(0<budget<=65535)
    when = h.now()
    models = {d:fit(available[d],budget,inventory[d]) for d in DOMAINS}
    record = dict(budget=budget,accounts=inventory,sources=seals,tables=models)
    runtime.update(learn=h.elapsed(when),total=h.elapsed(tick))
    return record,runtime


if __name__=="__main__":
    h.check(len(sys.argv)==3)
    results,timing = run(Path(sys.argv[2]))
    with Path(sys.argv[1]).open("x") as f:
        print(json.dumps(timing,sort_keys=True,indent=2),file=f)
    print(json.dumps(results,sort_keys=True,indent=2))
