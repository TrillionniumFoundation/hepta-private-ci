"""Nonlinear acquisition and retention with or without backpropagation."""
from fractions import Fraction as Q
from hashlib import sha256
from pathlib import Path
import json
import sys
from time import perf_counter_ns

import numpy as np

from hidden_edit import adam, edit, lbfgs, loss, readout, scores, start, vector
from teachers import HERE, NAMES, mean, metric, moments, prepare, require


def matrix(study, names, part):
    rows = [s for n in names for s in study.collect(n, part, part == 0)]
    x, y = moments.matrix(rows, study.actions)
    require(len(rows) > 8 and np.isin(x, (0, 1)).all(), "examples")
    return rows, x.astype(float), y.astype(float)


def once(clock, name, fn, *args):
    start_time = perf_counter_ns()
    result = fn(*args)
    clock[name] = perf_counter_ns()-start_time
    return result


def fit(study, new, offset):
    old = [k for k in NAMES if k != new]
    a, ox, oy = matrix(study, old, 0)
    b, x, y = matrix(study, [new], 0)
    require(not {s.sample for s in a} & {s.sample for s in b}, "duplicate prefix")
    first = start(x.shape[1], y.shape[1])
    times = {}
    parent = once(times, "parent", edit, ox, oy, first, 1)
    nets = {"parent": parent}
    methods = {
        "head": (edit, (x, y, parent, 0)),
        "null8": (readout, (x, y, *parent, ox[:8])),
        "null_all": (readout, (x, y, *parent, ox)),
        "direct1": (edit, (x, y, parent, 1)),
        "direct3": (edit, (x, y, parent, 3)),
        "adam32": (adam, (x, y, parent, 32)),
        "adam96": (adam, (x, y, parent, 96)),
        "lbfgs": (lbfgs, (x, y, parent)),
    }
    keys = list(methods)
    audit = dict(old=len(a), new=len(b), details={})
    for name in keys[offset:]+keys[:offset]:
        fn, args = methods[name]
        value = once(times, name, fn, *args)
        if name.startswith("null") or name == "lbfgs":
            value, audit[name] = value
        nets[name] = value
    old_scores = scores(ox, parent)
    for name, net in nets.items():
        body = vector(net)
        require(np.isfinite(body).all(), "nonfinite edit")
        logits = scores(ox, net)
        record = dict(loss=loss(x, y, net, parent), fit=int((scores(x, net).argmax(1) == y.argmax(1)).sum()),
                      changed_units=int(np.any(net[0] != parent[0], axis=0).sum()),
                      old_drift=float(abs(logits-old_scores).max()),
                      old_flips=int((logits.argmax(1) != old_scores.argmax(1)).sum()),
                      digest=sha256(body.astype("<f8").tobytes()).hexdigest())
        audit["details"][name] = record
    losses = [audit["details"][k]["loss"] for k in ("parent", "head", "direct1", "direct3")]
    require(all(v <= u+1e-7 for u, v in zip(losses, losses[1:])), "direct progression")
    return nets, audit, times


def evaluate(study, new, nets):
    test = {k: matrix(study, [k], 2) for k in NAMES}
    before = {k: scores(x, nets["parent"]).argmax(1) for k, (_, x, _) in test.items()}
    results = {}
    for name, net in nets.items():
        by_source = {}
        for k, (rows, x, y) in test.items():
            pred = scores(x, net).argmax(1)
            correct = y.argmax(1)
            by_source[k] = dict(full=mean(metric(study, rows, pred)),
                                tool=mean(metric(study, rows, pred, tools=True)),
                                good=int((pred == correct).sum()), n=len(rows),
                                repair=int(((pred == correct) & (before[k] != correct)).sum()),
                                loss=int(((pred != correct) & (before[k] == correct)).sum()))
        new_view = by_source[new]
        old = [v for k, v in by_source.items() if k != new]
        old_view = {label: sum(r[label] for r in old)/(3 if label in ("full", "tool") else 1)
                    for label in new_view}
        if name != "parent":
            for target, view in zip(("new", "old"), (new_view, old_view), strict=True):
                require(view["good"]-results["parent"][target]["good"] == view["repair"]-view["loss"],
                        "pre/post")
        results[name] = dict(new=new_view, old=old_view)
    return results


def report(trials):
    out = {}
    for k in next(iter(trials.values())):
        values = {}
        for stream in ("new", "old"):
            for target in ("full", "tool"):
                v = [r[k][stream][target] for r in trials.values()]
                base = [r["parent"][stream][target] for r in trials.values()]
                values[stream+"_"+target] = dict(mean=float(sum(v)/len(v)),
                    wins=sum(x > y for x, y in zip(v, base)), losses=sum(x < y for x, y in zip(v, base)))
        out[k] = values
    return out


def store(path, obj):
    with path.open("x") as f:
        json.dump(obj, f, indent=1, sort_keys=True, default=str)
        f.write("\n")


def run(folder, lock, timing, result=None):
    files = ("HIDDEN_PLAN.md", "hidden_edit.py", "hidden_trial.py", "student.py", "teachers.py",
             "sources.json", "../moments.py", "../prefix.py")
    manifest = dict(files={k: sha256((HERE/k).read_bytes()).hexdigest() for k in files}, trials={})
    models, clocks = {}, {}
    for d in ("airline", "retail"):
        study = prepare(folder, d)
        for new in NAMES:
            key = d+"_"+new
            nets, obs, clock = fit(study, new, len(models))
            manifest["trials"][key], clocks[key] = obs, clock
            models[key] = (study, new, nets)
    store(timing, clocks)
    if not result:
        store(lock, manifest)
        return
    require(json.loads(lock.read_bytes()) == manifest, "model drift")
    trials = {key: evaluate(*v) for key, v in models.items()}
    data = dict(trials=trials, summary=report(trials), lock=sha256(lock.read_bytes()).hexdigest())
    store(result, data)


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
