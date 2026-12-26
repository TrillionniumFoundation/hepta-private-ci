"""Steady-state latency on ordered local sockets. Cold costs measured separately."""
from collections import Counter
import json
import os
from pathlib import Path
import sys
from time import perf_counter_ns

import numpy as np

from ..corpus import load
from ..fit import SEEDS
from ..model import check
from ..reduction.fit import extract
from ..reduction.range.codecs import contract
from ..reduction.range.decision.refine.budget.protocol import ABSTAIN
from .client import Cluster
from .frames import CENTRAL,COMPRESSED,FULL,HEADER,SINGLE
from .lock import HERE,PREVIOUS,bind


PROFILES = {512:42297,32:1024,1:64}
PASSES = 3
NAMES = {CENTRAL:"central",FULL:"full",COMPRESSED:"signed",SINGLE:"signed"}


def summarize(times,steps):
    ns = np.asarray(times,np.float64)
    stats = {key:float(np.percentile(ns,q)/1e6)
             for key,q in (("p50_ms",50),("p95_ms",95),("p99_ms",99),("max_ms",100))}
    return dict(samples=len(times),total_ns=sum(times),rows_per_s=steps*1e9/sum(times),**stats)


def profile(cluster,x,batch,rotation):
    modes = (CENTRAL,FULL,SINGLE if batch==1 else COMPRESSED)
    warm = {}
    for mode in modes:
        _,row,elapsed = cluster.request(x[:batch],mode)
        warm[NAMES[mode]] = dict(ns=elapsed,bytes=row["total"])
    panel = {mode:Counter() for mode in modes}
    clocks = {mode:[] for mode in modes}
    for j,start in enumerate(range(0,len(x),batch)):
        chunk = x[start:start+batch]
        first = {}
        for repeat in range(PASSES):
            cut = (rotation+j+repeat)%3
            for mode in modes[cut:]+modes[:cut]:
                status,bill,elapsed = cluster.request(chunk,mode)
                clocks[mode].append(elapsed)
                if not repeat:
                    first[mode] = status,bill
                else:
                    prior,previous = first[mode]
                    check(bill==previous and np.array_equal(status,prior),"repeat")
        expected = first[CENTRAL][0]
        check(not (expected==ABSTAIN).any(),"central")
        for mode,(status,bill) in first.items():
            sent = status!=ABSTAIN
            panel[mode].update(bill)
            panel[mode].update(batches=1,errors=int((status[sent]!=expected[sent]).sum()),
                               abstain=int((~sent).sum()))
    reports,times,raw = {},{},{}
    for mode in modes:
        name = NAMES[mode]
        totals = panel[mode]
        reports[name] = dict(totals,coverage=1-totals["abstain"]/len(x),
                             per_row=totals["total"]/len(x))
        times[name] = summarize(clocks[mode],len(x)*PASSES)
        raw[name] = clocks[mode]
    return reports,dict(warm=warm,timed=times),raw


def gates(trials,baseline):
    tests = {}
    for s,group in trials.items():
        full = [v["full"] for v in group.values()]
        compressed = [v["signed"] for v in group.values()]
        prior = baseline["seeds"][s]["real"]["signed"]["35"]
        main = group["512"]["signed"]
        tests[s] = dict(full=all(t["errors"]==t["abstain"]==0 for t in full),
                        exact=all(t["errors"]==0 for t in compressed),
                        prior=(main["inner"]==prior["debit"] and main["abstain"]==prior["abstain"]
                               and main["requests"]==prior["requests"] and main["status"]==prior["status"]))
    return dict(checks=tests,passed=all(all(c.values()) for c in tests.values()))


def evaluate(repo,relay,folder,work):
    observed,saved = bind(relay,folder)
    check(observed==json.loads((HERE/"frozen.json").read_text()),"binding")
    old = json.loads((PREVIOUS/"results.json").read_text())
    start = perf_counter_ns()
    data = load(repo,"test")
    check(data.meta==old["corpus"] and not np.intersect1d(data.histories,saved["histories"]).size,
          "history drift")
    contract(data.x)
    timing = dict(read_ns=perf_counter_ns()-start,python=sys.version.split()[0],numpy=np.__version__,
                  load_start=os.getloadavg(),threads={k:os.environ.get(k) for k in
                    ("OPENBLAS_NUM_THREADS","MKL_NUM_THREADS","OMP_NUM_THREADS")})
    rows,details = {},{}
    pooled = {str(b):{k:[] for k in ("central","full","signed")} for b in PROFILES}
    with Cluster() as cluster:
        for i,seed in enumerate(SEEDS):
            s = str(seed)
            p = {k:x.astype(float) for k,x in extract(saved,seed,"mlp").items()}
            cluster.load(int(seed),p)
            rows[s],details[s] = {},{}
            for b,n in PROFILES.items():
                key = str(b)
                panel,times,samples = profile(cluster,data.x[:n],b,i)
                rows[s][key],details[s][key] = panel,times
                for mode,values in samples.items():
                    pooled[key][mode].extend(values)
    summary = {b:{mode:summarize(times,PROFILES[int(b)]*PASSES*len(SEEDS))
                  for mode,times in subset.items()} for b,subset in pooled.items()}
    timing.update(load_end=os.getloadavg(),setup=cluster.clock,summary=summary,seeds=details)
    Path(work).write_text(json.dumps(timing,indent=1,sort_keys=True,allow_nan=False))
    return dict(corpus=data.meta,seeds=rows,gates=gates(rows,old),header=HEADER.size,
                setup=cluster.cost,repeats=PASSES)


if __name__=="__main__":
    print(json.dumps(evaluate(*sys.argv[1:]),sort_keys=True,indent=1,allow_nan=False))
