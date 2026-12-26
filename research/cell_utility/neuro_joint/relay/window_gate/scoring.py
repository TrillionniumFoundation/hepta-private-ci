"""Score the native scalar decisions while auditing the host accounting separately."""
from collections import Counter
from fractions import Fraction
import json
from pathlib import Path
import sys
from time import perf_counter_ns

import numpy as np

from prefix import DOMAINS
from ..fit import SEEDS
from ..model import check
from ..native_edit.native import Native
from ..reduction.range.codecs import contract
from ..teacher_transfer.fit import params
from ..teacher_transfer.streams import TEACHERS,inventory,target_rows
from ..task_mix.scoring import ORDERS,trial
from ..delayed_mix.ledger import UNIT,actual
from ..delayed_mix.replay import MODES,due
from .lock import HERE,PRIOR,bind
from .session import LIMIT,M,SLOT,WIDTH,Window


def play(kernel,expert,indices,mode,fetch):
    book = Window(kernel)
    audit,clock = Counter(debit=0,forfeit=0),Counter(feedback=0,settle=0)
    due_keys,answers,receipts = {},[],{}
    peak = 0
    def reconcile():
        liabilities = int(book.slots["upper"].sum())
        check(book.balance+liabilities+audit["debit"]+audit["expired"]+audit["forfeit"]==M//50
              and 0<=book.balance<=M,"conservation")
    def settle(i):
        for key in due_keys.pop(i,[]):
            record = book.acknowledge(key,fetch(key))
            for k in ("feedback","settle"):
                clock[k] += record.pop(k)
            receipts[key] = record["debit"]
            audit.update(record)
            reconcile()
    for i,ix in enumerate(indices):
        s,record = book.issue(i,expert[ix])
        peak = max(peak,book.outstanding())
        answers.append((s,record.pop("upper")))
        for k in ("route","project"):
            clock[k] += record.pop(k)
        audit.update(record)
        reconcile()
        receipt = due(i,mode)
        if receipt is not None:
            due_keys.setdefault(receipt,[]).append(i)
        settle(i)
    for t in sorted(due_keys):
        settle(t)
    count,total = book.close()
    audit.update(retired=count,expired=total)
    reconcile()
    check(len(receipts)+audit["retired"]==len(indices) and not book.outstanding(),"complete")
    audit.update(peak=peak,balance=book.balance,received=len(receipts))
    return answers,receipts,audit,dict(clock)


def evaluate(kernel,expert,y,ids,order,mode):
    tasks = np.unique(ids)
    indices = [np.flatnonzero(ids==k) for k in (tasks if order=="forward" else tasks[::-1])]
    answers,receipts,audit,clock = play(kernel,expert,indices,mode,lambda k:y[indices[k]])
    start = perf_counter_ns()
    metrics = []
    total,peak = Fraction(),None
    for key,(ix,(s,upper)) in enumerate(zip(indices,answers,strict=True)):
        q = expert[ix,-1]
        labels = y[ix]
        d = actual(s,q,labels)/UNIT
        check(d*M<=receipts.get(key,upper)<=upper,"conservative rounding")
        total += d
        check(total<=Fraction(1,50),"overspend")
        peak = total if peak is None else max(total,peak)
        metrics.append([np.mean((s-labels)**2),np.mean((s>.5)==labels),np.mean((q-labels)**2)])
    brier,hit,reference = np.mean(metrics,axis=0)
    check(abs(float(brier-reference)*len(indices)-float(total))<1e-10,"excess")
    clock["audit"] = perf_counter_ns()-start
    result = dict(brier=float(brier),hit=float(hit),reference=float(reference),rows=len(y),
                  max_prefix=float(peak),final=float(total),largest=max(map(len,indices)),**audit)
    return result,clock


def summarize(records,prior):
    def mean(k):
        return float(np.mean([v[k] for v in records]))
    check(all(v["received"]==prior["tasks"]["received"] and
              v["retired"]==prior["tasks"]["missing"] for v in records),"delivery")
    old = prior["scores"]
    check(abs(mean("reference")-old["reference"]["brier"])<1e-10,"reference")
    stats = {k:sum(v[k] for v in records) for k in ("rows","fallback","clipped","changed")}
    values = {k:mean(k) for k in ("brier","hit","final","reference")}
    book = {k:mean(k) for k in ("balance","expired","forfeit","debit")}
    return dict(**values,counts=stats,units=book,delta=mean("brier")-old["guard"]["brier"],
                hit_delta=mean("hit")-old["guard"]["hit"],
                max_prefix=max(v["max_prefix"] for v in records),
                peak=max(v["peak"] for v in records),largest=max(v["largest"] for v in records),
                received=records[0]["received"],retired=records[0]["retired"])


def gates(panels):
    rows = [v[o][m] for v in panels.values() for o in ORDERS for m in MODES]
    return dict(wins={o:{m:sum(v[o][m]["brier"]<v[o][m]["reference"] for v in panels.values())
                         for m in MODES} for o in ORDERS},
                peak=max(v["peak"] for v in rows),largest=max(v["largest"] for v in rows),
                max_brier_drift=max(abs(v["delta"]) for v in rows),
                max_hit_drift=max(abs(v["hit_delta"]) for v in rows),
                max_prefix=max(v["max_prefix"] for v in rows))


def score(hepta,archive,relay,reduction,compact,teacher,mix,clock_path):
    frozen,kernel,saved,constants,prior,data,states = bind(hepta,relay,reduction,compact,teacher,mix)
    check(frozen==json.loads((HERE/"frozen.json").read_text()),"binding")
    old = json.loads((PRIOR/"results.json").read_text())
    start = perf_counter_ns()
    core = Native()
    panels,clocks = {},{}
    for domain in DOMAINS:
        rows,roster,_ = inventory(archive,domain,False)
        check(roster==prior["inventory"][domain]["roster"],"roster")
        for target in TEACHERS:
            key = domain+"_"+target
            x,y,ids,_,_ = target_rows(rows[target],set())
            contract(x)
            experts = {}
            for seed in SEEDS:
                tag = f"{key}_{seed}"
                experts[seed],_,clocks[tag] = trial(core,states,data,tag,x,*params(saved,constants,seed))
            panels[key] = {}
            for order in ORDERS:
                output = {}
                for mode in MODES:
                    runs = []
                    for seed in SEEDS:
                        tag = f"{key}_{seed}"
                        row,clocks[tag][order+"_"+mode] = evaluate(kernel,experts[seed],y,ids,order,mode)
                        runs.append(row)
                    output[mode] = summarize(runs,old["panels"][key][order][mode])
                panels[key][order] = output
    log = dict(total=perf_counter_ns()-start,panels=clocks,build_twice=kernel.build_ns,
               checks=kernel.test_clock,timing=kernel.timing)
    Path(clock_path).write_text(json.dumps(log,sort_keys=True,indent=1))
    calls = sum(v[o][m]["counts"]["rows"] for v in panels.values() for o in ORDERS for m in MODES)
    check(calls==kernel.timing["calls"],"kernel coverage")
    return dict(identity=kernel.identity,calls=calls,panels=panels,gates=gates(panels),
                slot_bytes=SLOT.itemsize,slots=WIDTH,row_limit=LIMIT)


if __name__=="__main__":
    print(json.dumps(score(*sys.argv[1:]),sort_keys=True,indent=1,allow_nan=False))
