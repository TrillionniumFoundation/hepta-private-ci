"""Same raw input representation for all four kernels."""
import json
from pathlib import Path
from statistics import median
import sys
from tempfile import TemporaryDirectory
from time import perf_counter_ns

import numpy as np

from planes_fixture import fixture
from planes_hia import dispatch, pack, unpack
from planes_read import check, choose, parse
from planes_validate import cases, compile_model
from planes_rows import rows


def bench(kernel,previous,nodes,table,n):
    order = (np.arange(4096)*4051+2026)%4096
    target = table[order].tobytes()
    batch = cases()[order].reshape(-1,n,6)
    factors = np.array([1024,256,64,16,4,1],dtype=np.uint16)
    def raw():
        out = []
        for x in batch:
            status, result = kernel.call(x.tobytes(),n)
            check(status==0,"raw call")
            out.append(result)
        return b"".join(out)
    def converted():
        return b"".join(unpack(dispatch(previous,pack(x)),n).tobytes() for x in batch)
    def traverse():
        return b"".join(bytes(choose(nodes,s) for s in x.tolist()) for x in batch)
    def expanded():
        return b"".join(table[x@factors].tobytes() for x in batch)
    ops = [raw,converted,traverse,expanded]
    times = {f.__name__:[] for f in ops}
    for f in ops:
        check(f()==target,"warmup")
    for k in range(8):
        order = ops[k%4:]+ops[:k%4]
        for fn in order[::1 if k<4 else -1]:
            t = perf_counter_ns()
            y = fn()
            elapsed = perf_counter_ns()-t
            check(y==target,"clock outputs")
            times[fn.__name__].append(elapsed)
    return dict(ns=times,median_ns={k:median(v) for k,v in times.items()},
                rows=4096,batches=len(batch))


def run(hia,compiler):
    with TemporaryDirectory() as tmp:
        d = Path(tmp)
        fixture(d)
        nodes = parse(d/"original.json",d/"original.npz")
        t = perf_counter_ns()
        graph = np.array([choose(nodes,s) for s in cases().tolist()],dtype=np.uint8)
        t1 = perf_counter_ns()
        new,_ = compile_model(d,"original",hia,compiler,rows)
        t2 = perf_counter_ns()
        old,_ = compile_model(d,"original",hia,compiler,suffix="_packed")
        t3 = perf_counter_ns()
        return dict(raw_compile_ns=t2-t1,original_compile_ns=t3-t2,table_ns=t1-t,
                    timing={n:bench(new,old,nodes,graph,n) for n in (1,4,8,16,32,64)})


if __name__ == "__main__":
    print(json.dumps(run(*map(Path,sys.argv[1:])),indent=2,sort_keys=True))
