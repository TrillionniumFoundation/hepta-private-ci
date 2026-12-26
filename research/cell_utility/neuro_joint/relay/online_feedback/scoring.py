"""Feedback replay. Measure the previous source version before any label disclosure."""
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
from ..reduction.edit.adapt import assignment
from ..reduction.range.codecs import contract
from ..transport.scoring import summarize
from .lock import HERE,bind
from .session import MODES
from .transport import Cluster


REPEATS = 3


def stream(cluster,data,groups,mode,skip):
    start = perf_counter_ns()
    setup = cluster.begin(mode,skip,[len(g) for g in groups])
    costs,snaps,series = Counter(),{},{}
    times = []
    for source,rows in enumerate(groups):
        if skip and source==3:
            continue
        trace = []
        for i in range(0,len(rows),512):
            ix = rows[i:i+512]
            tick = perf_counter_ns()
            # No prefetch. Access the outcome array only in the post-prediction callback.
            prob,beta,log = cluster.batch(data.x[ix],lambda:data.y[ix],i+512>=len(rows))
            times.append(perf_counter_ns()-tick)
            costs.update(log)
            trace.append(prob)
        series[source] = np.vstack(trace)
        snaps[source] = beta.copy()
    elapsed = perf_counter_ns()-start
    check(np.array_equal(series[0][:,0],series[0][:,1]),"premature publication")
    costs["setup"] = setup
    costs["total"] = sum(v for k,v in costs.items() if k not in ("rows","batches"))
    return series,snaps,dict(costs),dict(ns=elapsed,batches=summarize(times,costs["rows"]))


def session(cluster,data,groups,archive,s,mode):
    series,snaps,main,full = stream(cluster,data,groups,mode,False)
    if mode=="mixed":
        start = perf_counter_ns()
        removed,charge = cluster.withdraw()
        withdrawal = perf_counter_ns()-start
    clean,rebuilt,other,replay = stream(cluster,data,groups,mode,True)
    if mode!="mixed":
        removed,charge,withdrawal = rebuilt[7],other["total"],replay["ns"]
    prior = f"{s}_{mode}_"
    error = lambda a,b:float(np.abs(a-b).max())
    drift = dict(half=error(snaps[3],archive[prior+"half"]),
                 complete=error(snaps[7],archive[prior+"complete"]),
                 removed=error(removed,archive[prior+"removed"]),
                 rebuilt=error(rebuilt[7],archive[prior+("rebuilt" if mode=="mixed" else "removed")]),
                 withdrawal=error(removed,rebuilt[7]))
    check(all(np.array_equal(series[j],clean[j]) for j in (0,1,2)),"future affected prefix")
    record = dict(complete=main,clean=other,withdraw_bytes=charge,drift=drift)
    tick = dict(complete=full,clean=replay,withdraw_ns=withdrawal,combined_ns=full["ns"]+withdrawal)
    return series,clean,record,tick


def losses(data,groups,result):
    out = []
    for j,rows in enumerate(groups):
        _,ids = np.unique(data.ids[rows],return_inverse=True)
        bins = np.bincount(ids)
        a,b = result["mixed"][j],result["matched"][j]
        check(np.array_equal(a[:,1],b[:,1]),"baseline")
        q = np.column_stack((a[:,1],a[:,0],b[:,0]))
        squared = (q-data.y[rows,None])**2
        out.append(np.column_stack([np.bincount(ids,weights=v)/bins for v in squared.T]))
    return out


def comparison(trials):
    per_source = [np.mean(values,axis=0) for values in zip(*trials,strict=True)]
    names = ("baseline",*MODES)
    def table(x):
        return {name:float(v.mean()) for name,v in zip(names,x.T,strict=True)}
    sources = [dict(dialogues=len(v),**table(v)) for v in per_source]
    post = np.vstack(per_source[1:])
    differences = post[:,[1]]-post[:,[0,2]]
    rng = np.random.default_rng(2412901)
    samples = np.empty((4000,2))
    for j in range(0,4000,32):
        rows = rng.integers(0,len(post),(32,len(post)))
        samples[j:j+32] = differences[rows].mean(axis=1)
    intervals = {key:[float(differences[:,i].mean()),*np.quantile(samples[:,i],[.025,.975]).tolist()]
                 for i,key in enumerate(("baseline","matched"))}
    count = {k:dict(helped=sum(v[k]<v["baseline"] for v in sources),
                    neutral=sum(v[k]==v["baseline"] for v in sources),
                    hurt=sum(v[k]>v["baseline"] for v in sources)) for k in MODES}
    return dict(sources=sources,counts=count,post=dict(**table(post),dialogues=len(post)),
                paired=intervals)


def gates(rows,scores):
    return dict(benefit=scores["paired"]["baseline"][0]<0,
                first=all(scores["sources"][0][m]==scores["sources"][0]["baseline"] for m in MODES),
                mixed=all(max(v["mixed"]["drift"].values())<1e-7 for v in rows.values()),
                matched=all(max(v["matched"]["drift"].values())<1e-5 for v in rows.values()))


def evaluate(repo,relay,reduction,compact,native,work):
    observed,base,saved,constants,archive = bind(relay,reduction,compact,native)
    check(observed==json.loads((HERE/"frozen.json").read_text()),"binding")
    now = perf_counter_ns()
    data = load(repo,"train")
    check(data.meta==base["inputs"] and np.array_equal(data.histories,saved["histories"]),"train")
    contract(data.x)
    groups = assignment(data)
    timing = dict(read_ns=perf_counter_ns()-now,threads={k:os.environ.get(k) for k in
                 ("OPENBLAS_NUM_THREADS","MKL_NUM_THREADS","OMP_NUM_THREADS")},load_start=os.getloadavg())
    rows,raw,trials = {},{},[]
    with Cluster() as cluster:
        for order,seed in enumerate(SEEDS):
            s = str(seed)
            p = {k:v.astype(float) for k,v in extract(saved,seed,"mlp").items()}
            cluster.load(int(seed),p,constants[s+"_limits"])
            rows[s],raw[s],result,cleaned = {},[],{},{}
            for rep in range(REPEATS):
                current = {}
                for mode in (MODES if (order+rep)%2==0 else MODES[::-1]):
                    series,clean,out,current[mode] = session(cluster,data,groups,archive,s,mode)
                    if rep==0:
                        result[mode],cleaned[mode],rows[s][mode] = series,clean,out
                    else:
                        check(out==rows[s][mode] and
                              all(np.array_equal(series[k],result[mode][k]) for k in series)
                              and all(np.array_equal(clean[k],cleaned[mode][k]) for k in clean),"repeat")
                raw[s].append(current)
            trials.append(losses(data,groups,result))
    timing.update(setup=cluster.clock,seeds=raw,load_end=os.getloadavg())
    Path(work).write_text(json.dumps(timing,sort_keys=True,indent=1,allow_nan=False))
    scores = comparison(trials)
    return dict(corpus=data.meta,seeds=rows,scores=scores,setup=cluster.cost,
                gates=gates(rows,scores),repeats=REPEATS)


if __name__=="__main__":
    print(json.dumps(evaluate(*sys.argv[1:]),sort_keys=True,indent=1,allow_nan=False))
