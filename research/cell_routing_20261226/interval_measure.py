"""Matched repeated measurements. All five variants must pass the complete corpus first."""
from hashlib import sha256
import json
from pathlib import Path
from random import Random
from statistics import median
import sys
from time import perf_counter_ns as clock

from interval_build import HERE
from interval_check import corpus
from interval_runtime import OFFSET,Kernel,proposal,selection,check,solve
from interval_variants import ARMS


def vectors(n):
    width = min(64,n)
    size = 16*width
    p = proposal(541,width,1,[(541,j%width,1,6,12+j) for j in range(n)])
    expected = solve(p,size,size)[1]
    c = selection(expected,[(OFFSET+j,1+j%width) for j in range(n)])
    return {"join_interval":(p,size,size),"select_interval":(c,16,0)}


def bench(libs,method,data,repeats,rng):
    boundary = ("bound","buffers")
    raw = {k:{s:[] for s in boundary} for k in libs}
    raw["python"] = {"reference":[]}
    payload,out,work = data
    prepared = {}
    results = set()
    reference = libs["original"].reference
    for arm,k in libs.items():
        status,value = k.checked(*data)
        check(not status and bool(value),"input")
        results.add(value)
        prepared[arm] = k.bind(*data)
    check(len(results)==1,"implementations")
    answer = results.pop()
    for r in range(12):
        jobs = [(arm,mode) for arm,record in raw.items() for mode in record]
        rng.shuffle(jobs)
        for arm,kind in jobs:
            if arm=="python":
                t = clock()
                for _ in range(repeats):
                    status,value = reference(payload,out,work)
                elapsed = clock()-t
                check(not status and value==answer,"integer reference")
            else:
                k = libs[arm]
                if kind=="bound":
                    args,readback = prepared[arm]
                    fn = k.fn
                    t = clock()
                    for _ in range(repeats):
                        check(fn(*args)==0,"abi")
                    elapsed = clock()-t
                    check(readback(out,work)==answer,"prebound")
                else:
                    once = k.once
                    t = clock()
                    for _ in range(repeats):
                        value = once(payload,out,work)
                    elapsed = clock()-t
                    check(value==answer,"boundary")
            if r:
                raw[arm][kind].append(elapsed)
    # Record whole-loop ns, including every interleaving, without early rounding.
    return dict(repeats=repeats,measurements=raw,input=sha256(payload).hexdigest(),
                output=sha256(answer).hexdigest())


def trial(root):
    base = json.loads((HERE/"interval_checks.json").read_bytes())
    receipts = {}
    for mode in ARMS:
        check(corpus(root/mode)==base,mode)
        receipts[mode] = json.loads((root/mode/"build.json").read_bytes())
    rng = Random(52858)
    results = {}
    for n,repeats in ((2,1000),(64,160),(1024,16),(4096,5)):
        for name,data in vectors(n).items():
            libs = {m:Kernel(root/m,name) for m in ARMS}
            results[name+str(n)] = bench(libs,name,data,repeats,rng)
    return dict(corpus=base,builds=receipts,results=results)


def summary(report):
    out = {}
    for key,batch in report["results"].items():
        n = batch["repeats"]
        time = batch["measurements"]
        row = {}
        for arm,profile in time.items():
            row[arm] = {}
            for kind,values in profile.items():
                reference = time["original"]["bound" if kind=="reference" else kind]
                check(len(values)==11 and all(v>0 for v in values),"measurements")
                paired = [a/b for a,b in zip(values,reference,strict=True)]
                row[arm][kind] = [round(median(values)/n,1),round(median(paired),5),
                                  sum(v<1 for v in paired)]
        out[key] = row
    return out


if __name__=="__main__":
    report = trial(Path(sys.argv[1]).resolve())
    print(json.dumps(report,separators=(",",":"),sort_keys=True))
    print(json.dumps(summary(report),separators=(",",":"),sort_keys=True))
