"""Paired decomposition on the frozen 24-cell organizations."""
from concurrent.futures import ProcessPoolExecutor
from fractions import Fraction as Q
from hashlib import sha256
import json
import multiprocessing
from pathlib import Path
import sys

import numpy as np

from grow import Panel, Trial, allocate, reassign
from grow_trial import DOMAINS, SEEDS, average, dump
from teachers import HERE, NAMES, mean, metric, prepare, require

PATH = ("calibration", "known", "independent", "held_mean", "held_student")
SHORT = ("calibration", "known", "source_student", "held_student")
LOCK = "82e6ed897259c2e8d2b041f320c565d7bc3b657d428c0a6a59cb656c4d55e5ed"


def pairs(metric_by_component, origins, parts):
    sources = sorted(set(origins))
    require(sorted(j for g in parts for j in g) == list(range(len(origins))), "incomplete partition")
    aligned = sum(metric_by_component[g][origins[i]] for g in parts for i in g)
    independent = sum(len(g)*sum(metric_by_component[g][t] for t in sources) for g in parts)/len(sources)
    return aligned/len(origins), independent/len(origins)


def vote(predictions, sizes, classes):
    require(len(predictions) == len(sizes) and all(s > 0 for s in sizes), "vote partition")
    counts = np.zeros((len(predictions[0]), classes), np.int64)
    for p, s in zip(predictions, sizes):
        require(p.shape == (len(counts),) and np.all((0 <= p) & (p < classes)), "label")
        counts[np.arange(len(counts)), p] += s
    require(np.all(counts.sum(1) == sum(sizes)), "ballots")
    return counts.argmax(1)


def measure(trial, parts, panels, target):
    w = trial.student(parts)
    bank = {g: trial.head(g) for g in parts}
    rates = {g: {t: p.score(h) for t, p in panels.items()} for g, h in bank.items()}
    aligned, independent = pairs(rates, trial.origin, parts)
    combined = sum(p.score(w) for p in panels.values())/len(panels)
    n = len(trial.leaves)
    full = trial.potential(parts)/n
    actual = [target.predict(h) for h in bank.values()]
    sizes = list(map(len, parts))
    votes = vote(actual, sizes, target.study.actions)
    collapsed = target.predict(w)
    out = dict(calibration=full, known=aligned, independent=independent, source_student=combined)
    for tool in (False, True):
        def score(x):
            return mean(metric(target.study, target.rows, x, tools=tool))
        prefix = "tool_" if tool else "held_"
        out[prefix+"mean"] = sum(s*score(p) for s, p in zip(sizes, actual))/n
        out[prefix+"vote"] = score(votes)
        out[prefix+"student"] = score(collapsed)
    require(all(Q() <= q <= 1 for q in out.values()), "rate bound")
    return out


def contrast(a, b):
    gap = {k: a[k]-b[k] for k in a}
    for path in (PATH, SHORT):
        diff = [gap[y]-gap[x] for x, y in zip(path, path[1:])]
        require(gap[path[0]]+sum(diff) == gap[path[-1]], "path sum")
        gap.update({x+"_to_"+y: v for x, y, v in zip(path, path[1:], diff)})
    return gap


def fold(folder, domain, held, freeze, reference):
    study = prepare(folder, domain)
    names = tuple(t for t in NAMES if t != held)
    leaves = tuple(v for name in names for v in allocate(study, name))
    trial = Trial(tuple(t for t in names for _ in range(8)), leaves,
                  {t: Panel(study, t, 1) for t in names})
    target = Panel(study, held, 2)
    known = {t: Panel(study, t, 2) for t in names}
    selected, random = [], []
    require(freeze["sources"] == list(names) and freeze["counts"] == [len(x.samples) for x in leaves],
            "frozen roster")
    for seed, prior in zip(SEEDS, freeze["runs"], strict=True):
        _, trace = trial.grow(seed)
        require(dump(prior) == dump(trace), "training trace")
        parts = trace["parts"]
        score = measure(trial, parts, known, target)
        require(score["calibration"] == trace["end"], "leaf guarantee")
        selected.append(score)
        controls = [measure(trial, reassign(parts, seed, j), known, target) for j in range(12)]
        random.append(average(controls))
    a, b = average(selected), average(random)
    for totals, key in ((a, "selected"), (b, "random")):
        require(totals["held_student"] == Q(reference[key]["full"]) and
                totals["tool_student"] == Q(reference[key]["tools"]), "original endpoint")
    return dict(selected=a, random=b, gap=contrast(a, b))


def run(folder):
    lock_raw = (HERE/"grow_lock.json").read_bytes()
    require(sha256(lock_raw).hexdigest() == LOCK, "lock")
    idx = json.loads(lock_raw)
    for name, expected in idx["files"].items():
        require(sha256((HERE/name).read_bytes()).hexdigest() == expected, name)
    result = json.loads((HERE/"grow_score.json").read_bytes())
    require(result["lock"] == LOCK, "reference")
    futures = {}
    with ProcessPoolExecutor(max_workers=4, mp_context=multiprocessing.get_context("spawn")) as pool:
        for domain in DOMAINS:
            for held in NAMES:
                stem = domain+"_"+held
                ref = result["folds"][stem]["scores"]["fixed_8"]
                raw = (HERE/("grow_"+stem+".json")).read_bytes()
                require(sha256(raw).hexdigest() == idx["records"][stem], "trace")
                frozen = json.loads(raw)["fixed_8"]
                futures[stem] = pool.submit(fold, folder, domain, held, frozen, ref)
        data = {k: job.result() for k, job in futures.items()}
    totals = {k: average([v[k] for v in data.values()]) for k in ("selected", "random", "gap")}
    require(totals["gap"] == contrast(totals["selected"], totals["random"]), "fold averaging")
    wins = {k: sum(v["gap"][k] > 0 for v in data.values()) for k in totals["selected"]}
    paths = ("grow_score.json", "grow_lock.json", "LOSS_PLAN.md", "loss_trial.py")
    return dict(folds=data, mean=totals, wins=wins,
                files={p: sha256((HERE/p).read_bytes()).hexdigest() for p in paths})


if __name__ == "__main__":
    sys.stdout.buffer.write(dump(run(Path(sys.argv[1]))))
