"""Independent validation, full warm-up, randomized CPU measurement and delayed scoring."""
import argparse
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

from ..... import clinc as c
from .... import algebra as a, study as base
from ....factor import study as previous, triangular as t
from ... import bound as b, low, study as old
from .. import guard, route, study as earlier
from . import cache, wire

HERE = Path(__file__).parent
SEED, ROUNDS = 150515, 5
MODES = ("dense_f32", "sparse_f32", "dense_i8", "sparse_i8")


def distribution(values):
    return dict(n=len(values), total=float(sum(values)), median=float(np.median(values)),
                p95=float(np.quantile(values, .95, method="higher")),
                p99=float(np.quantile(values, .99, method="higher")),
                worst=float(max(values)))


def start_receiver(x, y, labels, version):
    book = wire.Ledger(x, labels, y.shape[1], version)
    state = low.initialize(x.astype(np.float32), y.astype(np.float32))
    return cache.Receiver(book, state, *a.moments(x, y, 1.))


def compare_steps(fn, x, labels, y, z, pool, version):
    b.check_input(x, y, z)
    dense, sparse = [start_receiver(x, y, labels, version) for _ in range(2)]
    traffic = {"dense": [], "sparse": []}
    areas = []
    for n, row in enumerate(pool, 1):
        for active, receiver, key in ((False, dense, "dense"), (True, sparse, "sparse")):
            frame = wire.encode(x, labels, row, n, version, active)
            receiver.accept(frame, fn)
            traffic[key].append(len(frame))
        q = x.indptr[row+1]-x.indptr[row]
        areas.append(int(q)**2)
        for left, right in ((dense.gram, sparse.gram), (dense.rhs, sparse.rhs),
                            (dense.state.w, sparse.state.w), (dense.state.r, sparse.state.r)):
            kind = np.uint64 if left.dtype == np.float64 else np.uint32
            if not np.array_equal(left.view(kind), right.view(kind)):
                raise ArithmeticError(f"mismatched matrix at step {n}")
        if not np.array_equal(dense.ledger.seen, sparse.ledger.seen):
            raise ArithmeticError("row acceptance mismatch")
    return dict(exact_steps=len(pool), header_bytes=wire.HEADER.size,
                header_only_bytes=len(pool)*wire.HEADER.size,
                traffic={k: distribution(v) for k, v in traffic.items()},
                gram_elements=dict(dense=len(pool)*x.shape[1]**2, sparse=sum(areas)),
                ledger_bytes=dense.ledger.tags.nbytes+dense.ledger.seen.nbytes)


def replay(mode, fn, x, labels, y, z, pool, version):
    if mode not in MODES:
        raise ValueError("unknown path")
    sparse, packed = mode.startswith("sparse"), mode.endswith("i8")
    start = perf_counter_ns()
    b.check_input(x, y, z)
    receiver = start_receiver(x, y, labels, version)
    budget = guard.Budget.initial(receiver.gram, receiver.rhs)
    endpoint = z.astype(np.float32)
    meta = b.Rows.prepare(z)
    stats = dict(encode=[], parse=[], edit=[], cache=[], event=[], checkpoint=[])
    timing = dict(audit=0., endpoint=0., rescore=0., last=0.)
    decisions = {}
    volume = 0
    timing["setup"] = old.elapsed(start)
    for step in range(len(pool)+1):
        if step:
            before = perf_counter_ns()
            packet = wire.encode(x, labels, pool[step-1], step, version, sparse)
            encoded = old.elapsed(before)
            parsed, edit, moment = receiver.accept(packet, fn)
            duration = old.elapsed(before)
            volume += len(packet)
            for key, value in (("encode", encoded), ("parse", parsed), ("edit", edit),
                               ("cache", moment), ("event", duration)):
                stats[key].append(value)
        if step in old.STEPS:
            tick = perf_counter_ns()
            decisions[step] = route.score_batch(receiver.state, receiver.gram, receiver.rhs,
                                                budget, z, endpoint, meta, packed, timing)
            stats["checkpoint"].append(old.elapsed(tick))
    timing["wall"] = old.elapsed(start)
    return decisions, timing, stats, volume


def measured(fn, args, check):
    fingerprints, decisions = {}, {}
    warmup, samples, order = {}, {m: [] for m in MODES}, []
    series = {m: {} for m in MODES}
    rng = np.random.default_rng(SEED)
    for cycle in range(ROUNDS+1):
        run_order = list(MODES) if not cycle else rng.permutation(MODES).tolist()
        if cycle:
            order.append(run_order)
        for mode in run_order:
            batch, clocks, stats, volume = replay(mode, fn, *args)
            if volume != check["traffic"][mode.split("_")[0]]["total"]:
                raise ArithmeticError("wire accounting mismatch")
            key = mode.split("_")[1]
            ident = earlier.fingerprint(batch)
            if fingerprints.setdefault(key, ident) != ident:
                raise ArithmeticError("decision receipt drift")
            record = dict(**clocks, stages_ms={k: distribution(v) for k, v in stats.items()})
            if cycle:
                if cycle == 1 and mode.startswith("sparse"):
                    decisions["query_"+key] = batch
                samples[mode].append(record)
                for name, values in stats.items():
                    series[mode].setdefault(name, []).extend(values)
            else:
                warmup[mode] = record
            del batch
    return decisions, dict(seed=SEED, warmup_ms=warmup, sample_ms=samples, orders=order,
                           steady_ms={m: {k: distribution(v) for k, v in series[m].items()}
                                      for m in MODES}, identical_decisions=True)


def evaluate(x, y, z, pool, decisions, features):
    old_run = json.loads((HERE.parent/"results.json").read_bytes())
    if old_run["features"] != features:
        raise ValueError("feature drift")
    records = []
    for n, previous_point in zip(old.STEPS, old_run["checkpoints"], strict=True):
        ref = previous.reference(x, y, pool[:n])[0]
        scores = z @ ref.w
        result = {}
        for mode, batch in decisions.items():
            receipt = earlier.evaluation(batch[n], scores)
            if receipt != previous_point["modes"][mode]:
                raise ArithmeticError("different absolute decisions or enclosure evidence")
            result[mode] = dict(**receipt["all"], abstain=receipt["abstain"],
                                full="full" in receipt["stages"])
        records.append(dict(step=n, modes=result))
    return records


def compare(timing):
    out = {}
    for kind in ("f32", "i8"):
        d, s = (timing["sample_ms"][name+"_"+kind] for name in ("dense", "sparse"))
        result = {}
        for category in ("wall", "cache", "event", "checkpoint"):
            def duration(r):
                return r["wall"] if category == "wall" else r["stages_ms"][category]["total"]
            baseline, candidate = list(map(duration, d)), list(map(duration, s))
            result[category] = dict(dense=a.extrema(baseline), sparse=a.extrema(candidate),
                                    wins=sum(x < y for x, y in zip(candidate, baseline, strict=True)),
                                    ratio=float(np.median(baseline)/np.median(candidate)))
        out[kind] = result
    return out


def run(root):
    overall = perf_counter_ns()
    release, train, labels, mask, test, _ = base.data(root)
    pool = previous.candidates(mask)
    frozen = np.zeros(len(train), dtype=bool)
    frozen[pool] = True
    (x, z, fingerprint), features_ms = base.timed(base.representation, train, frozen, test)
    target = np.eye(150)[labels]
    args = (x, labels, target, z, pool, bytes.fromhex(fingerprint))
    with low.kernel() as fn:
        check, exact_ms = base.timed(compare_steps, fn, *args)
        decisions, timing = measured(fn, args, check)
    rows, after_ms = base.timed(evaluate, x, target, z, pool, decisions, fingerprint)
    threads = [{k: item[k] for k in ("internal_api", "num_threads", "version")}
               for item in threadpool_info()]
    if any(item["num_threads"] != 1 for item in threads):
        raise RuntimeError("multi-thread library")
    sources = ("PLAN.md", "wire.py", "cache.py", "study.py", "../guard.py", "../route.py",
               "../study.py", "../results.json", "../../rank32.c", "../../study.py",
               "../../bound.py", "../../low.py", "../../../factor/study.py",
               "../../../factor/triangular.py", "../../../study.py", "../../../algebra.py",
               "../../../../clinc.py", "../../../../sparse_core.py",
               "../../../../clinc_freeze.json")
    return dict(release=release, features=fingerprint, train=len(train), basis=int((~frozen).sum()),
                width=x.shape[1], test=len(test), classes=target.shape[1],
                check=check, checkpoints=rows, timing=timing, comparison=compare(timing),
                features_ms=features_ms, after_ms=after_ms, exact_ms=exact_ms,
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
