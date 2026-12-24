"""Nested coverage trajectories, conditionally on the exposed evaluation set."""
from collections import Counter
import json
import os
from pathlib import Path

import numpy as np

import discover
from moments import matrix, solve, quantize
from prefix import ACTIONS, DOMAINS, rows, root, split
from transfer import training

ARMS = ("pooled", "manual", "discovered")


def prefixes(groups, seed):
    if len(set(groups)) != len(groups) or not groups:
        raise ValueError("need distinct tasks")
    ordered = sorted(groups, key=lambda g: root(["growth-v1", seed, g]))
    for n in [n for n in (8, 16, 32, 64) if n < len(ordered)] + [len(ordered)]:
        yield frozenset(ordered[:n])


def models(domain, steps):
    x, y, groups = discover.arrays(domain, steps)
    fixed = dict(gates=[], weights=[quantize(solve(x.T @ x, x.T @ y))])
    auto = discover.freeze(domain, steps) if len(set(groups)) >= 3 else fixed
    return dict(pooled=fixed, manual=discover.manual(x, y), discovered=auto)


def summarize(records):
    curve = []
    for j in range(len(records[0])):
        sample = [run[j] for run in records]
        sizes = Counter(r["leaves"] for r in sample)
        point = dict(tasks=sample[0]["tasks"], leaves=dict(sorted(sizes.items())),
                     shrank=sum(r[j]["leaves"] < r[j-1]["leaves"] for r in records) if j else 0,
                     score={})
        for arm in ARMS:
            values = [r["score"][arm] for r in sample]
            drops = sum(r[j]["score"][arm] < r[j-1]["score"][arm]-1e-12
                        for r in records) if j else 0
            point["score"][arm] = dict(mean=float(np.mean(values)), minimum=min(values),
                                       maximum=max(values), drops=drops)
        curve.append(point)
    return curve


def study(archive, d):
    tasks, a, b = training(archive, d)
    train, hold = split(tasks)
    teacher_rows = a+b
    if {s.source for s in teacher_rows} - set(train):
        raise ValueError("training overlap")
    fits = {}
    orders = []
    for seed in range(12):
        order = list(prefixes(train, seed))
        orders.append(order)
        for subset in order:
            if subset not in fits:
                batch = [s for s in teacher_rows if s.source in subset]
                fits[subset] = (len(batch), len({s.source for s in batch}), models(d, batch))
    # Only the three predeclared strategies are scored. Repeated full prefixes reuse the fit.
    other, evaluation = rows(archive, d, "o4", False)
    if tasks != other or set(hold) != {s.source for s in evaluation}:
        raise ValueError("inconsistent evaluation")
    x, y = matrix(evaluation, len(ACTIONS[d]))
    g = np.asarray([s.source for s in evaluation])
    expected = json.loads(Path(__file__).with_name("route_results.json").read_bytes())[d]
    records = []
    for order in orders:
        run = []
        for subset in order:
            n, active, versions = fits[subset]
            point = dict(tasks=len(subset), active=active, rows=n, training_digest=root(sorted(subset)),
                         leaves=len(versions["discovered"]["weights"]), score={}, ties={})
            for arm, model in versions.items():
                acc, ties = discover.measure(model, x, y, g)
                point["score"][arm], point["ties"][arm] = float(np.mean(acc)), ties
                if len(subset) == len(train):
                    if root(model) != expected[arm]["model"] or abs(acc.mean()-expected[arm]["macro"]) > 1e-12:
                        raise ValueError("endpoint drift")
            run.append(point)
        records.append(run)
    return dict(unique_subsets=len(fits), curve=summarize(records), orders=records)


if __name__ == "__main__":
    print(json.dumps({d: study(os.environ["TAU"], d) for d in DOMAINS}, indent=2, sort_keys=True))
