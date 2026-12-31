"""Interleaved single-thread CPU measurements. Inputs are prefixes of panel rows, not token prefixes."""
from pathlib import Path
from contextlib import ExitStack
import os
import json
import sys
import time
import statistics
import datetime
import resource
sys.path.insert(0, str(Path(__file__).resolve().parent))
from premise import D, packet, panels, validate, check, np, sha
from native_pst import build
from oracle import floating, source_functions
from reader import protect,choose

WALL = time.perf_counter_ns
CPU = time.thread_time_ns


def snapshot():
    return dict(utc=datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"),
                load=list(os.getloadavg()),peak_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                threads=len(list(Path("/proc/self/task").iterdir())))


def trial(i,x,pkt,exact,fast,old):
    count = len(x)
    fn = {"f64":lambda:floating(pkt,x,old)[1],
          "exact":lambda:choose(exact(x)[:,260:])}
    for bits,func in fast.items():
        fn["direct"+str(bits)] = lambda f=func:choose(f(x)[:,28:])
        fn["safe"+str(bits)] = lambda f=func:protect(x,f,exact)["candidate"]
    keys = list(fn)
    expected = {k:g() for k,g in fn.items()}
    check(all(np.array_equal(expected[k],expected["exact"]) for k in keys if k.startswith("safe")))
    samples = {k:[] for k in keys}
    cpu = {k:[] for k in keys}
    repeats = 5 if count > 1 else 7
    group = 1 if count > 1 else 12
    for cycle in range(repeats):
        j = (3*cycle+i) % len(keys)
        order = keys[j:]+keys[:j]
        for k in (order if cycle%2 else order[::-1]):
            t,u = WALL(),CPU()
            for _ in range(group):
                v = fn[k]()
            cpu[k].append(CPU()-u)
            samples[k].append(WALL()-t)
            check(np.array_equal(v,expected[k]))
    med = {k:round(statistics.median(v)/count/group/1e3,4) for k,v in samples.items()}
    print(i, x.shape, med,flush=True)
    return dict(panel=i, rows=count, n=x.shape[1], x=sha(x.tobytes()), candidate=sha(expected["exact"].tobytes()),
                wall_ns=samples, cpu_ns=cpu, group=group, median_us=med,
                direct_disagreements={k:int(np.count_nonzero(v!=expected["exact"])) for k,v in expected.items()})


def main():
    check(all(os.environ.get(k)=="1" for k in ("OMP_NUM_THREADS","OPENBLAS_NUM_THREADS")))
    pkt = packet()
    old = source_functions()
    reports = json.loads((D/"BOUNDS.json").read_bytes())
    control = json.loads((D/"EXACT.json").read_bytes())
    affinity = sorted(os.sched_getaffinity(0))
    os.sched_setaffinity(0,{affinity[-1]})
    before = snapshot()
    data = []
    setup = {}
    with ExitStack() as stack:
        fast = {}
        for q in (None,20,24,52):
            start = WALL()
            unit,rec = stack.enter_context(build(pkt,q))
            setup[str(q)] = WALL()-start
            if q is None:
                exact = unit
                check(rec==control["receipt"])
            else:
                fast[q] = unit
                check(rec==reports["receipts"][str(q)])
        for i,name,x in panels():
            data.append(trial(i,x[:384],pkt,exact,fast,old))
            if i in (0,3,5):
                data.append(trial(i,x[:1],pkt,exact,fast,old))
    after = snapshot()
    check(before["threads"]==after["threads"]==1)
    result = dict(core=affinity[-1],before=before,after=after,setup_ns=setup,trials=data)
    payload = (json.dumps(result,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()
    if sys.argv[1:]==["--write"]:
        with (D/"TIMES.json").open("xb") as f:
            f.write(payload)
    print(len(payload),sha(payload),flush=True)


if __name__=="__main__":
    main()
