"""Single-pass service bootstrapping. Pipes carry only candidate masks and counters."""
from contextlib import contextmanager
import hashlib
import json
from math import comb,ceil
from pathlib import Path
import struct
import subprocess
import sys
from time import perf_counter_ns as wall

import numpy as np

from ....data import require
from .. import fit
from ..context.explore import pack,unpack
from ..factors.training import summarize
from .learn import coverage,separate
from .service import Ordinary,sequence,replay,order,KEYS

HERE = Path(__file__).resolve().parent
PERIODS = (1,4,16,41)
N = 32
METRICS = struct.Struct("<"+"H"*len(KEYS))
CACHE = struct.Struct("<HHH")


def endpoint(repo,side,reader,writer):
    client = Ordinary(repo)
    def sync(live):
        writer.write(pack(live))
        writer.flush()
        shared = unpack(reader.read(21))
        require(not (shared & ~live).any(),"no new candidates")
        return shared
    for r in range(N):
        local = order(r).reshape(2,41)[side]
        for b in PERIODS:
            _,row = sequence(client,local,b,sync)
            writer.write(METRICS.pack(*(row[k] for k in KEYS)))
            writer.flush()
    writer.write(CACHE.pack(*client.cache()))
    writer.flush()


@contextmanager
def workers(repo):
    pair = []
    try:
        for side in range(2):
            pair.append(subprocess.Popen(
                [sys.executable,"-B","-m","generation.lexical.repair.handoff.train",
                 "endpoint",str(repo),str(side)],stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,stderr=subprocess.PIPE))
        yield pair
    finally:
        for process in pair:
            process.stdin.close()
        for process in pair:
            require(process.wait()==0 and not process.stderr.read(),"service process")
            process.stdout.close()
            process.stderr.close()


def combine(a,b):
    return {k:a[k]+b[k] for k in KEYS}


def describe(rows,ends):
    result = {k:summarize([s[k] for s in rows]) for k in KEYS}
    result["before_per_endpoint"] = result.pop("before")["mean"]/ends
    result["after_first_per_endpoint"] = result.pop("after")["mean"]/ends
    result["first_mean_requests"] = result.pop("first_cost")["mean"]/ends
    for k in ("teacher","student"):
        count = result[k]["mean"]
        bill = 6*count+result[k+"_writes"]["mean"]
        result[k+"_requests"] = bill
        result[k+"_cost_per_case"] = bill/count
    result["after_escalation_per_case"] = result["teacher_cost_per_case"]-5
    result["independent_fraction"] = result["independent"]["mean"]/82
    return result


def stats(size):
    q,n,w = size
    return dict(ask_sets=q,distinct_actions=n,writes=w,requests=q*5+n+w)


def prepare(repo):
    started = wall()
    models,diagnostics = {},{}
    readings = {str(b):[] for b in PERIODS}
    sizes = []
    with workers(repo) as pair:
        for r in range(N):
            for b in PERIODS:
                name = str(b)
                for _ in range(ceil(41/b)):
                    masks = [unpack(p.stdout.read(21)) for p in pair]
                    merged = masks[0]&masks[1]
                    for process in pair:
                        require(process.stdin.write(pack(merged))==21,"broadcast")
                        process.stdin.flush()
                data = [dict(zip(KEYS,METRICS.unpack(p.stdout.read(METRICS.size)))) for p in pair]
                for row in data:
                    require(row["teacher"]<=9 and row["student"]+row["teacher"]==41,"endpoint bound")
                readings[name].append(combine(*data))
                models[r,name] = merged
        for proc in pair:
            sizes.append(stats(CACHE.unpack(proc.stdout.read(CACHE.size))))
    times = dict(dual_wall_ns=wall()-started)
    for k,rows in readings.items():
        desc = describe(rows,2)
        desc["rounds"] = ceil(41/int(k))
        desc["bytes_per_two_way_run"] = desc["rounds"]*4*21
        diagnostics[k] = desc
    started = wall()
    client = Ordinary(repo)
    # This reference runs on an untouched process-local cache.
    full = replay(client,range(82))
    baseline = stats(client.cache())
    x = np.array([client.ask(i) for i in range(82)],bool)
    rows = []
    for r in range(N):
        ids = order(r)
        serial,row = sequence(client,ids)
        require(row["teacher"]<=9,"serial bound")
        rows.append(row)
        models[r,"serial"] = serial
        models[r,"initial_five"] = replay(client,ids[:5])
        models[r,"same_count"] = replay(client,ids[:row["teacher"]])
    diagnostics["serial"] = describe(rows,1)
    times["single_wall_ns"] = wall()-started
    started = wall()
    count,chosen = separate(x)
    require(chosen is not None,"five rows required by registered separation protocol")
    minimum = replay(client,chosen)
    require(coverage(minimum)==256,"successful five labels")
    times["search_wall_ns"] = wall()-started
    models[0,"all"] = full
    models[0,"separation"] = minimum
    digest = hashlib.sha256()
    cover = {}
    for key in sorted(models):
        value = models[key]
        digest.update(pack(value))
        cover.setdefault(key[1],[]).append(coverage(value))
    return dict(digest=digest.hexdigest(),runs=diagnostics,normal=baseline,
                coverage={k:summarize(v) for k,v in cover.items()},
                count_five=count,total_five=comb(82,5),
                communication=dict(total_mask_bytes=N*sum(diagnostics[str(b)]["bytes_per_two_way_run"]
                                                         for b in PERIODS),
                                   counters_bytes=2*N*len(PERIODS)*METRICS.size+2*CACHE.size),
                cache=sizes+[stats(client.cache())]),times,models


if __name__=="__main__":
    if sys.argv[1]=="endpoint":
        require(len(sys.argv)==4 and sys.argv[3] in ("0","1") and not sys.stdin.isatty()
                and not sys.stdout.isatty(),"internal endpoint")
        endpoint(Path(sys.argv[2]),int(sys.argv[3]),sys.stdin.buffer,sys.stdout.buffer)
    else:
        report,timing,_ = prepare(Path(sys.argv[1]))
        print(json.dumps(timing,indent=2,sort_keys=True),file=sys.stderr)
        fit.emit(report)
