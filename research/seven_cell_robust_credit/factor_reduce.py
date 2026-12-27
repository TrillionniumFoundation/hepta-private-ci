"""Ten policies on one observed tape. Keep mixture CVaR and per-world failures separate."""
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from fractions import Fraction as F
import gzip
from hashlib import sha256
import json
import multiprocessing as mp
from pathlib import Path
import sys
from time import process_time_ns as cpu,perf_counter_ns as wall

from factor_run import ARM,BATCH,N,RECEIPT,itempath,manifest
from fresh_compare import Aggregate,Compare,LABELS,GRID,decode,metrics
from fresh_splice import HERE,COHORTS,LAWS,pin,wire
from scale_audit import check

ARMS = ("E6","interval")+ARM
PAIRS = tuple((k,"E6") for k in ARMS[1:])+tuple(("interval",k) for k in ARM)
SCALE = 10**15


def groups(pooled=False):
    return {(j,l):({arm:Aggregate() for arm in ARMS},{p:Compare() for p in PAIRS})
            for j in (COHORTS+("pooled",) if pooled else COHORTS) for l in LAWS}


def process(args):
    begin = cpu()
    root,trial,i = args
    by = groups()
    info = json.loads((trial/f"done{i:04d}").read_bytes())
    old = gzip.decompress((root/f"joint{i:04d}.gz").read_bytes())
    new = gzip.decompress(itempath(trial,i).read_bytes())
    check(i==info["batch"] and pin(old)==info["old"] and pin(new)==info["sha"])
    raw = json.loads(new)
    previous = json.loads(old)
    check(len(previous)*2==len(raw)==BATCH*2)
    for k,row in enumerate(raw):
        j = COHORTS[k%2]
        item = previous[k//2][k%2]
        check(item["split"]==j and item["index"]==BATCH*i+k//2 and set(row)==set(ARM))
        for law in LAWS:
            full,compare = by[j,law]
            entries = dict(item["laws"][law])
            check(set(entries)=={"E6","interval"})
            entries.update({arm:row[arm][law] for arm in ARM})
            seen,pmf,values = {},{},{}
            for a,x in entries.items():
                key = tuple(map(tuple,x))
                if key not in seen:
                    pair = decode(x)
                    seen[key] = pair,metrics(*pair,F(1))
                pmf[a],values[a] = seen[key]
                full[a].add(pmf[a])
            for (a,b),cmp in compare.items():
                if entries[a]==entries[b]:
                    cmp.n += 1
                    for label in ("equal_joint","equal_payoff","equal_calls","dominates_or_equal"):
                        cmp.rows[label] += 1
                else:
                    cmp.add(pmf[a],pmf[b],values[a],values[b],False)
    return [i,info["old"],info["sha"]],by,cpu()-begin


def interaction(val):
    # (Q46+HIA - Q46) - (E6+threshold - E6). HIA and threshold may differ.
    weights = {"interval":1,"Q46":-1,"analytic":-1,"E6":1}
    out = []
    for s in (1,-1):
        cols = [val[a][int(s*d<0)] for a,d in weights.items()]
        v = [sum(x*d for x,d in zip(c,weights.values(),strict=True)) for c in zip(*cols,strict=True)]
        out.append([s*(s*x*SCALE//1) for x in v])
    check(all(a<=b and b-a<=10 for a,b in zip(*out,strict=True)))
    return out


def batch(root,trial,begin,end):
    start = wall()
    check(0<=begin<end<=N//BATCH)
    check(pin((root/"complete").read_bytes())==RECEIPT and (trial/"seal").read_bytes()==manifest())
    by = groups(True)
    ids = []
    total = 0
    tasks = ((root,trial,i) for i in range(begin,end))
    with ProcessPoolExecutor(max_workers=4,mp_context=mp.get_context("spawn")) as pool:
        for receipt,sub,duration in pool.map(process,tasks):
            ids.append(receipt)
            total += duration
            for (j,l),(data,comp) in sub.items():
                for split in (j,"pooled"):
                    full,compare = by[split,l]
                    for k,obj in data.items():
                        full[k].n += obj.n
                        full[k].r.update(obj.r)
                        full[k].c.update(obj.c)
                    for k,obj in comp.items():
                        compare[k].n += obj.n
                        compare[k].damage += obj.damage
                        compare[k].rows.update(obj.rows)
            if len(ids)%32==0:
                print("recomputed",len(ids)*BATCH,file=sys.stderr,flush=True)
    full_run = begin==0 and end*BATCH==N
    if full_run:
        log = json.loads((trial/"complete").read_bytes())
        check(log["fingerprint"]==pin(wire(ids)) and log["seal"]==pin(manifest()))
        ref = json.loads((HERE/"pairlog_empirical.json").read_bytes())
    result = {}
    for (j,l),(full,compare) in by.items():
        n = (end-begin)*BATCH*(1+int(j=="pooled"))
        check(all(x.n==n for x in (*full.values(),*compare.values())))
        values = {k:d.bounds() for k,d in full.items()}
        tests = {}
        for (a,b),cmp in compare.items():
            for label in ("equal_joint","equal_payoff","equal_calls","dominates_or_equal",
                          "component_decline","j_positive","j_negative"):
                cmp.rows[label] += 0
            v = cmp.report(values[a],values[b],False)
            tests[a+"-"+b] = [v["lo_1e15"],v["hi_1e15"],int(v["empirical"]),
                               [cmp.rows[t] for t in LABEL_COUNTER]]
            if full_run and (a,b)==("interval","E6"):
                src = ref["groups"][j+"/"+l]
                check(all(src[k]==v[k] for k in v))
        result[j+"/"+l] = dict(n=n,comparisons=tests,interaction=interaction(values))
    return dict(pairs=(end-begin)*BATCH,limits=[begin,end],complete=full_run,
                pmfs=(end-begin)*BATCH*4*len(ARMS),fingerprint=pin(wire(ids)),
                labels=LABELS,scale=SCALE,counters=LABEL_COUNTER,grid=GRID,groups=result,
                population_test=False,worker_cpu_ns=total,wall_ns=wall()-start)


LABEL_COUNTER = ("equal_joint","equal_payoff","equal_calls","dominates_or_equal",
                 "component_decline","j_positive","j_negative")

if __name__=="__main__":
    result = batch(Path(sys.argv[1]),Path(sys.argv[2]),int(sys.argv[3]),int(sys.argv[4]))
    print(json.dumps(result,sort_keys=True,separators=(",",":")))
