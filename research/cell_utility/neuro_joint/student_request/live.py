"""Paired contrasts for extra reads, target recall and utility on the old account panel."""
from collections import Counter, defaultdict
from fractions import Fraction as F
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np

from . import train

check, r, f = train.check, train.r, train.f
ARMS = ("base", *train.ARMS)
METRICS = ("fewer_extra", "recall_change", "net_change")
THRESHOLD = (0, -.02, -.005)


def stats(turns, owners, frozen, updates):
    counts = {k: Counter() for k in ARMS}
    by_task = {k: defaultdict(Counter) for k in ARMS}
    for row in turns:
        guesses = {name: train.policy(row.context, row.flags, frozen, updates.get(name, {}))
                   for name in ARMS}
        base = guesses["base"] - row.target
        for k, proposed in guesses.items():
            check(proposed <= set(row.context.observed.roster))
            correct = int(proposed == row.target and bool(row.target))
            extra = proposed - row.target
            net = correct - len(extra)
            measures = dict(n=1, net=net, hit=correct, nonempty=int(bool(row.target)), extra=len(extra),
                            triggered=int(bool(proposed)), empty_false=int(not row.target and bool(proposed)),
                            avoided=len(base-extra), added=len(extra-base), missing=len(row.target-proposed))
            counts[k].update(measures)
            by_task[k][row.task].update(measures)
    values = {}
    for arm, tasks in by_task.items():
        check(set(tasks) == set(owners))
        by_owner = defaultdict(list)
        for task, x in tasks.items():
            check(x["n"] > 0 and x["nonempty"] > 0)
            by_owner[owners[task]].append((F(-x["extra"], x["n"]), F(x["hit"], x["nonempty"]),
                                           F(x["net"], x["n"])))
        values[arm] = {uid: tuple(sum(nums)/len(nums) for nums in zip(*items, strict=True))
                       for uid, items in by_owner.items()}
    return values, counts


def gate(panel):
    def pass_metric(i, lower):
        return lower > 0 if i == 0 else lower >= THRESHOLD[i]
    return {k: all(pass_metric(i, values[m]["ci"][0]) for i, m in enumerate(METRICS))
            for k, values in panel.items()}


def paired(panels):
    check(len(panels) == 3)
    ids = sorted(panels[0]["base"])
    check(len(ids) == 23 and all(set(ids) == set(items) for tab in panels for items in tab.values()))
    draws = np.random.default_rng(24122593).integers(0, len(ids), size=(20000, len(ids)))
    tail = .05 / (2 * len(train.ARMS) * len(METRICS))
    results = {}
    for arm in train.ARMS:
        results[arm] = {}
        for i, metric in enumerate(METRICS):
            delta = [sum(panel[arm][uid][i] - panel["base"][uid][i] for panel in panels)/len(panels)
                     for uid in ids]
            mean = sum(delta)/len(delta)
            ci = np.quantile(np.asarray(delta, float)[draws].mean(1), [tail, 1-tail])
            results[arm][metric] = dict(exact=str(mean), mean=float(mean), ci=ci.tolist(),
                                        positive=sum(x > 0 for x in delta), negative=sum(x < 0 for x in delta))
    return results


def run(repo):
    _, _, episodes, old, test = r.host.load(repo)
    lock, previous = train.build(episodes, old)
    check(lock == json.loads((train.HERE/"lock.json").read_bytes()))
    baseline = json.loads((train.old.HERE/"results.json").read_bytes())["panels"]
    owners = {k: v.owner for k, v in test.items()}
    check(not set(owners.values()) & set(old.values()))
    values, panels = [], {}
    for j, name in enumerate(train.SOURCES):
        turns = f.cases(episodes[name], owners, False)
        check(r.inventory(turns) == baseline[name]["support"])
        before = previous["models"][str(1 << j)]["primary"]
        rows, scores = stats(turns, owners, before, lock["splits"][name])
        profile = baseline[name]["scores"]["own"]
        for variable, value in scores["base"].items():
            if variable not in ("added", "avoided"):
                check(profile["all"][variable] == value)
        check(F(profile["exact"]) == sum(v[2] for v in rows["base"].values())/len(rows["base"]))
        panels[name] = scores
        values.append(rows)
    aggregate = {k: {m: sum(tab[k][m] for tab in panels.values()) for m in panels["gpt"][k]} for k in ARMS}
    tests = paired(values)
    return dict(panels=panels, aggregate=aggregate, paired=tests, gate=gate(tests), disjoint=True,
                sources={k: sha256((train.HERE/k).read_bytes()).hexdigest()
                         for k in ("lock.json", "live.py", "../student_trigger/results.json")})


if __name__ == "__main__":
    print(json.dumps(run(Path(sys.argv[1])), sort_keys=True, indent=2, allow_nan=False))
