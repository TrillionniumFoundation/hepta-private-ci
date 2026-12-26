"""Lock the seven readouts on the first ten tasks. No evaluation panel loading."""
import argparse
from pathlib import Path
from time import perf_counter_ns

import numpy as np
from scipy.linalg import cho_factor, cho_solve
from threadpoolctl import threadpool_limits

import hybrid as h
from .. import clinc as c
from ..hidden_stream import harness
from . import kernel as k

HERE = Path(__file__).parent
FILES = ("PLAN.md", "__init__.py", "kernel.py", "calibrate.py", "test_kernel.py",
         "../../hybrid.py", "../clinc.py", "../hidden_transfer/corpus.py",
         "../hidden_stream/harness.py", "../hidden_stream/protocol.py",
         "../hidden_stream/audit.py", "../hidden_stream/results.json")


def duration(start):
    return (perf_counter_ns()-start)/1e6


def validation(text):
    signature = " ".join(c.signature(text))
    return int(c.digest(("kernel-calibration/"+signature).encode())[:16], 16) % 5 == 0


def initial(data):
    x0 = np.vstack(data.x0)
    count = np.array([len(x) for x in data.x0])
    domains = [data.domains[i] for i in range(10)]
    if domains != list(range(10)) or x0.shape != (3369, 97):
        raise ValueError("unexpected initial tasks")
    label = np.repeat(domains, count)
    keep = np.array([validation(t) for key in data.order[:10] for t in data.tasks[key]])
    val_count = np.bincount(label[keep], minlength=10)
    if (val_count == 0).any() or (val_count == count).any():
        raise ValueError("empty split")
    inputs = k.unit(x0[:, :-1])
    sigma2 = k.median_sq(inputs)
    identity = dict(features=data.meta["features"], order=data.meta["split"],
                    initial=c.digest(x0.tobytes()+label.tobytes()+keep.tobytes()),
                    fit_rows=int((~keep).sum()), validation_rows=int(keep.sum()),
                    minimum_fit=int(min(count-val_count)), minimum_validation=int(min(val_count)),
                    squared_median=sigma2)
    return inputs, x0, label, count, keep, identity


def configurations(name):
    for factor in ((1.,) if name == "unit" else k.FACTORS):
        for ridge in k.RIDGES:
            for rule in k.WEIGHTS:
                yield factor, ridge, rule


def evaluate(z, label, count, holdout):
    # Full task sizes determine fixed weights, including tasks where rows are held out.
    x = z[~holdout]
    target = np.eye(10)[label[~holdout]]
    part = [z[holdout & (label == i)] for i in range(10)]
    scores = {}
    for mode in k.WEIGHTS:
        weight = np.array([k.task_weight(mode, int(n)) for n in count])[label[~holdout]]
        gram = x.T @ (x*weight[:, None])
        rhs = x.T @ (target*weight[:, None])
        for ridge in k.RIDGES:
            head = cho_solve(cho_factor(gram+ridge*np.eye(len(gram))), rhs)
            scores[ridge, mode] = float(np.mean([
                ((task @ head).argmax(axis=1) == i).mean() for i, task in enumerate(part)]))
    return scores


def search(name, u, x0, label, count, keep, squared_median):
    start = perf_counter_ns()
    centers = k.dictionary(u, k.basis(name)) if "nys" in name else None
    geometry_ms = duration(start)
    candidates = {params: [] for params in configurations(name)}
    seeds = h.SEEDS if "rff" in name else h.SEEDS[:1]
    for seed in seeds:
        for factor in ((1.,) if name == "unit" else k.FACTORS):
            feature = k.Features(name, seed, factor*squared_median, centers)
            scores = evaluate(feature.transform(x0), label, count, keep)
            for (ridge, rule), value in scores.items():
                candidates[factor, ridge, rule].append(value)
    entries = [dict(factor=f, ridge=r, rule=w, scores=s, mean=float(np.mean(s)))
               for (f, r, w), s in candidates.items()]
    # Seed-invariant maps are evaluated once. Stable max returns the earliest exact tie.
    winner = max(range(len(entries)), key=lambda i: entries[i]["mean"])
    return dict(candidates=entries, winner=winner, deterministic=len(seeds) == 1,
                prototypes=None if centers is None else c.digest(centers.tobytes()),
                geometry_ms=geometry_ms, calibration_ms=duration(start))


def sources():
    return {k: c.digest((HERE/k).read_bytes()) for k in FILES}


def options(freeze):
    if freeze["sources"] != sources() or list(h.SEEDS) != list(freeze["seeds"]):
        raise ValueError("calibration source drift")
    settings = {}
    for name in k.ARMS:
        arm = freeze["arms"][name]
        rows = arm["candidates"]
        if len(rows) != len(list(configurations(name))):
            raise ValueError("incomplete grid")
        for row, item in zip(rows, configurations(name), strict=True):
            if (item != (row["factor"], row["ridge"], row["rule"])
                    or len(row["scores"]) != (len(h.SEEDS) if "rff" in name else 1)
                    or not 0 <= row["mean"] <= 1 or row["mean"] != np.mean(row["scores"])):
                raise ValueError("candidate mismatch")
        if arm["winner"] != max(range(len(rows)), key=lambda i: rows[i]["mean"]):
            raise ValueError("changing winner")
        best = rows[arm["winner"]]
        settings[name] = dict(sigma2=best["factor"]*freeze["input"]["squared_median"],
                              ridge=best["ridge"], rule=best["rule"])
    return settings


def calibrate(repo):
    start = perf_counter_ns()
    data = harness.Data(repo)
    mark = perf_counter_ns()
    u, x0, label, count, keep, identity = initial(data)
    split_ms = duration(mark)
    arms = {name: search(name, u, x0, label, count, keep, identity["squared_median"])
            for name in k.ARMS}
    payload = dict(input=identity, prepare_ms=data.meta["prepare_ms"], split_ms=split_ms,
                   arms=arms, seeds=h.SEEDS, calibration_ms=duration(mark),
                   elapsed_ms=duration(start), sources=sources())
    options(payload)
    return payload


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repo")
    with threadpool_limits(limits=1):
        print(c.canonical(calibrate(parser.parse_args().repo)).decode())
