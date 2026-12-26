"""Replay every frozen decision and compare both bounded devices after each transition."""
from collections import Counter
from fractions import Fraction
import json
from pathlib import Path
import sys
from time import perf_counter_ns

import numpy as np

from prefix import DOMAINS,root
from ..delayed_mix.ledger import UNIT,actual
from ..delayed_mix.replay import MODES,due
from ..fit import SEEDS
from ..model import check
from ..native_edit.native import Native
from ..reduction.range.codecs import contract
from ..task_mix.scoring import ORDERS,trial
from ..teacher_transfer.fit import params
from ..teacher_transfer.streams import TEACHERS,inventory,target_rows
from ..window_gate.kernel import M
from ..window_gate.scoring import summarize
from .lock import HERE,PRIOR,freeze
from .session import BatchedWindow,Benchmark


def run(benchmark,expert,indices,mode,fetch):
    book = BatchedWindow(benchmark)
    stats = Counter(debit=0,forfeit=0)
    answers,receipts,queue = [],{},{}
    peak = 0
    def settle(i):
        for k in queue.pop(i,[]):
            prior = book.balance
            u = answers[k][1]
            d = book.acknowledge(k,fetch(k))
            receipts[k] = d
            stats.update(debit=d,forfeit=prior+u-d-book.balance)
    for key,ix in enumerate(indices):
        s,bill = book.issue(key,expert[ix])
        peak = max(book.outstanding(),peak)
        answers.append((s,bill.pop("upper")))
        stats.update(bill)
        end = due(key,mode)
        if end is not None:
            queue.setdefault(end,[]).append(key)
        settle(key)
    for t in sorted(queue):
        settle(t)
    count,expired = book.close()
    stats.update(expired=expired,retired=count,received=len(receipts),balance=book.balance,peak=peak)
    check(stats["debit"]+stats["forfeit"]+stats["expired"]+stats["balance"]==M//50,
          "conservation")
    return answers,receipts,stats


def evaluate(benchmark,expert,y,ids,order,mode):
    tasks = np.unique(ids)
    indices = [np.flatnonzero(ids==k) for k in (tasks if order=="forward" else tasks[::-1])]
    answers,receipts,audit = run(benchmark,expert,indices,mode,lambda k:y[indices[k]])
    metrics = []
    total,peak = Fraction(),None
    for key,(ix,(s,upper)) in enumerate(zip(indices,answers,strict=True)):
        q = expert[ix,-1]
        labels = y[ix]
        d = actual(s,q,labels)/UNIT
        check(d*M<=receipts.get(key,upper)<=upper,"conservative debit")
        total += d
        check(total<=Fraction(1,50),"overspend")
        peak = total if peak is None else max(total,peak)
        metrics.append([np.mean((s-labels)**2),np.mean((s>.5)==labels),np.mean((q-labels)**2)])
    brier,hit,reference = np.mean(metrics,axis=0)
    return dict(brier=float(brier),hit=float(hit),reference=float(reference),rows=len(y),
                max_prefix=float(peak),final=float(total),largest=max(map(len,indices)),**audit)


def score(hepta,archive,relay,reduction,compact,teacher,mix,clock_path):
    fixed,scalar,batch,saved,constants,prior,data,states = freeze(hepta,relay,reduction,compact,teacher,mix)
    check(fixed==json.loads((HERE/"frozen.json").read_text()),"binding")
    original = json.loads((PRIOR/"results.json").read_text())
    previous = json.loads((PRIOR/"../delayed_mix/results.json").read_text())
    start = perf_counter_ns()
    core = Native()
    bench = Benchmark(batch,scalar.native)
    panels = {}
    for domain in DOMAINS:
        rows,roster,_ = inventory(archive,domain,False)
        check(roster==prior["inventory"][domain]["roster"],"roster")
        for target in TEACHERS:
            name = domain+"_"+target
            x,y,ids,_,_ = target_rows(rows[target],set())
            contract(x)
            experts = {}
            for seed in SEEDS:
                tag = f"{name}_{seed}"
                experts[seed],_,_ = trial(core,states,data,tag,x,*params(saved,constants,seed))
            panels[name] = {}
            for order in ORDERS:
                rows_out = {}
                for mode in MODES:
                    records = [evaluate(bench,experts[s],y,ids,order,mode) for s in SEEDS]
                    rows_out[mode] = summarize(records,previous["panels"][name][order][mode])
                panels[name][order] = rows_out
    check(panels==original["panels"],"reference report")
    times = bench.summarize()
    check(times["rows"]==original["calls"],"row coverage")
    log = dict(total=perf_counter_ns()-start,benchmark=times,batch=batch.times,
               scalar=dict(build_twice=scalar.build_ns,**scalar.test_clock))
    Path(clock_path).write_text(json.dumps(log,sort_keys=True,indent=1,allow_nan=False))
    n,t = times["rows"],times["tasks"]
    return dict(identity=batch.identity,panels=root(panels),balances=original["gates"],
                tasks=t,rows=n,input_bytes=16*n,output_bytes=24*n,budget_bytes=8*t)


if __name__=="__main__":
    print(json.dumps(score(*sys.argv[1:]),sort_keys=True,indent=1,allow_nan=False))
