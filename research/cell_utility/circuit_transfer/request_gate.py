"""Low-margin requests may consult one other model or one two-head circuit."""
from dataclasses import dataclass
from fractions import Fraction
import json
from pathlib import Path
import sys
import time

import numpy as np

from corpus import CAP, canonical, corpus, digest, features
from experiment import HERE, freeze, save
from student import K, decode, macro

EXTRA = ("local", "pair", "shared_local")
THRESHOLDS = (0, 5, 10, 20, 40, 101)
GAPS = (0, 5, 10, 20)
COST = Fraction(1, 200)


@dataclass
class Run:
    seq: list
    margins: np.ndarray
    reads: np.ndarray


def readout(model, x, arm):
    n = x.shape[0]
    floor = np.full(n, np.inf)
    reads = np.zeros(n, dtype=int)
    if arm != "ridge":
        order = np.argsort(-(x@model["centers"].T), axis=1, kind="stable")
        first, second = order[:, 0], order[:, 1]
        if arm == "random":
            rng = np.random.default_rng(176)
            other = np.array([rng.choice([k for k in range(K) if k != j]) for j in range(K)])
            second = other[first]

    def local(z, indices):
        scores = np.empty((z.shape[0], len(model["vocab"])))
        for j in np.unique(indices):
            use = indices == j
            scores[use] = z[use] @ model["bank"][j]
        return scores

    def score(z, active):
        if arm == "ridge":
            v = z@model["ridge"]
        elif arm == "local":
            v = local(z, first[active])
        elif arm in ("pair", "random"):
            v = (local(z, first[active])+local(z, second[active]))/2
        elif arm == "shared_local":
            v = (local(z, first[active])+z@model["ridge"])/2
        else:
            raise ValueError("unknown expert")
        top = np.partition(v, -2, axis=1)[:, -2:]
        floor[active] = np.minimum(floor[active], top[:, 1]-top[:, 0])
        reads[active] += 1 if arm in ("ridge", "local") else 2
        return v

    seq, _ = decode(x, model["vocab"], score)
    for i, prediction in enumerate(seq):
        if len(prediction) >= CAP:
            floor[i] = -np.inf
    return Run(seq, floor, reads)


def trigger(base, threshold):
    if threshold == 101:
        return np.arange(len(base.seq))
    return np.flatnonzero(base.margins < threshold/100)


def combine(base, ids, extra, gap):
    result = list(base.seq)
    changed = 0
    for i, seq, margin in zip(ids, extra.seq, extra.margins, strict=True):
        if margin > base.margins[i]+gap/100:
            changed += int(result[i] != seq)
            result[i] = seq
    return result, int(extra.reads.sum()), changed


def select(turns, all_runs):
    parent = all_runs["ridge"]
    best = macro(turns, parent.seq), 0
    winner = ("none", 0, 0)
    for key in EXTRA:
        other = all_runs[key]
        for t in THRESHOLDS:
            ids = trigger(parent, t)
            sub = Run([other.seq[i] for i in ids], other.margins[ids], other.reads[ids])
            for gap in GAPS:
                seq, calls, _ = combine(parent, ids, sub, gap)
                rank = macro(turns, seq) - COST * calls/len(turns), -calls
                if rank > best:
                    best, winner = rank, (key, t, gap)
    return dict(extra=winner[0], threshold=winner[1], gap=winner[2],
                objective=str(best[0]), additional=-best[1])


def gated(model, x, config):
    parent = readout(model, x, "ridge")
    if config["extra"] == "none":
        return parent.seq, 0, 0, 0
    ids = trigger(parent, config["threshold"])
    if not len(ids):
        return parent.seq, 0, 0, 0
    extra = readout(model, x[ids], config["extra"])
    return (*combine(parent, ids, extra, config["gap"]), len(ids))


def bundle(model, x):
    return {a: readout(model, x, a) for a in ("ridge", *EXTRA, "random")}


def before(path):
    frozen, model, turns, _ = freeze(path, {})
    if canonical(frozen) != canonical(json.loads((HERE/"freeze.json").read_bytes())):
        raise ValueError("model drift")
    x = features(turns)
    options = bundle(model, x)
    config = select(turns, options)
    chosen, calls, _, _ = gated(model, x, config)
    if (str(macro(turns, chosen)-COST*calls/len(turns)) != config["objective"]
            or calls != config["additional"]):
        raise ValueError("gate replay")
    lock = {"schema": "hepta.bfcl.choose.v1", "parent": digest(canonical(frozen)),
            "code": digest(Path(__file__).read_bytes()), "config": config,
            "calibration": {k: str(macro(turns, v.seq)) for k, v in options.items()},
            "selected": str(macro(turns, chosen))}
    return lock, model


def after(path, declared):
    lock, model = before(path)
    if lock != declared:
        raise ValueError("selector drift")
    turns = corpus(path, score=True)[2]
    x = features(turns)
    options = bundle(model, x)
    seq, calls, changed, asked = gated(model, x, lock["config"])
    parent = options["ridge"]
    improved = sum(q == t.calls != p for t, p, q in zip(turns, parent.seq, seq, strict=True))
    lost = sum(p == t.calls != q for t, p, q in zip(turns, parent.seq, seq, strict=True))
    summary = {a: dict(macro=str(macro(turns, v.seq)), reads=int(v.reads.sum()))
               for a, v in options.items()}
    elapsed = []
    for j in range(8):
        record = {}
        for name in (("parent", "gate") if j%2 else ("gate", "parent")):
            start = time.perf_counter_ns()
            if name == "parent":
                out = readout(model, x, "ridge").seq
            else:
                out = gated(model, x, lock["config"])[0]
            record[name] = time.perf_counter_ns()-start
            if out != (parent.seq if name == "parent" else seq):
                raise ValueError("timed execution changed")
        elapsed.append(record)
    return dict(lock=digest(canonical(lock)), exposed=True, installed=False,
                reference=summary, selected=str(macro(turns, seq)),
                priced=str(macro(turns, seq)-COST*calls/len(turns)), extra_reads=calls,
                asked=asked, changed=changed, improved=improved, lost=lost), elapsed


if __name__ == "__main__":
    dataset, target = sys.argv[1:3]
    if len(sys.argv) == 3:
        save(target, before(dataset)[0])
    else:
        report, times = after(dataset, json.loads(Path(sys.argv[3]).read_bytes()))
        save(target, report)
        save(sys.argv[4], times)
