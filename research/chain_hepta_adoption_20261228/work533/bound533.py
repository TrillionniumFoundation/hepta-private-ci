"""Pin the exact upstream comparison experiment and sharpen its integer bound."""
from fractions import Fraction
from pathlib import Path
import gzip
import hashlib
import io
import json
import sys
import tempfile
import unittest


REF = "24bc6b3d7f50cb6fad647b50b2218c488c79b545"
SOURCES = {
    "gain_bounds.py": "b17f52334451db7aef60be5869477a8d891fe6c5",
    "test_gain_bounds.py": "462636d2b2a2e1688c919633f80a87623736ada3",
    "qualify.py": "e7da77841f8027a283fb21fadc10d117994d0527",
    "build_hia.py": "5358f88437f3ff269a4ea587ad36b46c1eb571f1"
}


def need(x, what):
    if not x:
        raise ValueError(what)


def inputs(directory):
    for n, oid in SOURCES.items():
        b = (directory/n).read_bytes()
        need(hashlib.sha1(b"blob %d\0" % len(b) + b).hexdigest() == oid, n)
    sys.path.insert(0, str(directory.resolve()))
    import qualify
    import test_gain_bounds
    suite = unittest.defaultTestLoader.loadTestsFromModule(test_gain_bounds)
    result = unittest.TextTestRunner(stream=io.StringIO()).run(suite)
    need(result.testsRun == 11 and not result.skipped and result.wasSuccessful(), "unit tests")
    return qualify


def run(directory):
    engine = inputs(directory)
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp) / "traces"
        brief = engine.qualify(folder)
        detail = json.loads((folder / "RESULT.json").read_bytes())
        need(brief["runs"] == 32 and brief["transitions"] == 13440 and
             brief["coordinate_updates"] == 53760 and brief["all_checked"] is True, "coverage")
        data, suffixes = [], []
        expected = {(s, d, k) for s in (0, 1, 17, 97) for d in (0, 1, 3, 9)
                    for k in ("synchronous", "round_robin")}
        for r in detail["results"]:
            key = (r["seed"], r["max_delay"], r["schedule"])
            expected.remove(key)
            compressed = (folder / r["trace"]).read_bytes()
            need(hashlib.sha256(compressed).hexdigest()==r["packed_sha256"], "packed")
            b = gzip.decompress(compressed)
            need(len(b)==r["trace_bytes"] and hashlib.sha256(b).hexdigest()==r["trace_sha256"], "raw")
            data.append(assess(key, json.loads(b), r, suffixes))
        need(not expected, "all trajectories required")
        return dict(after_protocol=suffixes, commit=REF, tests=11, protocol=brief, measurements=data,
                    raw_bytes=sum(r["trace_bytes"] for r in detail["results"]),
                    trace_sha256=[r["trace_sha256"] for r in detail["results"]])

def ceiling(x, y, mode):
    # (1/2,1/4) and (5/8,1/8) respectively.
    return (2*x+y+3)//4 if mode==0 else (5*x+y+7)//8


def coarse(m):
    return (3*m+3)//4+8


def continuation(history, delay, seed):
    # One active row per step. Compute the jointly attainable maximal path,
    # recording a feasible witness for every chosen mode and pair of lags.
    window = [row.copy() for row in history[-1-delay:]]
    decisions = []
    last = 420 if max(window[-1])>35 else None
    while max(map(max,window))>35:
        t = 420+len(decisions)
        need(t<4000, "continuation")
        i = (t+seed)%7
        peak = [max(v[j] for v in window) for j in range(7)]
        bound = max(ceiling(peak[i],peak[(i+1)%7],0),
                    ceiling(peak[i],peak[(i-1)%7],1))+8
        # Direct enumeration is independent of the peak-value calculation.
        value, mode, dx, dy = max(
            (ceiling(window[-1-x][i], window[-1-y][(i+1 if k==0 else i-1)%7],k)+8, k,x,y)
            for k in (0,1) for x in range(delay+1) for y in range(delay+1))
        need(value==bound, "attainable maximum")
        z = window[-1].copy()
        z[i] = value
        decisions.append([mode,dx,dy,value])
        if max(z)>35:
            last = t+1
        window = window[1:]+[z]
    return dict(seed=seed, initial_max=max(history[-1]), initial_window=max(map(max,history[-1-delay:])),
                permanent_entry=last+1 if last is not None else 420,
                window_clear=420+len(decisions),
                witness_sha256=hashlib.sha256(json.dumps(decisions,separators=(",",":")).encode()).hexdigest())


def assess(key, payload, r, suffixes):
    seed, delay, schedule = key
    sweep = 1 if schedule == "synchronous" else 7
    initial = payload["initial_history"]
    need(len(initial)==delay+1 and all(len(v)==7 for v in initial), "history")
    actual, worst = list(initial), list(initial)
    start = m = max(35, max(map(max, initial)))
    frontier = [0]*7
    next_drop = sweep
    old_final = None
    strict_old = strict_new = updates = 0
    times = [0, 0, 0]
    for t, (mode, active, d, y) in enumerate(payload["events"], start=1):
        want = list(range(7)) if sweep==1 else [(t-1+seed)%7]
        need(active==want and mode in (0, 1) and len(y)==7, "schedule")
        need(len(d)==7 and all(len(row)==7 and all(type(v) is int and
             0<=v<=delay for v in row) for row in d), "delay")
        z = worst[-1].copy()
        for i in range(7):
            if i not in active:
                need(y[i]==actual[-1][i], "held")
                continue
            j = (i+1 if mode==0 else i-1)%7
            def predict(history):
                return ceiling(history[-1-d[i][i]][i],history[-1-d[i][j]][j],mode)
            residual = y[i]-predict(actual)
            need(type(residual) is int and 0<=residual<=8, "integer noise")
            z[i] = predict(worst)+8
            updates += 1
            frontier[i] = t
        need(t<sweep or min(frontier)>t-sweep, "fairness")
        actual.append(y)
        worst.append(z)
        if t==next_drop:
            m = coarse(m)
            next_drop += sweep+delay
        old_final = 36 + Fraction(3,4)**(t//(sweep+delay))*(start-36)
        need(all(0<=a<=b<=m for a,b in zip(y,z)) and m<=old_final, "nested bounds")
        strict_old += m<old_final
        strict_new += max(z)<m
        for i,v in enumerate((y,z,[m])):
            if max(v)>35:
                times[i]=t
    need(len(actual)==delay+1+420 and updates==420*7//sweep, "length")
    need(Fraction(r["check"]["final_envelope"])==old_final and
         Fraction(r["check"]["final_normalized_error"])==max(y), "upstream")
    # Zero means no observed entry by t=420. For actual, only the suffix is claimed.
    if delay==9 and sweep==7:
        suffixes.append(continuation(actual,delay,seed))
    return [seed,delay,sweep,max(y),max(z),m,strict_old,strict_new,
            *[t+1 if t<420 else 0 for t in times]]


def finalize(d):
    need(len(d["after_protocol"])==4, "long-delay cases")
    rows = d["measurements"]
    d["columns"] = ["seed","delay","sweep","observed_final","fixed_schedule_worst_final",
                    "uniform_final","uniform_strict_steps","fixed_strict_steps",
                    "observed_suffix_35","fixed_suffix_35","uniform_suffix_35"]
    d["totals"] = dict(uniform_strict_steps=sum(r[6] for r in rows),
                      fixed_strict_steps=sum(r[7] for r in rows),
                      suffix_runs=[sum(r[i]>0 for r in rows) for i in (8,9,10)],
                      final_maxima=[max(r[i] for r in rows) for i in (3,4,5)])
    # Equality witnesses are admissible under the two modes, all delays, either schedule.
    need(all(ceiling(35,35,k)+8==35 for k in (0,1)), "attainment")
    need(coarse(36)==35 and coarse(35)==35, "boundary")
    return d


if __name__ == "__main__":
    directory = Path(sys.argv[1]) if len(sys.argv)>1 else Path(__file__).resolve().parent
    print(json.dumps(finalize(run(directory)), sort_keys=True, separators=(",",":")))
