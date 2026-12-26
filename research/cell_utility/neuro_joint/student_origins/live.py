"""Offline imitation, conditional on the observed teacher's tool choice. No tool execution."""
from collections import Counter, defaultdict
from fractions import Fraction as F
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np

from ..student_slot_credit.edit import shapley
from . import train

v, check = train.v, train.check


def predict(fields, action, selectors):
    """The target values, reward and visibility labels are never parameters."""
    args = {}
    for arg, key in selectors[action].items():
        if key is not None and key in fields and v.l.shape(arg, fields[key]):
            args[arg] = fields[key]
    return args


def score(data, owners, models):
    stats, owner_values = {}, {}
    for mask, model in models.items():
        count = Counter()
        tasks = defaultdict(Counter)
        tools = defaultdict(Counter)
        for row in data:
            predicted = predict(row.fields, row.action, model)
            n = len(row.target)
            covered = int(len(predicted) == n)
            correct = int(predicted == row.target)
            hit = sum(predicted.get(k) == y for k, y in row.target.items())
            count.update(dict(calls=1, exact=correct, covered=covered, wrong=covered-correct,
                              abstained=1-covered, slots=n, given=len(predicted), hits=hit))
            tasks[row.task].update(dict(total=1, exact=correct))
            tools[v.env.LABELS[row.action]].update(dict(calls=1, exact=correct, covered=covered))
        per_owner = defaultdict(list)
        for task, group in tasks.items():
            per_owner[owners[task]].append(F(group["exact"], group["total"]))
        rates = {o: sum(vals)/len(vals) for o, vals in per_owner.items()}
        check(rates and count["calls"] == count["covered"] + count["abstained"])
        mean = sum(rates.values())/len(rates)
        stats[mask] = dict(count, tasks=len(tasks), missing_tasks=len(owners)-len(tasks),
                           users=len(rates), missing_users=len(set(owners.values()))-len(rates),
                           exact_mean=str(mean), mean=float(mean), tools={k: dict(x) for k,x in tools.items()})
        owner_values[mask] = rates
    check(all(set(val) == set(owner_values[0]) for val in owner_values.values()))
    return stats, owner_values


def contributions(scores, per_owner):
    values = {k: F(item["exact_mean"]) for k, item in scores.items()}
    bits = (1, 2, 4)
    allocation = shapley(bits, lambda group: values[sum(group)])
    users = sorted(per_owner[0])
    draws = np.random.default_rng(24122587).integers(0, len(users), size=(4000, len(users)))
    report = {}
    for bit, name in zip(bits, train.SOURCES, strict=True):
        less = train.ALL ^ bit
        changes = [per_owner[train.ALL][u]-per_owner[less][u] for u in users]
        difference = values[train.ALL] - values[less]
        check(sum(changes)/len(changes) == difference)
        samples = np.asarray(changes, dtype=float)[draws].mean(1)
        report[name] = dict(increment=str(difference), delta=float(difference),
                            ci=np.quantile(samples, [.025, .975]).tolist(),
                            hits=scores[train.ALL]["exact"] - scores[less]["exact"],
                            wrong=scores[train.ALL]["wrong"] - scores[less]["wrong"],
                            shapley=str(allocation[bit]))
    return report


def aggregate(reports):
    # Each account contributes its mean over available teacher panels exactly once.
    combined = {k: defaultdict(list) for k in range(8)}
    for panel in reports:
        for mask, rows in panel.items():
            for owner, score in rows.items():
                combined[mask][owner].append(score)
    scores, values = {}, {}
    for mask, group in combined.items():
        values[mask] = {user: sum(items)/len(items) for user, items in group.items()}
        mean = sum(values[mask].values())/len(group)
        scores[mask] = dict(exact_mean=str(mean), mean=float(mean), users=len(group))
    changes = {}
    gains = shapley((1, 2, 4), lambda c: F(scores[sum(c)]["exact_mean"]))
    users = sorted(values[0])
    draws = np.random.default_rng(24122588).integers(0, len(users), size=(4000, len(users)))
    for bit, name in zip((1, 2, 4), train.SOURCES, strict=True):
        less = train.ALL ^ bit
        delta = [values[train.ALL][k]-values[less][k] for k in users]
        mean = sum(delta)/len(delta)
        changes[name] = dict(increment=str(mean), delta=float(mean), shapley=str(gains[bit]),
                             ci=np.quantile(np.array(delta, float)[draws].mean(1), [.025, .975]).tolist())
    return dict(scores=scores, contributions=changes)


def run(repo):
    _, _, episodes, fit, test = train.host.load(repo)
    lock, models = train.fit(episodes, fit)
    check(lock == json.loads((train.HERE/"lock.json").read_bytes()))
    owners = {k: x.owner for k, x in test.items()}
    check(not set(owners.values()) & set(fit.values()))
    held = {key: list(train.rows(episodes[key], owners, False)) for key in train.SOURCES}
    report = {}
    for label in ("all", "successful"):
        by_teacher, panels = {}, []
        for key in train.SOURCES:
            data = [row for row in held[key] if label == "all" or row.success]
            scores, users = score(data, owners, models)
            by_teacher[key] = dict(exposure=train.visibility(data), scores=scores,
                                   contributions=contributions(scores, users))
            panels.append(users)
        report[label] = dict(panels=by_teacher, overall=aggregate(panels))
    return dict(results=report, disjoint=True, sources={k: sha256((train.HERE/k).read_bytes()).hexdigest()
                for k in ("lock.json", "live.py", "../student_slot_credit/edit.py")})


if __name__ == "__main__":
    print(json.dumps(run(Path(sys.argv[1])), sort_keys=True, indent=2, allow_nan=False))
