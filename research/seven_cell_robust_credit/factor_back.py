"""Conditional backward check of every extra arm on two pairs per retained block."""
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from fractions import Fraction as F
import gzip
import json
import multiprocessing as mp
from pathlib import Path
import sys
from time import process_time_ns as cpu,perf_counter_ns as wall

import factor_run as run
from fresh_reverse import solve
from fresh_splice import COHORTS,LAWS,pin,wire
from scale_audit import check


def replay(pair):
    batch,offset = pair
    begin = cpu()
    old = gzip.decompress((run.folder/f"joint{batch:04d}.gz").read_bytes())
    added = gzip.decompress(run.itempath(run.output,batch).read_bytes())
    stamp = json.loads((run.output/f"done{batch:04d}").read_bytes())
    check(stamp["batch"]==batch and pin(old)==stamp["old"] and pin(added)==stamp["sha"])
    base = json.loads(old)
    extra = json.loads(added)
    totals = Counter()
    digest = []
    for pos in (offset,(offset+run.BATCH//2)%run.BATCH):
        index = run.BATCH*batch+pos
        for j in (1,0):
            header,task = run.proposal(run.info[0],run.tape,j,index)
            x = base[pos][j]
            check(all(x[k]==v for k,v in header.items()))
            ctx = run.info
            for law in reversed(LAWS):
                for arm in reversed(("E6","interval")+run.ARM):
                    if arm in run.ARM:
                        expected = extra[2*pos+j][arm][law]
                    else:
                        expected = x["laws"][law][arm]
                    # Keep E6 as the environment. Change only the policy read by backward recursion.
                    cfg = list(ctx)
                    if arm=="analytic":
                        def terminal(pred,mask):
                            a = ctx[4](pred,mask)
                            if a<4:
                                return a
                            v = F(pred["bank"][7])
                            return 4+int(2*v>1)
                        cfg[4] = terminal
                    elif arm not in ("E6","interval"):
                        cfg[2] = dict(ctx[2],Q46=run.models[arm])
                        cfg[5] = lambda action,l,h:action
                    name = "E6" if arm in ("analytic","E6") else "interval"
                    pmf,tally = solve(task,name,law,run.truth,cfg)
                    check(pmf=={(F(x),t):F(w) for x,t,w in expected} and len(pmf)==len(expected))
                    totals["pmfs"] += 1
                    totals[arm+"/full"] += tally["full"]
                    digest.append([index,j,law,arm,run.encode(pmf)])
    check(run.fingerprint(run.models)==run.pre)
    run.info[-1]()
    return pin(wire(digest)),totals,cpu()-begin


def check_sample(gen,archive,lib,independent,original,trial,*files):
    start = wall()
    params = (gen,archive,lib,independent,original,trial,files)
    receipt = json.loads((trial/"complete").read_bytes())
    check(receipt["seal"]==pin(run.manifest()))
    tasks = [(i,(37*i+19)%run.BATCH) for i in reversed(range(run.N//run.BATCH))]
    cpu_ns = 0
    counts = Counter()
    hashes = []
    with ProcessPoolExecutor(max_workers=3,mp_context=mp.get_context("spawn"),
                             initializer=run.boot,initargs=params) as pool:
        for digest,tally,elapsed in pool.map(replay,tasks):
            counts.update(tally)
            cpu_ns += elapsed
            hashes.append(digest)
    check(counts["pmfs"]==len(tasks)*2*2*2*10)
    return dict(blocks=len(tasks),pairs=len(tasks)*2,counts=counts,
                raw=receipt["fingerprint"],summary=pin(wire(hashes)),
                worker_cpu_ns=cpu_ns,wall_ns=wall()-start)


if __name__=="__main__":
    print(json.dumps(check_sample(*map(Path,sys.argv[1:])),sort_keys=True,indent=2))
