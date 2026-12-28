"""Replay and benchmark equivalent feedback and commitment planners.

Run as a script. No held-out labels are loaded; the only fine-score interface is
the read callback called by planner.execute, after all plans have been made.
"""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time

if __name__ == "__main__":
    for key in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS",
                "VECLIB_MAXIMUM_THREADS", "NUMEXPR_NUM_THREADS", "BLIS_NUM_THREADS"):
        os.environ[key] = "1"

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from planner import execute, fit, plan
from bridge import FLAGS, NativePlan, build

PIN = "e75e6748a4415e916df5e791db0716f0255b5967c3c612885b45c2f804bd84ae"


def digest(x):
    return hashlib.sha256(x.tobytes()).hexdigest()


def replay(coarse, fitted, native, acquire, expected):
    variants = {"full": {}, "balanced": {"balanced": True}, "neutral": {"eta": 0.}}
    checks, plans = {}, {}
    for name, kw in variants.items():
        ref = plan(fitted, coarse, **kw)
        new = native(coarse, **kw)
        fixed = native(coarse, commit_only=True, **kw)
        for trial in (new, fixed):
            np.testing.assert_array_equal(trial["static"], ref["static"])
            np.testing.assert_allclose(trial["price"], ref["price"], rtol=0, atol=2e-12)
        np.testing.assert_allclose(new["dynamic_price"], ref["dynamic_price"],
                                   rtol=0, atol=2e-12)
        for key in ("dynamic", "reallocate"):
            for a, b in zip(new[key], ref[key], strict=True):
                np.testing.assert_array_equal(a, b)
        checks[name] = {
            "max_price_error": max(float(np.max(np.abs(new[k] - ref[k])))
                                   for k in ("price", "dynamic_price")),
            "table_entries_checked": int(2*16*len(coarse)),
            "first_actions_checked": int(2*len(coarse)),
        }
        plans[name] = new
    # No post-purchase score or held-out truth may enter the planner.
    assignments = dict(fixed=np.full(len(coarse), 3, dtype=np.uint8),
                       static=plans["full"]["static"], balanced=plans["balanced"]["static"])
    for method, variant, field in [("dynamic", "full", "dynamic"),
                                   ("reallocate", "full", "reallocate"),
                                   ("balanced_dynamic", "balanced", "dynamic"),
                                   ("risk_neutral", "neutral", "dynamic")]:
        assignments[method] = execute(fitted, plans[variant][field], acquire)[0]
    hashes = {k: digest(m.astype("u1")) for k, m in assignments.items()}
    if hashes != {k: v["sha256"] for k, v in expected.items()}:
        raise ArithmeticError("mask digest mismatch")
    return dict(pairs=len(coarse), initial_score_sha256=digest(coarse),
                checks=checks, final_mask_sha256=hashes)


def measure(coarse, fitted, native, size, rounds):
    # Rotate the four implementations in a balanced Latin square. Each group
    # sees exactly the same block, including at batch size one.
    methods = (
        ("numpy_static", lambda x: plan(fitted, x, commit_only=True)),
        ("numpy_dynamic", lambda x: plan(fitted, x)),
        ("native_static", lambda x: native(x, commit_only=True)),
        ("native_dynamic", lambda x: native(x)),
    )
    for _, func in methods:
        func(coarse[:size])
    times = {k: [] for k, _ in methods}
    for i in range(rounds):
        offset = (i*size) % len(coarse)
        x = coarse[offset:offset+size]
        for k in (0, 1, 3, 2):
            name, func = methods[(i+k) % 4]
            start = time.perf_counter_ns()
            cpu = time.process_time_ns()
            result = func(x)
            run = time.process_time_ns()-cpu
            wall = time.perf_counter_ns()-start
            del result
            times[name].append([wall/size/1000, run/size/1000])
    summaries = {}
    for key, v in times.items():
        wall, cpu = np.asarray(v).T
        summaries[key] = dict(wall_q25_median_q75=np.quantile(wall, [.25, .5, .75]).tolist(),
                              cpu_median=float(np.median(cpu)))
    ratios = {}
    for a, b in [("numpy_dynamic", "native_dynamic"), ("numpy_static", "native_static"),
                 ("native_dynamic", "native_static"), ("numpy_dynamic", "numpy_static")]:
        ratios[a+"_over_"+b] = float(np.median(np.asarray(times[a])[:, 0] /
                                                np.asarray(times[b])[:, 0]))
    return dict(batch=size, rounds=rounds, us_per_pair=summaries, paired_wall_ratios=ratios)


def run(folder):
    expected = json.loads((HERE.parent/"results.json").read_text())
    with np.load(folder/"0.npz", allow_pickle=False) as source:
        if str(source["checkpoint"]) != PIN:
            raise ValueError("unrecognized training checkpoint")
        model = fit(source["s"], source["y"])
    cpuinfo = Path("/proc/cpuinfo")
    name = "unknown"
    if cpuinfo.exists():
        name = next((s.split(":", 1)[-1].strip() for s in cpuinfo.read_text().splitlines()
                     if s.startswith("model name")), name)
    report = dict(checkpoint=PIN, numpy=np.__version__,
                  compiler=subprocess.check_output(["g++", "--version"], text=True).splitlines()[0],
                  flags=FLAGS, cpu=name, worker_threads=1, splits={})
    with tempfile.TemporaryDirectory() as folder_build:
        native = NativePlan(build(folder_build), model)
        for i, split in enumerate(("normal", "stress"), 1):
            with np.load(folder/f"{i}.npz", allow_pickle=False) as source:
                if str(source["checkpoint"]) != PIN:
                    raise ValueError("unrecognized evaluation checkpoint")
                scores = source["s"]
            coarse = np.ascontiguousarray(scores[:, 0].reshape(-1, 2, 4, 4))
            fine = scores[:, 1].reshape(-1, 2, 4, 4)
            if len(coarse) != 4096:
                raise ValueError("unexpected size")

            def buy(rows, job, channel):
                return fine[rows, job, channel]

            item = replay(coarse, model, native, buy, expected[split]["methods"])
            item["timing"] = [measure(coarse, model, native, size, rounds)
                              for size, rounds in [(1, 128), (256, 32), (4096, 8)]]
            report["splits"][split] = item
    return report


if __name__ == "__main__":
    print(json.dumps(run(Path(sys.argv[1])), indent=2, allow_nan=False))
