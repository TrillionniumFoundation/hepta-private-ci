"""Three independent timed passes. No reference scoring until all decisions are frozen."""
import argparse
import hashlib
import json
from pathlib import Path
import platform
import resource
import subprocess
from time import perf_counter_ns

import numpy as np
import scipy
import sklearn
from threadpoolctl import threadpool_info, threadpool_limits

from .... import clinc as c
from ... import algebra as a, study as base
from ...factor import study as previous, triangular as t
from .. import low, study as old
from . import route

HERE = Path(__file__).parent
SEED, ROUNDS = 150514, 3


def fingerprint(batch):
    receipt = hashlib.sha256()
    for n, out in batch.items():
        receipt.update(c.canonical([n, out.attempts]))
        for field in (out.scores, out.radius, out.gap, out.action, out.stage):
            receipt.update(field.tobytes())
    return receipt.digest()


def timed_runs(fn, x, target, z, pool):
    rng = np.random.default_rng(SEED)
    clocks, decisions, receipts, orders = {m: [] for m in route.MODES}, {}, {}, []
    for repeat in range(ROUNDS):
        order = rng.permutation(route.MODES).tolist()
        orders.append(order)
        for mode in order:
            batch, times = route.replay(mode, fn, x, target, z, pool)
            clocks[mode].append(times)
            identity = fingerprint(batch)
            if repeat == 0:
                decisions[mode] = batch
                receipts[mode] = identity
            elif receipts[mode] != identity:
                raise ArithmeticError("repeated decisions or score certificates changed")
            del batch
    return decisions, dict(seed=SEED, orders=orders, samples_ms=clocks,
                           summary_ms={key: a.extrema([row["wall"] for row in samples])
                                       for key, samples in clocks.items()},
                           exactly_repeated=True)


def error_report(out, scores, active):
    if not active.any():
        return None
    selection = out.action[active]
    different = int((selection != scores[active].argmax(axis=1)).sum())
    deviation = np.max(np.abs(scores[active]-out.scores[active]), axis=1)
    radii = out.radius[active]
    slack = out.gap[active]-2.*radii
    return dict(rows=len(selection), different=different, max_radius=float(np.max(radii)),
                max_error=float(np.max(deviation)), max_ratio=float(np.max(deviation/radii)),
                min_slack=float(np.min(slack)), outside=int((deviation > radii).sum()))


def evaluation(batch, scores):
    stages = {}
    for name, attempt in batch.attempts.items():
        served = batch.stage == route.STAGES.index(name)
        if int(served.sum()) != attempt["served"]:
            raise ArithmeticError("missing stage decisions")
        stages[name] = dict(**attempt, evidence=error_report(batch, scores, served))
    return dict(stages=stages, all=error_report(batch, scores, batch.stage >= 0),
                abstain=int((batch.stage < 0).sum()))


def evaluate(x, y, z, pool, decisions):
    out = []
    for step in old.STEPS:
        ref = previous.reference(x, y, pool[:step])[0]
        scores = z @ ref.w
        out.append(dict(step=step, modes={m: evaluation(batch[step], scores)
                                         for m, batch in decisions.items()}))
    return out


def verify_prior(rows, features):
    prior = json.loads((HERE.parent/"results.json").read_bytes())
    if prior["features"] != features:
        raise ValueError("changed frozen basis")
    for row, previous_row in zip(rows, prior["checkpoints"], strict=True):
        if row["step"] != previous_row["step"]:
            raise ValueError("checkpoint mismatch")
        for suffix, model in (("f32", "float32"), ("i8", "int8")):
            archived = previous_row["modes"][model]
            current = row["modes"]["control_"+suffix]
            if archived["abstain"] != current["abstain"]:
                raise ArithmeticError("previous abstentions not reproduced")
            for key, stage in (("checked", "endpoint"), ("retry", "rescore"), ("direct", "full")):
                for count in ("rows", "served"):
                    if archived[key][count] != current["stages"].get(stage, {}).get(count, 0):
                        raise ArithmeticError("previous counts not reproduced")


def summary(rows):
    summary = {}
    for mode in route.MODES:
        selected = [r["modes"][mode] for r in rows]
        checks = [item["all"] for item in selected if item["all"] is not None]
        full = sum("full" in v["stages"] for v in selected)
        summary[mode] = dict(full=full, max_abstain=max(v["abstain"] for v in selected),
                             max_different=max(v["different"] for v in checks),
                             max_radius=max(v["max_radius"] for v in checks),
                             max_error=max(v["max_error"] for v in checks),
                             max_ratio=max(v["max_ratio"] for v in checks),
                             min_slack=min(v["min_slack"] for v in checks),
                             max_outside=max(v["outside"] for v in checks),
                             endpoint=[v["stages"]["endpoint"]["served"] for v in selected])
    return summary


def run(root):
    overall = perf_counter_ns()
    release, train, y, mask, test, _ = base.data(root)
    pool = previous.candidates(mask)
    frozen = np.zeros(len(train), dtype=bool)
    frozen[pool] = True
    (x, z, fingerprint), features_ms = base.timed(base.representation, train, frozen, test)
    target = np.eye(150)[y]
    start = perf_counter_ns()
    with low.kernel() as fn:
        compile_ms = old.elapsed(start)
        decisions, timings = timed_runs(fn, x, target, z, pool)
    # Every route has returned. Only now can the independent survivor oracle run.
    start = perf_counter_ns()
    rows = evaluate(x, target, z, pool, decisions)
    verify_prior(rows, fingerprint)
    audit_ms = old.elapsed(start)
    threads = [{k: item[k] for k in ("internal_api", "num_threads", "version")}
               for item in threadpool_info()]
    if any(item["num_threads"] != 1 for item in threads):
        raise RuntimeError("multi-thread library")
    sources = ("PLAN.md", "guard.py", "route.py", "study.py", "../rank32.c", "../study.py",
               "../bound.py", "../low.py", "../results.json", "../../factor/study.py",
               "../../factor/triangular.py", "../../study.py", "../../algebra.py",
               "../../../clinc.py", "../../../sparse_core.py", "../../../clinc_freeze.json")
    return dict(release=release, features=fingerprint, train=len(train), basis=int((~frozen).sum()),
                width=x.shape[1], test=len(test), classes=target.shape[1],
                checkpoints=rows, summary=summary(rows), timings=timings,
                features_ms=features_ms, compile_ms=compile_ms, after_ms=audit_ms,
                environment=dict(python=platform.python_version(), os=platform.system(),
                                 numpy=np.__version__, scipy=scipy.__version__,
                                 sklearn=sklearn.__version__, threads=threads, flags=t.FLAGS,
                                 compiler=subprocess.check_output(["cc", "--version"],
                                                                  text=True).splitlines()[0]),
                sources={file: c.digest((HERE/file).read_bytes()) for file in sources},
                peak_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                experiment_ms=old.elapsed(overall))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("clinc_repo")
    args = parser.parse_args()
    with threadpool_limits(limits=1):
        print(c.canonical(run(args.clinc_repo)).decode())
