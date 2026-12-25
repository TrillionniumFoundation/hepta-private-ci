"""Run every Q24 portfolio through a pinned native scalar and enclose its regret on the same shocks."""
import ctypes
import hashlib
import json
from pathlib import Path
import sys
import numpy as np
from scipy.special import ndtr

from av_data import digest, dump
from debit import UNIT
from merton_signal import check, committed, EQUAL
from resource_opt import require
from signal_bounds import LIMIT, enclosed, feedback, interval, tail
from spread import spread, workload

ELF = "3bdddfd98a67e027e18650b40688e2326696025de4cb1aa583061703c718e2f7"


def bind(path):
    stamp = json.loads(Path("spread-build.json").read_bytes())
    payload = (json.dumps(workload(), separators=(",", ":"))+"\n").encode()
    require(stamp["source"] == digest("spread.hia") and stamp["workload"] == hashlib.sha256(payload).hexdigest()
            and stamp["shared"] == digest(path) == ELF and stamp["backend"] == "hia-direct"
            and not stamp["llvm"] and not stamp["external_assembler"] and stamp["core_admitted"]
            and not stamp["adopted"] and [c["claim"] for c in stamp["checks"] if c["status"] == "proved"]
            == ["core_admission", "encoding_check", "lowering_refinement"], "artifact")
    entry = ctypes.CDLL(str(path.resolve())).spread
    entry.argtypes = [ctypes.c_uint32]*4
    entry.restype = ctypes.c_uint32
    require(digest(path) == ELF, "image changed")
    return entry


def boundary(fn):
    checks = [case["arguments"] for case in workload()["cases"]]
    rng = np.random.default_rng(512198)
    tests = rng.integers(0, UNIT+1, (8192, 3))
    tests[::2].sort(axis=1)
    for k in range(3):
        tests[k, k] = 2**32-1
    checks.extend([i, *row] for row in tests.tolist() for i in range(4))
    bad = 0
    for case in checks:
        value = fn(*case)
        require(value == spread(*case), "native partition")
        bad += value == UNIT+1
    return dict(calls=len(checks), rejected=bad)


def deploy(fn, x):
    check(x)
    cuts = np.rint(UNIT*x.cumsum(1)[:, :3]).astype(np.int64)
    ref = np.diff(cuts, axis=1, prepend=0, append=UNIT)
    actual = np.array([[fn(i, *row) for i in range(4)] for row in cuts.tolist()], dtype=np.int64)
    require(np.array_equal(actual, ref) and (actual.sum(1) == UNIT).all() and actual.min() >= 0,
            "exact allocation")
    err = abs(UNIT*x-actual).max()
    require(err <= 1.+1.e-8, "one tick")
    return actual/UNIT, dict(calls=int(actual.size), rows=len(actual), max_ticks=float(err),
                quantities=hashlib.sha256(actual.astype("<u4").tobytes()).hexdigest())


def paired(u, b, grid, uq, bq):
    """Bound F(q)-F(p) by the two endpoint tangents. No separate evaluation gap is charged."""
    r = LIMIT/len(b)
    prob = ndtr(-abs(grid)+r)-ndtr(-abs(grid)-r)
    data = []
    for i, (a, y) in enumerate(((u, b), (uq, bq))):
        _, first, second = enclosed(grid, r, a, y)
        v = np.zeros_like(grid)
        for d, bounds in [(uq-u, first), (bq-b, second)]:
            v += np.where(d >= 0., d*bounds[i], d*bounds[1-i]).sum(1)
        data.append(float(prob @ v+(-tail(u) if i == 0 else tail(uq))))
    require(data[0] <= data[1], "paired support")
    return data


def run(path):
    source = json.loads(Path("signal-results.json").read_bytes())
    require(all(digest(k) == v for k, v in source["sources"].items()), "real control")
    fn = bind(path)
    test = boundary(fn)
    results = {}
    for k in ("dynamic", "independent", "commit", "equal"):
        plan = (source["candidates"][k][-1] if k != "equal" else
                dict(first=EQUAL.tolist(), last=EQUAL.tolist()))
        fixed = plan["last"] is not None
        u, grid, b = feedback(k, plan, 1 if fixed else 65536)
        deployed, rec = deploy(fn, np.vstack((u, b)))
        uq, bq = deployed[0], deployed[1:]
        if fixed:
            value = committed(uq, bq[0])
            prior = source["fixed" if k == "commit" else "equal"]
            rec.update(loss=value["loss"], exact=value["ce"][0], delta=value["loss"]-prior["loss"])
        else:
            result = interval(uq, bq, 16, k == "dynamic")
            change = paired(u, b, grid, uq, bq)
            ref = next(r for r in source["outcomes"] if r["kind"] == k and r["rows"] == len(grid))
            require(result["lower"] <= ref["upper"]+change[1] and
                    result["upper"] >= ref["lower"]+change[0], "independent enclosures")
            rec.update(bounds=result, delta=change)
        results[k] = rec
    return dict(elf=ELF, tests=test, plans=results, calls=sum(r["calls"] for r in results.values()),
                sources={k: digest(k) for k in ("native_spread.py", "spread.hia", "spread.py",
                    "spread-build.json", "signal-results.json")})


if __name__ == "__main__":
    dump(Path("spread-results.json"), run(Path(sys.argv[1])))
