"""Paired ingress comparison. No feature, status vector or label is exported."""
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
from ..transport.frames import CENTRAL,COMPRESSED,FULL,HEADER,SINGLE
from ..transport.scoring import PASSES,PROFILES,summarize
from .client import Cluster
from .codec import decode,encode
from .lock import HERE,PREVIOUS,TRANSPORT,bind


NAMES = {CENTRAL:"central",FULL:"full",COMPRESSED:"split",SINGLE:"split"}


def key(mode,sparse):
    return NAMES[mode]+("_sparse" if sparse else "_raw")


def offline(x,batch):
    cost = mismatch = 0
    for start in range(0,len(x),batch):
        chunk = x[start:start+batch]
        sizes = []
        for stride in (1,8):
            size = 0
            for i in range(stride):
                v = chunk[:,i::stride]
                body = encode(v)
                got = decode(body,len(v),v.shape[1])
                mismatch += int(np.count_nonzero(v.view("<u4")!=got.view("<u4")))
                size += len(body)
            sizes.append(size)
        check(sizes[0]==sizes[1],"shard cost")
        cost += sizes[0]
    support = np.count_nonzero(x[:,64:].view("<u4"),axis=1)
    check(cost==48*len(x)+4*int(support.sum()),"support count")
    return dict(per_row=cost/len(x),ingress=cost,bit_mismatches=mismatch,
                checked=2*x.size,support_sum=int(support.sum()),
                min_support=int(support.min()),max_support=int(support.max()))


def profile(cluster,x,batch,rotation):
    kinds = (CENTRAL,FULL,SINGLE if batch==1 else COMPRESSED)
    modes = tuple((k,b) for k in kinds for b in (False,True))
    warm = {}
    for mode in modes:
        _,row,elapsed = cluster.request(x[:batch],*mode)
        warm[key(*mode)] = dict(ns=elapsed,bytes=row["total"])
    panel = {mode:Counter() for mode in modes}
    clocks = {mode:[] for mode in modes}
    for j,start in enumerate(range(0,len(x),batch)):
        chunk = x[start:start+batch]
        first = {}
        for repeat in range(PASSES):
            cut = (rotation+j+repeat)%len(modes)
            for mode in modes[cut:]+modes[:cut]:
                status,bill,elapsed = cluster.request(chunk,*mode)
                clocks[mode].append(elapsed)
                if not repeat:
                    first[mode] = status,bill
                else:
                    prior,previous = first[mode]
                    check(bill==previous and np.array_equal(status,prior),"repeat")
        expected = first[CENTRAL,False][0]
        check(not (expected==ABSTAIN).any(),"central")
        for k in kinds:
            a,raw = first[k,False]
            b,sparse = first[k,True]
            check(np.array_equal(a,b) and all(raw[t]==sparse[t] for t in raw
                  if t not in ("total","ingress")),"changed result")
        for mode,(status,bill) in first.items():
            sent = status!=ABSTAIN
            panel[mode].update(bill)
            panel[mode].update(batches=1,errors=int((status[sent]!=expected[sent]).sum()),
                               abstain=int((~sent).sum()))
    reports,times,raw = {},{},{}
    for mode in modes:
        name = key(*mode)
        totals = panel[mode]
        reports[name] = dict(totals,coverage=1-totals["abstain"]/len(x),
                             per_row=totals["total"]/len(x))
        times[name] = summarize(clocks[mode],len(x)*PASSES)
        raw[name] = clocks[mode]
    return reports,dict(warm=warm,timed=times),raw


def gates(trials,baseline,checks):
    tests = {}
    for s,group in trials.items():
        prior = baseline["seeds"][s]["real"]["rates"]["35"]
        main = group["512"]["split_sparse"]
        tests[s] = dict(inputs=all(c["bit_mismatches"]==0 for c in checks.values()),
                        exact=all(r["errors"]==0 for rows in group.values() for r in rows.values()),
                        full=all(v["full_sparse"]["abstain"]==0 for v in group.values()),
                        prior=(main["inner"]==prior["debit"] and main["abstain"]==prior["abstain"]
                               and main["requests"]==prior["requests"] and main["status"]==prior["status"]),
                        smaller=all(v[k+"_sparse"]["total"]<v[k+"_raw"]["total"]
                                    for v in group.values() for k in ("central","full","split")))
    return dict(checks=tests,passed=all(all(c.values()) for c in tests.values()))


def evaluate(repo,relay,folder,work):
    observed,saved = bind(relay,folder)
    check(observed==json.loads((HERE/"frozen.json").read_text()),"binding")
    old = json.loads((PREVIOUS/"results.json").read_text())
    live = json.loads((TRANSPORT/"results.json").read_text())
    start = perf_counter_ns()
    data = load(repo,"test")
    check(data.meta==old["corpus"]==live["corpus"] and
          not np.intersect1d(data.histories,saved["histories"]).size,"history drift")
    contract(data.x)
    timing = dict(read_ns=perf_counter_ns()-start,python=sys.version.split()[0],numpy=np.__version__,
                  threads={k:os.environ.get(k) for k in
                    ("OPENBLAS_NUM_THREADS","MKL_NUM_THREADS","OMP_NUM_THREADS")})
    audit = {str(b):offline(data.x[:n],b) for b,n in PROFILES.items()}
    rows,details = {},{}
    pooled = {str(b):{} for b in PROFILES}
    timing["load_start"] = os.getloadavg()
    with Cluster() as cluster:
        for i,seed in enumerate(SEEDS):
            s = str(seed)
            p = {k:x.astype(float) for k,x in extract(saved,seed,"mlp").items()}
            cluster.load(int(seed),p)
            rows[s],details[s] = {},{}
            for b,n in PROFILES.items():
                name = str(b)
                panel,times,samples = profile(cluster,data.x[:n],b,i)
                for m in ("central","full"):
                    check(panel[m+"_raw"]==live["seeds"][s][name][m],"control drift")
                for m in ("central","full","split"):
                    check(panel[m+"_sparse"]["ingress"]==audit[name]["ingress"],"ingress drift")
                rows[s][name],details[s][name] = panel,times
                for mode,values in samples.items():
                    pooled[name].setdefault(mode,[]).extend(values)
    summary = {b:{mode:summarize(times,PROFILES[int(b)]*PASSES*len(SEEDS))
                  for mode,times in subset.items()} for b,subset in pooled.items()}
    timing.update(load_end=os.getloadavg(),setup=cluster.clock,summary=summary,seeds=details)
    Path(work).write_text(json.dumps(timing,indent=1,sort_keys=True,allow_nan=False))
    return dict(corpus=data.meta,seeds=rows,gates=gates(rows,old,audit),header=HEADER.size,
                audit=audit,setup=cluster.cost,repeats=PASSES)


if __name__=="__main__":
    print(json.dumps(evaluate(*sys.argv[1:]),sort_keys=True,indent=1,allow_nan=False))
