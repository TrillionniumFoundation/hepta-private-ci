"""One tape, immutable paired batches, cumulative checkpoints. See PAIRLOG_PLAN.md."""
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from fractions import Fraction as F
import gzip
import json
import multiprocessing
import os
from pathlib import Path
import sys
from time import process_time_ns as cpu,perf_counter_ns as clock

import numpy as np
import fresh_splice as fs
import pairlog as test
from fresh_splice import COHORTS,LAWS,HERE,persist,pin,wire
from pairlog import BATCH,SIZES
from quarter_bare import mapped
from scale_audit import check

NS = "hepta-seven-f6484b50/population-1"
ORDER = ("E6","interval")
WORKERS = 4


def protocol():
    check(fs.LAWS==test.LAWS and COHORTS==test.GROUP[:2])
    sources = ("pairlog_run.py","pairlog.py","fresh_splice.py","PAIRLOG_PLAN.md",
               "quarter_bare.py","terminal_side_test.py","scale_audit.py")
    return dict(stage="candidates_frozen",selection_law="learned",sources=fs.SOURCES,
                weights=fs.WEIGHTS,order=ORDER,namespace=NS,pairs=max(SIZES),numpy=np.__version__,
                program={key:pin((HERE/key).read_bytes()) for key in sources},
                terminal=fs.PIN,pairlog=test.PIN,sizes=SIZES,batch=BATCH,workers=WORKERS)


def proposal(interfaces,tape,j,index):
    pos = 16*(2*index+j)
    rng = fs.Calls(int.from_bytes(tape[pos:pos+16],"big"))
    ctx = interfaces.ctx
    params = dict(namespace=NS,prior_distances=ctx.protocol["prior_distances"])
    split = COHORTS[j]
    public = interfaces.draw(params,ctx,ctx.protocol["ood_domain" if j else "train_domain"],rng,split,index)
    check(rng.n==6 and public["id"]==f"{NS}/{split}/{index}")
    return dict(index=index,split=split,signature=pin(interfaces.signature(public).encode()),
                public=pin(wire(public))),public


def reduce_pair(pair):
    out = {}
    for law in LAWS:
        def pmf(record,arm):
            raw = record["laws"][law][arm]
            hist = {(F(x),n):F(p) for x,n,p in raw}
            check(len(hist)==len(raw) and all(type(n) is int for _,n in hist))
            return hist
        out[law] = [test.reduce_laws(pmf(rec,ORDER[0]),pmf(rec,ORDER[1]),j)
                    for j,rec in enumerate(pair)]
    return out


def put(path,raw):
    if path.exists():
        check(path.read_bytes()==raw)
        return
    # Single writer for the given batch. A prior partial temporary file is never read.
    temp = path.with_suffix(path.suffix+"."+str(os.getpid())+"."+str(clock()))
    persist(temp,raw)
    os.link(temp,path)
    temp.unlink()
    check(path.read_bytes()==raw)


def init(gen,archive,image,eval_root,dest,seal,tape_hash):
    global info,independent,folder,tape,handles
    handles = []
    folder = dest
    check(seal==wire(protocol())==(dest/"seal").read_bytes())
    info = fs.setup(gen,archive,image,handles)
    independent = info[6](eval_root,seal)
    tape = (dest/"entropy").read_bytes()
    check(pin(tape)==tape_hash and len(tape)==32*max(SIZES))


def compute(i):
    before = cpu()
    prev = info[7].copy()
    records = []
    rows = []
    coverage = {law:Counter() for law in LAWS}
    for index in range(i*BATCH,(i+1)*BATCH):
        pair = []
        for j in range(2):
            meta,world = proposal(info[0],tape,j,index)
            order = ORDER[::-1] if (index+j)%2 else ORDER
            record = fs.test_world(meta,world,order,info,independent)
            for law in LAWS:
                coverage[law].update(record["coverage"][law+"/interval"])
            pair.append(record)
        records.append(pair)
        rows.append(reduce_pair(pair))
    info[-1]()
    counts = info[7]-prev
    check(counts["complete_conditional_PMFs"]==8*BATCH)
    check(counts["interval_full"]==counts["interval_hia"]>0)
    raw = wire(records)
    put(folder/f"joint{i:04d}.gz",gzip.compress(raw,compresslevel=3,mtime=0))
    value = dict(batch=i,rows=rows,counts=counts,coverage=coverage,
                 sha=pin(raw),projection=pin(wire(rows)),cpu_ns=cpu()-before)
    path = folder/f"subset{i:04d}.gz"
    put(path,gzip.compress(wire(value),compresslevel=3,mtime=0))
    return i


def audit(dest,n):
    counts = Counter()
    coverage = {law:Counter() for law in LAWS}
    batch = []
    work = 0
    for i in range(n//BATCH):
        value = test.block(dest,i)
        raw = gzip.decompress((dest/f"joint{i:04d}.gz").read_bytes())
        check(value["sha"]==pin(raw) and value["projection"]==pin(wire(value["rows"])))
        batch.append([i,value["sha"],value["projection"]])
        counts.update(value["counts"])
        work += value["cpu_ns"]
        for law in LAWS:
            coverage[law].update(value["coverage"][law])
    check(counts["complete_conditional_PMFs"]==counts["conditional_PMF_attempts"]==8*n)
    check(counts["interval_full"]==counts["interval_hia"]>0)
    fs.budget(counts)
    return dict(counts=counts,coverage=coverage,batch_digest=pin(wire(batch)),worker_cpu_ns=work)


def result(dest,n,fn):
    start = cpu()
    rec = audit(dest,n)
    cert = test.read(dest,n,fn)
    return dict(**rec,cert=cert,pairs=n,passed=all(x["passed"] for x in cert.values()),
                check_cpu_ns=cpu()-start)


def run(mode,gen,archive,image,eval_root,log_image,dest,owned):
    t = clock()
    seal = wire(protocol())
    fn = mapped(log_image,test.PIN,"pairlog",owned)["log_lower"]
    check(test.native(fn,0)==0 and np.__version__=="2.3.5")
    info = fs.setup(gen,archive,image,owned)
    info[-1]()
    if mode=="check":
        print("prepared",pin(seal))
        return
    check(mode in ("run","resume","verify"))
    if mode=="run":
        dest.mkdir(mode=0o700)
        persist(dest/"seal",seal)
        persist(dest/"entropy",os.urandom(32*max(SIZES)))
    check(seal==(dest/"seal").read_bytes() and (dest/"entropy").stat().st_size==32*max(SIZES))
    entropy = pin((dest/"entropy").read_bytes())
    print("sealed",pin(seal),entropy,flush=True)
    finished = dest/"complete"
    if mode=="verify":
        value = json.loads(finished.read_bytes())
        check(value["entropy"]==entropy and value["seal"]==pin(seal))
        for j,rec in enumerate(value["prefixes"]):
            check(not j or not value["prefixes"][j-1]["passed"])
            now = result(dest,SIZES[j],fn)
            now["check_cpu_ns"] = rec["check_cpu_ns"]
            check(now==rec)
        check(value["prefixes"][-1]["passed"] or len(value["prefixes"])==len(SIZES))
        print("verified",pin(finished.read_bytes()))
        return
    check(not finished.exists())
    params = (gen,archive,image,eval_root,dest,seal,entropy)
    results = []
    with ProcessPoolExecutor(max_workers=WORKERS,mp_context=multiprocessing.get_context("spawn"),
                             initializer=init,initargs=params) as ex:
        for n in SIZES:
            path = dest/f"prefix{n}"
            missing = [i for i in range(n//BATCH) if not (dest/f"subset{i:04d}.gz").exists()]
            check(not (missing and path.exists()))
            for i in ex.map(compute,missing):
                if i%8==7:
                    print("done",BATCH*(i+1),flush=True)
            rec = result(dest,n,fn)
            if path.exists():
                check(mode=="resume")
                rec["check_cpu_ns"] = json.loads(path.read_bytes())["check_cpu_ns"]
            put(path,wire(rec))
            results.append(rec)
            print("prefix",n,rec["passed"],[g["log_lower"] for x in rec["cert"].values()
                  for g in x["groups"].values()],flush=True)
            if rec["passed"]:
                break
    info[-1]()
    check(seal==wire(protocol()) and entropy==pin((dest/"entropy").read_bytes()))
    final = dict(mode=mode,namespace=NS,seal=pin(seal),entropy=entropy,prefixes=results,
                 run_wall_ns=clock()-t)
    put(finished,wire(final))
    print("complete",pin(finished.read_bytes()),flush=True)


if __name__=="__main__":
    os.umask(0o077)
    resources = []
    try:
        run(sys.argv[1],*map(Path,sys.argv[2:]),resources)
    finally:
        while resources:
            os.close(resources.pop())
