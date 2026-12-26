"""Cohort-by-cohort sparse heads with deletion and a freshly timed refresh control."""
import argparse
import json
from pathlib import Path
import resource
from time import perf_counter_ns

import numpy as np
from scipy import sparse
from threadpoolctl import threadpool_limits

from . import class_stream as s, clinc as c, representation as r, sparse_core as sc
from . import sparse_full, study_representation as study
from .study_stream import REMOVE

HERE = Path(__file__).parent


def sizes(ledger, head):
    merged = ledger.merged()
    return dict(persistent_stats=ledger.bytes(), persistent_model=head.storage(),
                sums=sc.storage(merged.sums), basis=sc.storage(head.basis),
                squares=None if merged.squares is None else sc.storage(merged.squares))


def check(ledger, head, history, truth, scores, x_test, previous):
    x, y = history
    ref = sc.Head(sc.Stats.build(x, y, ledger.method == "diagonal"), ledger.method)
    params = head.distance(ref)
    expected = ref.predict(x_test)
    delta = float(np.abs(expected-scores).max())
    mismatch = int(np.sum(expected.argmax(axis=1) != scores.argmax(axis=1)))
    if not max(params, delta) < 1e-7 or mismatch:
        raise ArithmeticError("history mismatch")
    invariant = None
    if previous is not None and ledger.method == "cosine":
        earlier_ids, earlier_scores = previous
        overlap = np.intersect1d(earlier_ids, head.ids)
        old = earlier_scores[:, np.searchsorted(earlier_ids, overlap)]
        current = scores[:, np.searchsorted(head.ids, overlap)]
        invariant = float(np.max(np.abs(old-current)))
        if not invariant < 1e-12:
            raise ArithmeticError("old cosine scores changed")
    keep = np.isin(truth, head.ids)
    results = r.per_class(scores[keep], truth, head.ids)
    return results, dict(parameter_max_abs=params, score_max_abs=delta, mismatched=mismatch,
                         cosine_change=invariant)


def replay(chunks, test, width):
    paths = {m: [] for m in sc.METHODS}
    ledgers = {m: sc.Ledger(m) for m in sc.METHODS}
    cached, previous = [], {}
    z = sc.features(sc.vectorizer(width), test[0])
    for j in range(len(chunks)+1):
        delete = j == len(chunks)
        if not delete:
            start = perf_counter_ns()
            batch = sc.features(sc.vectorizer(width), chunks[j][0])
            extraction = s.elapsed(start)
            cached.append(batch)
        else:
            extraction = 0.
        kept = [i for i in range(len(cached)) if not delete or i != REMOVE]
        # The historical rows are used exclusively by the independent reference.
        history = sparse.vstack([cached[i] for i in kept], format="csr"), np.concatenate(
            [chunks[i][1] for i in kept])
        for method in np.random.default_rng(48000+j).permutation(sc.METHODS).tolist():
            ledger = ledgers[method]
            start = perf_counter_ns()
            if delete:
                ledger.remove(REMOVE)
            else:
                ledger.add(j, batch, chunks[j][1])
            head = sc.Head(ledger.merged(), method)
            solve = s.elapsed(start)
            start = perf_counter_ns()
            scores = head.predict(z)
            prediction = s.elapsed(start)
            start = perf_counter_ns()
            acc, verify = check(ledger, head, history, test[1], scores, z, previous.get(method))
            elapsed = s.elapsed(start)
            previous[method] = head.ids.copy(), scores
            paths[method].append(dict(accuracy=r.summary(acc, head.ids),
                                      classes=acc.tolist() if j == 6 else None,
                                      features_ms=extraction, model_ms=solve, predict_ms=prediction,
                                      reference_ms=elapsed, checks=verify, storage=sizes(ledger, head)))
    return paths


def refresh_control(chunks, test):
    old = json.loads((HERE/"class_stream_results.json").read_bytes())
    baseline = json.loads((HERE/"representation_results.json").read_bytes())["paths"]["R"]
    start = perf_counter_ns()
    base = r.initial(*chunks[0])
    cost = s.elapsed(start)
    path, (_, _, z, w) = study.prefix_path("R", chunks, test, base, cost, old)
    for current, saved in zip(path, baseline, strict=True):
        if current["accuracy"] != saved["accuracy"]:
            raise ArithmeticError("refresh control drift")
    classes = r.per_class(z @ w, test[1], np.arange(120))
    return path, classes


def compare(current, refresh, controls, domains):
    paths, baseline = refresh
    primary = current["large"]["cosine"]
    costs = {m: float(sum(s["model_ms"]+s["features_ms"] for s in rows[:7]))
             for m, rows in current["large"].items()}
    costs["refresh"] = float(sum(s["head_ms"]+s["features_ms"] for s in paths[:7]))
    delta = {name: primary[6]["accuracy"][name]-paths[6]["accuracy"][name] for name in r.PANELS}
    differences = {}
    values = np.asarray(primary[6]["classes"])
    for tag, other in {
            "refresh": baseline, "lexical_cosine": controls["lexical"]["heads"]["cosine"]["classes"],
            "lexical_ridge": controls["lexical"]["full"]["classes"],
            "hash_ridge": controls["large"]["full"]["classes"]}.items():
        change = values-np.asarray(other)
        differences[tag] = dict(delta=r.summary(change, np.arange(120)),
                                percentiles=r.resample(change, domains))
    return dict(pass_gate=(all(t >= -.03 for t in delta.values()) and costs["cosine"] < costs["refresh"]),
                costs_ms=costs, contrasts=differences)


def run(root):
    full = json.loads((HERE/"sparse_full_results.json").read_bytes())
    chunks, test, domains, setup = sparse_full.panel(root)
    current = {}
    for tag, width in (("small", 96), ("large", sc.LARGE)):
        current[tag] = replay(chunks, test, width)
        for method in sc.METHODS:
            if current[tag][method][6]["accuracy"] != full["results"][tag]["heads"][method]["accuracy"]:
                raise ArithmeticError("independent endpoints disagree")
    refreshed = refresh_control(chunks, test)
    results = compare(current, refreshed, full["results"], domains)
    sources = {Path(f).name: c.digest(Path(f).read_bytes()) for f in
               (__file__, sc.__file__, study.__file__, sparse_full.__file__, c.__file__,
                s.__file__, r.__file__, HERE/"study_stream.py")}
    return dict(sources=sources, setup=setup, stream=current, summary=results,
                reference=refreshed[0], baseline_digest=c.digest(c.canonical(full)),
                peak_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    args = parser.parse_args()
    with threadpool_limits(limits=1):
        print(c.canonical(run(args.root)).decode())
