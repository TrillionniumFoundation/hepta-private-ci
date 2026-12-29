"""Additional paired local benchmark. Timing is not a promotion criterion."""
from argparse import ArgumentParser
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter_ns
import numpy as np
from .run import MANIFEST,PREVIOUS,encode
from .isolated import Partition,Installed
from ..retain_20261228.field import Stem,Table,Physical,Accumulator,query,require
from ..retain_20261228.protocol import Dictionary,operations
from ..retain_20261228.store import Store


def measure(models,supplement,bench,work):
    expected = json.loads(PREVIOUS.read_bytes())["physical"]["ledger"]
    baseline = Stem(models,supplement)
    revised = Installed(models,supplement)
    revised.install(bench/"patch",json.loads(MANIFEST.read_bytes())["0.1B"],work)
    kernel = Accumulator(work)
    group = [("table",Table(),baseline),("original",Physical(baseline,kernel),baseline),
             ("isolated",Partition(revised,kernel),revised)]
    stores = {}
    records = {}
    durations = {}
    for name,engine,parent in group:
        store = Store(work/name,engine,parent)
        store.initialize()
        stores[name] = store
        records[name] = []
        durations[name] = []
    keys = [query(i,baseline.lexicon) for i in range(80)]
    oracle = Dictionary()
    order = list(stores)
    for gen,(_,owner,key,op,arg) in enumerate(operations(),1):
        serial = oracle.revisions[owner]
        want = oracle.put(owner,key,op,arg)
        for name in order:
            store = stores[name]
            start = perf_counter_ns()
            seen = store.apply(owner,owner,serial,keys[key],op,arg)
            written = perf_counter_ns()
            single = store.lookup(keys[key],owner)
            merged = store.lookup(keys[key])
            end = perf_counter_ns()
            require(seen==want and single==(gen,serial+1,want[-1]) and merged==(gen,oracle.lookup(key)),
                    "timed operation mismatch")
            durations[name].append([written-start,end-written])
            records[name].append([*seen,owner,key,op,merged])
        order.append(order.pop(0))
    require(kernel.calls==1936,"accumulation count")
    summary = {}
    for name in order:
        require(sha256(json.dumps(records[name]).encode()).hexdigest()==expected,"timed trace")
        a = np.array(durations[name])/1e6
        summary[name] = dict(mean_ms=a.mean(axis=0).tolist(),median_ms=np.median(a,axis=0).tolist(),
                             p95_ms=np.quantile(a,.95,axis=0).tolist(),
                             snapshot_bytes=stores[name].current.stat().st_size,
                             snapshot_sha256=sha256(stores[name].current.read_bytes()).hexdigest())
    return dict(operations=gen,ledger=expected,kernel_calls=kernel.calls,
                added_readout_bytes=revised.mapping.nbytes,time_copy_bytes=revised.time.nbytes,
                paired_order=["apply","single_and_merged"],paths=summary)


if __name__=="__main__":
    parser = ArgumentParser()
    for key in ("models","supplement","bench","work"):
        parser.add_argument(key,type=Path)
    a = parser.parse_args()
    with TemporaryDirectory(dir=a.work) as tmp:
        print(encode(measure(a.models,a.supplement,a.bench,Path(tmp))).decode(),end="")
