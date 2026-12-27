"""Read both stored laws. Rebuild all grouping from individual outcomes and charge ledgers."""
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from fractions import Fraction as F
import gzip
from hashlib import sha256
import json
import multiprocessing
from pathlib import Path
import sys
from time import process_time_ns as cpu

from fresh_compare import Aggregate,Compare,decode,metrics
from fresh_splice import COHORTS,LAWS,pin,wire
from offset_scan import BATCH,ORDER,THRESHOLD,U,lock
from scale_audit import check

UNIT = 10**15
ETA = F(THRESHOLD,U)


def groups(pooled=False):
    return {(s,t,a):(Aggregate(),Aggregate(),Compare(),[0,0]) for t in LAWS for a in ORDER
            for s in ((*COHORTS,"pooled") if pooled else COHORTS)}


def one(job):
    start = cpu()
    orig,dest,i = job
    meta = json.loads((dest/f"report{i:04d}").read_bytes())
    old = gzip.decompress((orig/f"joint{i:04d}.gz").read_bytes())
    new = gzip.decompress((dest/f"output{i:04d}.gz").read_bytes())
    check(meta["batch"]==i and meta["after"]==pin(new) and meta["before"]==pin(old))
    before = json.loads(old)
    after = json.loads(new)
    check(len(before)==BATCH and len(after)==2*BATCH)
    item = groups()
    trace = sha256()
    for j,arms in enumerate(after):
        trace.update(wire(arms))
        row = before[j//2][j%2]
        split = COHORTS[j%2]
        check(row["split"]==split and row["index"]==i*BATCH+j//2)
        for law in LAWS:
            for arm in ORDER:
                o,n = row["laws"][law][arm],arms[arm][law]
                p,c = decode(o),decode(n)
                check(p[1]==c[1])
                a,b,cmp,tot = item[split,law,arm]
                a.add(p)
                b.add(c)
                cmp.add(c,p,metrics(*c,F(1)),metrics(*p,F(1)),n==o)
                diff = sum((c[0][x]-p[0][x])*(x-5*max(0,-x-ETA)) for x in c[0].keys()|p[0].keys())
                tot[0] += diff*UNIT//1
                tot[1] -= -diff*UNIT//1
    check(trace.hexdigest()==meta["trace"])
    return item,meta,cpu()-start


def combine(orig,dest,lo,hi):
    data = groups(True)
    by = {arm:Counter() for arm in ORDER}
    src,changed = sha256(),sha256()
    usage = [0,0]
    check(0==lo<hi<=512)
    with ProcessPoolExecutor(max_workers=5,mp_context=multiprocessing.get_context("spawn")) as p:
        for item,meta,used in p.map(one,[(orig,dest,i) for i in range(lo,hi)]):
            usage[0] += meta["cpu"]
            usage[1] += used
            i = meta["batch"]
            src.update(wire([i,meta["before"]]))
            changed.update(wire([i,meta["after"]]))
            for arm,calls in meta["calls"].items():
                by[arm].update(calls)
            for (s,t,arm),(o,n,cmp,tot) in item.items():
                for j in (s,"pooled"):
                    a,b,k,v = data[j,t,arm]
                    for left,right in ((a,o),(b,n)):
                        left.n += right.n
                        left.r.update(right.r)
                        left.c.update(right.c)
                    k.n += cmp.n
                    k.rows.update(cmp.rows)
                    k.damage += cmp.damage
                    for z in range(2):
                        v[z] += tot[z]
    report = {}
    for (s,t,arm),(o,n,k,v) in data.items():
        check(o.n==n.n==k.n==BATCH*hi*(1+int(s=="pooled")))
        old,new = o.bounds(),n.bounds()
        rec = k.report(new,old,False)
        check(rec["lo_1e15"][2]==rec["hi_1e15"][2]==0)
        report[s+"/"+t+"/"+arm] = dict(**rec,fixed=[v[0]//k.n,-(-v[1]//k.n)],
            original=[x*UNIT//1 for x in old[0]],modified=[x*UNIT//1 for x in new[0]])
    return dict(groups=report,first=lo,limit=hi,pairs=hi*BATCH,program=pin(wire(lock(orig,dest))),
                cpu_ns=usage,calls=by,before=src.hexdigest(),after=changed.hexdigest(),
                signs=["mean","negative_risk","negative_calls","objective"],unit=UNIT)


if __name__=="__main__":
    lo,hi,gen,src,terminal,independent,initial,offset,folder = sys.argv[1:]
    print(json.dumps(combine(Path(initial),Path(folder),int(lo),int(hi)),sort_keys=True,indent=2))
