"""Paired order-set imitation with and without position, context and known source."""
from collections import Counter, defaultdict
from fractions import Fraction as F
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np

from . import train, selector as s

check = s.check
PAIRS = (
    ("pooled", "pooled_no_position"), ("own", "own_no_position"),
    ("own", "pooled"), ("own_no_position", "pooled_no_position"),
    ("pooled", "pooled_reversed"), ("own", "own_reversed"),
    ("pooled", "pooled_global"), ("own", "own_global"),
    ("own", "first_unread"), ("own", "unread"), ("own", "prefer_all"),
    *(("pooled", "without_"+k) for k in train.SOURCES),
)


def predict(obs, policies, source):
    index = train.SOURCES.index(source)
    own = policies[str(1 << index)]
    pooled = policies["7"]
    result = {}
    for name, pair in (("own", own), ("pooled", pooled)):
        result[name] = s.decide(obs, pair["position"])
        result[name+"_no_position"] = s.decide(obs, pair["set"])
        result[name+"_reversed"] = s.decide(obs, pair["position"], reverse=True)
        result[name+"_global"] = s.decide(obs, pair["position"], coarse=True)
        check(s.decide(obs, pair["set"], reverse=True) == result[name+"_no_position"])
    for j, name in enumerate(train.SOURCES):
        result["single_"+name] = s.decide(obs, policies[str(1 << j)]["position"])
        result["without_"+name] = s.decide(obs, policies[str(7 ^ (1 << j))]["position"])
    _, choices = s.options(obs)
    for k in ("first_unread", "unread", "prefer_all"):
        result[k] = choices[k]
    return result


def observations(data, owners, policies, name):
    counts = defaultdict(Counter)
    task_total = Counter()
    successes = defaultdict(Counter)
    for row in data:
        predictions = predict(row.context, policies, name)
        target = frozenset(row.labels)
        # This upper bound is never available to any actual selector.
        _, space = s.options(row.context)
        task_total[row.task] += 1
        successes["best_candidate"][row.task] += int(target in space.values())
        for key, chosen in predictions.items():
            check(chosen <= set(row.context.roster))
            hit = int(chosen == target)
            counts[key].update(dict(messages=1, complete=hit, abstain=int(not chosen),
                                    excess=len(chosen-target), missing=len(target-chosen),
                                    proposed=len(chosen), expected=len(target)))
            if len(row.labels) > 1:
                counts[key]["parallel_hits"] += hit
            else:
                counts[key]["single_hits"] += hit
            if row.accompanying != "only_read":
                counts[key]["mixed_hits"] += hit
            successes[key][row.task] += hit
    scores, values = {}, {}
    for key, rows in successes.items():
        group = defaultdict(list)
        for task, n in task_total.items():
            group[owners[task]].append(F(rows[task], n))
        by_user = {owner: sum(vals)/len(vals) for owner, vals in group.items()}
        values[key] = by_user
        mean = sum(by_user.values())/len(by_user)
        check(0 <= mean <= 1 and len(task_total) <= len(owners))
        scores[key] = dict(counts[key], users=len(group), tasks=len(task_total), mean=float(mean),
                           exact=str(mean), missing_tasks=len(owners)-len(task_total))
    return scores, values


def paired(by_user):
    ids = sorted(by_user["own"])
    check(all(set(ids) == set(row) for row in by_user.values()))
    draws = np.random.default_rng(24122591).integers(0, len(ids), size=(4000, len(ids)))
    panel = {}
    for high, low in PAIRS:
        delta = [by_user[high][uid]-by_user[low][uid] for uid in ids]
        mean = sum(delta)/len(delta)
        panel[f"{high}-{low}"] = dict(delta=float(mean), exact=str(mean),
                                      ci=np.quantile(np.asarray(delta, float)[draws].mean(1), [.025, .975]).tolist())
    return panel


def combine(panels):
    grouped = defaultdict(lambda: defaultdict(list))
    for panel in panels:
        for key, values in panel.items():
            for uid, number in values.items():
                grouped[key][uid].append(number)
    means = {key: {u: sum(vals)/len(vals) for u, vals in group.items()} for key, group in grouped.items()}
    scores = {}
    for k, v in means.items():
        mean = sum(v.values())/len(v)
        scores[k] = dict(mean=float(mean), exact=str(mean), users=len(v))
    return dict(scores=scores, paired=paired(means))


def run(repo):
    _, _, episodes, old, test = s.host.load(repo)
    lock = train.fit(episodes, old)
    check(lock == json.loads((train.HERE/"lock.json").read_bytes()))
    owners = {k: v.owner for k, v in test.items()}
    check(not set(owners.values()) & set(old.values()))
    held = {name: s.panel(episodes[name], owners, False) for name in train.SOURCES}
    report = {}
    for key in ("all", "only_read"):
        rows, panels = {}, []
        for name, batches in held.items():
            data = [row for row in batches if key == "all" or row.accompanying == "only_read"]
            scores, values = observations(data, owners, lock["policies"], name)
            rows[name] = dict(scores=scores, structure=s.structure(data), paired=paired(values))
            panels.append(values)
        report[key] = dict(sources=rows, overall=combine(panels))
    return dict(data=report, disjoint=True, sources={k: sha256((train.HERE/k).read_bytes()).hexdigest()
                for k in ("lock.json", "live.py")})


if __name__ == "__main__":
    print(json.dumps(run(Path(sys.argv[1])), sort_keys=True, indent=2, allow_nan=False))
