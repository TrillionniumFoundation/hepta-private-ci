"""Test routing with no current action fields. Hindsight bounds are isolated controls."""
from collections import Counter, defaultdict
from fractions import Fraction as F
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np

from . import train, router as r

check, SOURCES = train.check, train.SOURCES
PAIRS = (
    ("own", "none"), ("own", "pooled"), ("own", "own_coarse"), ("own", "own_unordered"),
    ("own", "own_exact"), ("own", "always"), ("pooled", "pooled_unordered"),
    ("same_state_bound", "own"), ("per_turn_bound", "same_state_bound"),
    *(("pooled", "without_"+k) for k in SOURCES),
)


def predict(context, key, models, prior):
    single = str(1 << SOURCES.index(key))
    out = dict(none=frozenset(), always=r.batch.decide(context.observed, prior[single]["position"]))
    for label, idx in (("own", single), ("pooled", "7")):
        out[label] = r.decide(context, models[idx]["primary"])
        out[label+"_coarse"] = r.decide(context, models[idx]["primary"], simple=True)
        out[label+"_unordered"] = r.decide(context, models[idx]["unordered"])
        out[label+"_exact"] = r.decide(context, models[idx]["exact"])
    for i, source in enumerate(SOURCES):
        out["without_"+source] = r.decide(context, models[str(7 ^ (1 << i))]["primary"])
    return out


def summarize(counts):
    if not counts["n"]:
        return {"n": 0}
    def ratio(a, b):
        return counts[a] / counts[b] if counts[b] else None
    return dict(counts, precision=ratio("hit", "triggered"), recall=ratio("hit", "nonempty"),
                accuracy=ratio("correct", "n"), raw_net=ratio("net", "n"))


def score(rows, owners, key, models, prior, upper):
    counts = defaultdict(lambda: defaultdict(Counter))
    tasks = defaultdict(Counter)
    totals = Counter()
    for row in rows:
        guesses = predict(row.context, key, models, prior)
        # The two counterfactual upper bounds below never affect a frozen guess.
        guesses["same_state_bound"] = r.decide(row.context, upper)
        _, candidates = r.batch.options(row.context.observed)
        guesses["per_turn_bound"] = row.target if row.target in candidates.values() else frozenset()
        groups = ["all"]
        if row.context.observed.scope == "known":
            groups.append("known")
        if row.target:
            groups.append("need")
        totals[row.task] += 1
        for name, chosen in guesses.items():
            check(chosen <= set(row.context.observed.roster))
            net, correct, _ = r.errors(chosen, row.target)
            terms = dict(n=1, net=net, correct=correct, hit=int(bool(row.target) and correct),
                         nonempty=int(bool(row.target)), triggered=int(bool(chosen)),
                         empty_false=int(not row.target and bool(chosen)), proposed=len(chosen),
                         wanted=len(row.target), extra=len(chosen-row.target), missing=len(row.target-chosen))
            for category in groups:
                counts[name][category].update(terms)
            tasks[name][row.task] += net
    check(set(totals) == set(owners))
    values, stats = {}, {}
    for name, table in tasks.items():
        by_owner = defaultdict(list)
        for task, n in totals.items():
            by_owner[owners[task]].append(F(table[task], n))
        rates = {uid: sum(v)/len(v) for uid, v in by_owner.items()}
        values[name] = rates
        mean = sum(rates.values())/len(rates)
        summary = {g: summarize(counts[name][g]) for g in ("all", "known", "need")}
        stats[name] = dict(exact=str(mean), mean=float(mean), **summary)
    check(F(stats["per_turn_bound"]["exact"]) >= F(stats["same_state_bound"]["exact"]) >= 0)
    for name in stats:
        if name not in ("always", "per_turn_bound"):
            check(F(stats[name]["exact"]) <= F(stats["same_state_bound"]["exact"]))
    return values, stats


def paired(values):
    ids = sorted(values["own"])
    check(len(ids) == 23 and all(set(ids) == set(v) for v in values.values()))
    draws = np.random.default_rng(24122592).integers(0, len(ids), size=(4000, len(ids)))
    out = {}
    for a, b in PAIRS:
        changes = [values[a][u] - values[b][u] for u in ids]
        gap = sum(changes)/len(changes)
        out[a+"-"+b] = dict(exact=str(gap), delta=float(gap),
                             ci=np.quantile(np.asarray(changes, float)[draws].mean(1), [.025, .975]).tolist())
    return out


def aggregate(panels):
    part = defaultdict(lambda: defaultdict(list))
    for panel in panels:
        for key, by_owner in panel.items():
            for uid, score in by_owner.items():
                part[key][uid].append(score)
    values = {}
    summary = {}
    for name, group in part.items():
        check(all(len(v) == len(SOURCES) for v in group.values()))
        means = {o: sum(v)/len(v) for o, v in group.items()}
        values[name] = means
        score = sum(means.values())/len(means)
        summary[name] = dict(mean=float(score), exact=str(score))
    return dict(scores=summary, paired=paired(values))


def run(repo):
    _, _, episodes, training, test = r.host.load(repo)
    lock = train.fit(episodes, training)
    check(lock == json.loads((train.HERE/"lock.json").read_bytes()))
    prior = json.loads((train.HERE/"../student_batches/lock.json").read_bytes())["policies"]
    owners = {task: info.owner for task, info in test.items()}
    check(not set(training.values()) & set(owners.values()))
    held = {k: r.cases(episodes[k], owners, False) for k in SOURCES}
    result, panels = {}, []
    for j, name in enumerate(SOURCES):
        data = held[name]
        upper = r.fit({name: r.tally(data, owners)}, 1 << j)
        by_owner, scores = score(data, owners, name, lock["models"], prior, upper)
        result[name] = dict(scores=scores, paired=paired(by_owner), support=r.inventory(data))
        panels.append(by_owner)
    return dict(sources={p: sha256((train.HERE/p).read_bytes()).hexdigest() for p in ("lock.json", "live.py")},
                panels=result, overall=aggregate(panels), disjoint=True)


if __name__ == "__main__":
    print(json.dumps(run(Path(sys.argv[1])), sort_keys=True, indent=2, allow_nan=False))
