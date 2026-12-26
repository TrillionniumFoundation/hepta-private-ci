"""Separate calibration and scoring commands. Publish only aggregates and IDs."""
import argparse
from collections import defaultdict
from pathlib import Path
import json
import platform

import numpy as np
import scipy

from corpus import CAP, SOURCES, canonical, corpus, features, digest
from student import ARMS, choose, fit, macro, predict, rewire, timed

HERE = Path(__file__).parent


def parameters(model):
    def obj(m):
        return digest(np.ascontiguousarray(m, dtype="<f8").tobytes())

    return {**{key: obj(model[key]) for key in ["centers", "bank", "ridge", "adam", "dense"]},
            "bp": [obj(p) for p in model["bp"]],
            "vocab": digest(canonical(model["vocab"])),
            "nearest": digest(canonical([(t.words, t.calls) for t in model["train"]]))}


def inventory(turns):
    counts = defaultdict(int)
    for t in turns:
        counts[t.group] += 1
    return [[g, n] for g, n in sorted(counts.items())]


def evaluate(model, x, turns, maps, clock, phase):
    predictions = {}
    for name in (*ARMS, "graph"):
        values, steps = timed(clock, phase+"/"+name, predict, model, x, name, maps.get(name))
        predictions[name] = values, steps
    return predictions


def freeze(path, clock):
    train, cal, masked = timed(clock, "input", corpus, path)
    model = fit(train, timed(clock, "train_features", features, train), clock)
    x = timed(clock, "cal_features", features, cal)
    links = timed(clock, "select_edges", choose, model, x, cal)
    maps = {"graph": links, "rewired": rewire(links)}
    preds = evaluate(model, x, cal, maps, clock, "cal")
    scores = {a: macro(cal, v) for a, (v, _) in preds.items()}
    source = {f: digest((HERE/f).read_bytes()) for f in
              ["corpus.py", "student.py", "experiment.py", "PROTOCOL.md"]}
    lock = dict(schema="hepta.bfcl.freeze.v1", source=source, inputs=SOURCES,
                software=[platform.python_version(), np.__version__, scipy.__version__],
                models=parameters(model), edges=maps, statistics=model["stats"],
                splits=[inventory(s) for s in [train, cal, masked]],
                accuracy={a: str(v) for a, v in scores.items()},
                reference=max(ARMS, key=scores.get))
    return lock, model, cal, preds


def summarize(turns, predictions):
    rows = {}
    extra = {}
    for a, (values, steps) in predictions.items():
        by_group = defaultdict(int)
        complete = defaultdict(list)
        first = 0
        timeouts = 0
        for t, p in zip(turns, values, strict=True):
            hit = int(len(p) < CAP and t.calls == p)
            by_group[t.group] += hit
            complete[t.dialog].append(hit)
            first += int(t.calls[:1] == p[:1])
            timeouts += int(len(p) >= CAP)
        rows[a] = [v for _, v in sorted(by_group.items())]
        extra[a] = dict(decisions=steps, first=first, timeouts=timeouts,
                        complete=sum(all(q) for q in complete.values()))
    return dict(groups=inventory(turns), dialogs=len(set(t.dialog for t in turns)),
                correct=rows, diagnostics=extra)


def score(path, frozen, clock):
    lock, model, cal, cal_preds = freeze(path, clock)
    if canonical(lock) != canonical(frozen):
        raise ValueError("pre-score identity mismatch")
    _, _, test = corpus(path, score=True)
    x = timed(clock, "test_features", features, test)
    preds = evaluate(model, x, test, lock["edges"], clock, "test")
    unseen = {c for t in test for c in t.calls} - set(model["vocab"])
    return dict(schema="hepta.bfcl.panel.v1", lock=digest(canonical(lock)),
                reference=lock["reference"], calibration=summarize(cal, cal_preds),
                test=summarize(test, preds), unseen_names=len(unseen),
                turns_with_unseen=sum(not set(t.calls).isdisjoint(unseen) for t in test),
                public_replay=True, installation=False, payment=False)


def save(path, value):
    with Path(path).open("x", encoding="utf-8", newline="\n") as f:
        json.dump(value, f, ensure_ascii=True, allow_nan=False, indent=2, sort_keys=True)
        f.write("\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("data")
    parser.add_argument("output")
    parser.add_argument("--frozen")
    parser.add_argument("--timing")
    args = parser.parse_args()
    times = {}
    if args.frozen:
        receipt = timed(times, "total", score, args.data,
                        json.loads(Path(args.frozen).read_bytes()), times)
    else:
        receipt = timed(times, "freeze_total", freeze, args.data, times)[0]
    save(args.output, receipt)
    if args.timing:
        save(args.timing, times)
