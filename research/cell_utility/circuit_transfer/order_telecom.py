"""Previously fixed incident-group holdouts, assistant calls only."""
from collections import Counter
from hashlib import sha1
import json
from pathlib import Path
import sys
import numpy as np

import tele_data as td
from order_public import CLASSES,classify
from order_repeat import NAMES,GROUPS,check,evaluate,subsets
import order_backprop as bp
from order_repeat_run import reduce_rows,wire


def read(folder):
    entries = json.loads(Path(__file__).with_name("tele_sources.json").read_bytes())["objects"]
    samples = []
    inventory = []
    units = None
    names = set(td.ACTIONS[1:])
    outside = 0
    for record in entries:
        raw = (folder/record["name"]).read_bytes()
        check(len(raw)==record["bytes"] and sha1(b"blob %d\0"%len(raw)+raw).hexdigest()==record["git_blob"])
        data = json.loads(raw)
        ids = [v["id"] for v in data["tasks"]]
        here = {td.key(k):td.combo(k) for k in ids}
        if units is None:
            units = here
        check(units==here and len(units)==114)
        due = {(k,i) for k in ids for i in range(4)}
        rows = []
        count = Counter()
        for ep in data["simulations"]:
            due.remove((ep["task_id"],ep["trial"]))
            seq = tuple(c["name"] for m in ep["messages"] if m["role"]=="assistant"
                        for c in m.get("tool_calls") or [])
            names.update(seq)
            outside += sum(x not in td.ACTIONS[1:] for x in seq)
            if ep["reward_info"]["reward"]!=1:
                continue
            tag,_ = classify(ep)
            count[tag] += 1
            if tag in ("repeated","eligible"):
                rows.append((td.key(ep["task_id"]),seq))
        check(not due)
        inventory.append([count[x] for x in CLASSES])
        samples.append(rows)
    tags = sorted(names)
    encoded = [[(k,tuple(tags.index(x) for x in seq)) for k,seq in rows] for rows in samples]
    extra = dict(inventory=inventory,alphabet=len(tags),outside_calls=outside,
                 additional_types=len(names-set(td.ACTIONS[1:])))
    return units,encoded,extra


def groups(folder):
    units,examples,extra = read(folder)
    fold = {}
    for topic in td.TOPICS:
        parts = td.partition((units,None,None,None),topic)
        train,test = (set(parts.blocks[k]) for k in (0,2))
        check(not train&test)
        train_sets = [[seq for k,seq in data if k in train] for data in examples]
        for i,name in enumerate(NAMES):
            valid = [seq for k,seq in examples[i] if k in test]
            fold[topic+"/"+name] = (train_sets,i,valid)
    check(sum(len(test) for _,_,test in fold.values())==sum(map(len,examples)))
    return fold,extra


def report(folder):
    folds = {}
    clocks = {}
    split,meta = groups(folder)
    d = meta["alphabet"]
    for key,(train,h,valid) in split.items():
        banks = [x for i,x in enumerate(train) if i!=h]
        bank = [s for x in banks for s in x]
        check(bank)
        measure,c = evaluate(banks,valid)
        parts = subsets(train,h,valid)
        check(next(v for k,v in parts.items() if len(k)==3)[:5]==measure["conditional"]["all"])
        for seed in bp.SEEDS:
            metric,clock = bp.train(bank,valid,d,seed)
            for k in metric:
                label = f"bp_{seed}_{k}"
                measure[label] = metric[k]
                c[label] = clock[k]
        folds[key] = dict(training=[len(bank),sum(map(len,bank))],model=measure,parts=parts)
        clocks[key] = c
    totals = {method:reduce_rows(c[method] for c in clocks.values())
              for method in next(iter(clocks.values()))}
    return (dict(folds=folds,meta=meta,summary=overview(folds),live=False),
            dict(cpu_ns=clocks,total=totals,numpy=np.__version__,python=sys.version.split()[0]))


def overview(folds):
    out = {}
    for tag in (*td.TOPICS,"both"):
        vals = [x for k,x in folds.items() if tag=="both" or k.split("/")[0]==tag]
        stats = {label:{g:reduce_rows(v["model"][label][g] for v in vals) for g in GROUPS}
                 for label in vals[0]["model"]}
        gains = [z[1]-y[1] for v in vals for a,y in v["parts"].items() for b,z in v["parts"].items()
                 if set(a)<set(b) and len(b)==len(a)+1]
        out[tag] = dict(models=stats,edges=[sum(g>0 for g in gains),sum(g==0 for g in gains),
                                           sum(g<0 for g in gains),min(gains),max(gains)])
    return out


if __name__=="__main__":
    metrics,clock = report(Path(sys.argv[1]))
    print(wire(metrics),end="")
    print(wire(clock),end="",file=sys.stderr)
