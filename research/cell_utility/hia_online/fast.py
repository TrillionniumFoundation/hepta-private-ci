"""Compare native source-level specializations against all original bytes."""
import json
from pathlib import Path
from statistics import median
import sys
import time

import numpy as np

from prefix import root
from .check import require,HERE
from .joint import S,suite,div,run_native
from .study_joint import joint_sources,reference,moments
from .specialize import VERSIONS,generate

CASES = ("pooled","density-1","density-50")


def count(t):
    g = t.tolist()
    for i in range(65):
        g[i][i] += 4
        for j in range(i,67):
            g[i][j] *= S
    zero_rows = skipped = tail = other = 0
    for k in range(65):
        for i in range(k+1,65):
            a = g[k][i]
            zero_rows += a==0
            for j in range(i,67):
                tail += 1
                skipped += a==0
                other += a!=0 and g[k][j]==0
                g[i][j] -= div(a*g[k][j],g[k][k])
    dot = 2*sum(g[i][j]==0 for i in range(65) for j in range(i+1,65))
    return dict(rows=2080,empty=zero_rows,updates=tail,row_savings=skipped,
                term_savings=other,back_products=4160,back_savings=dot)


def designs():
    rng = np.random.default_rng(24122699)
    extra = {}
    for d in (1,5,15,30,50,95,100):
        n = 1024
        x = (rng.random((n,65))<d/100).astype(np.int64)
        x[:,-1] = 1
        y = np.eye(2,dtype=np.int64)[rng.integers(0,2,n)]
        extra["density-"+str(d)] = moments(x,y)
    x = np.zeros((8000,65),dtype=np.int64)
    x[:,-1] = 1
    y = np.eye(2,dtype=np.int64)[np.arange(8000)%2]
    extra["intercept-8000"] = moments(x,y)
    return extra


def control(groups):
    timings = {}
    for k in CASES:
        ns = []
        for _ in range(23):
            start = time.perf_counter_ns()
            reference(groups[k])
            ns.append(time.perf_counter_ns()-start)
        timings[k] = ns[2:]
    return timings


def compare(chain,toolchain,compiler,archive):
    real,*_ = joint_sources(archive)
    pinned = json.loads((HERE/"joint_results.json").read_bytes())
    groups = dict(real,**designs())
    original = {k:v for k,v in suite(real).items() if not k.startswith("time-")}
    extended = {k:v for k,v in suite(groups).items() if k not in original and not k.startswith("time-")}
    tests = dict(original)
    for k in CASES:
        for i in range(23):
            tests[f"time-{k}-{i}"] = (original if k in original else extended)[k]
    for k,v in extended.items():
        tests["time-check-"+k] = v
    require(len(extended)==8 and len(original)==27,"fixture count")
    trials,modules = [],{}
    for order in (VERSIONS,VERSIONS[::-1]):
        row = dict(order=list(order),times={})
        for k in order:
            _,detail = run_native(chain,toolchain,compiler,real,generate(k),tests)
            require(detail["panel"]==pinned["panel"] and detail["compiler"]==pinned["compiler"],
                    "original panel differs")
            if k=="original":
                require(detail["build"]==pinned["build"],"original compiler output")
            m = detail.pop("measurement")
            raw = m["native_ns"]
            require(len(raw)==3*23+8,"record count")
            times = {name:raw[23*i+2:23*(i+1)] for i,name in enumerate(CASES)}
            row["times"][k] = dict(solve=times,build_ns=m["compile_ns"])
            require(modules.setdefault(k,detail)==detail,"nonrepeatable module")
        row["numpy_ns"] = control(groups)
        row["ratios"] = {label:median(row["times"]["original"]["solve"][label])/
                         median(row["times"]["rows"]["solve"][label]) for label in CASES}
        trials.append(row)
    return dict(trials=trials,code=modules,extra_oracle=root([
        (k,root(list(v[0])),root(v[-1].tolist())) for k,v in extended.items()]),
        tasks={k:count(t) for k,t in groups.items()},
        primary=all(r["ratios"]["pooled"]>=2 for r in trials))


if __name__=="__main__":
    print(json.dumps(compare(*map(Path,sys.argv[1:])),indent=2,sort_keys=True,allow_nan=False))
