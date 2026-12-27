"""Matched indirect calls with and without host sorting. Only loads the bound HIA ELF."""
import argparse
import ctypes as c
from itertools import permutations
import json
import os
from pathlib import Path
import platform
import random
import subprocess
from tempfile import TemporaryDirectory
import time
import numpy as np
from hia_source import expected
from native_policy import Allocator,ELF
from prepare import sha
from sorted_hia import arguments
from saved import check


def quantiles(a):
    q = np.quantile(a,[.25,.5,.75])
    return dict(q25=float(q[0]),median=float(q[1]),q75=float(q[2]))


def run(kernel):
    pinned = False
    try:
        os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
        pinned = True
    except (AttributeError,OSError):
        pass
    rng = random.Random(20261224)
    x = [[rng.getrandbits(32 if i%4 else 2) for _ in range(5)] for i in range(4096)]
    rows = [(z,r) for z in x for r in range(16)]
    rng.shuffle(rows)
    costs = np.array([z+[r] for z,r in rows],dtype=np.uint32)
    ordered = np.array([arguments(z,r) for z,r in rows],dtype=np.uint32)
    ref = np.array([expected(z,r) for z,r in rows],dtype=np.uint32)
    out = np.zeros_like(ref)
    src = Path(__file__).with_name("bench_sample.c")
    flags = ["-std=c11","-O3","-fPIC","-shared","-fno-lto"]
    h = Allocator(kernel)
    stats = {}
    with TemporaryDirectory() as tmp:
        so = Path(tmp)/"compare.so"
        subprocess.run(["gcc",*flags,str(src),"-o",str(so)],check=True)
        mod = c.CDLL(str(so))
        f = mod.sweep
        f.argtypes = [c.c_void_p]*3+[c.c_size_t,c.c_size_t,c.c_int]
        f.restype = c.c_uint64
        methods = dict(hia=h.draw,direct=mod.direct,bits=mod.bits)
        for op in methods.values():
            op.argtypes = [c.c_uint32]*6
            op.restype = c.c_uint32
            check(all(op(*arguments(z,rank))==13 for z in x for rank in [16,2**32-1]),"sentinel")
        for sort,data in enumerate((ordered,costs)):
            groups = list(permutations(methods))*5
            rng.shuffle(groups)
            timings = {k:[] for k in methods}
            total = int(ref.sum())*4
            check(total>0, "checksum")
            def sample(key):
                args = (methods[key],data.ctypes.data,out.ctypes.data,len(data),4,sort)
                t = time.perf_counter_ns()
                result = f(*args)
                elapsed = time.perf_counter_ns()-t
                check(result==total and np.array_equal(out,ref),"sweep")
                return elapsed/(4*len(data))
            for key in methods:
                sample(key)
            for group in groups:
                for key in group:
                    timings[key].append(sample(key))
            times = {k:np.array(v) for k,v in timings.items()}
            stats["host_sort" if sort else "presorted"] = dict(
                ns={k:quantiles(a) for k,a in times.items()},
                hia_over_c={k:dict(**quantiles(times["hia"]/times[k]),
                    hia_faster=int((times["hia"]<times[k]).sum())) for k in ("direct","bits")},
                checksum=total,raw_ns_per_draw=timings)
        return dict(artifact=ELF,source=sha(src.read_bytes()),workload=sha(costs.tobytes()),
                    machine=platform.machine(),gcc=subprocess.check_output(["gcc","-dumpfullversion"],
                    text=True).strip(),flags=flags,pinned=pinned,rows=len(rows),invalid_per_method=len(x)*2,
                    draws_per_sample=4*len(rows),samples=30,errors=0,**stats)


if __name__=="__main__":
    p = argparse.ArgumentParser()
    p.add_argument("kernel",type=Path)
    p.add_argument("result",type=Path)
    a = p.parse_args()
    r = run(a.kernel)
    with a.result.open("x") as f:
        print(json.dumps(r,indent=2,sort_keys=True,allow_nan=False),file=f)
    for k in ("presorted","host_sort"):
        print(k,r[k]["ns"],r[k]["hia_over_c"])
