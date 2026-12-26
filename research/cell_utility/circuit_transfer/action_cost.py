"""Costs of incorrect shadow suggestions on frozen teacher prefixes."""
from collections import defaultdict
from fractions import Fraction as F
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np

from history_cells import (HERE, NAMES, PENALTY, design, histories, load, prefix,
                           prepare, require, train, weights)

COSTS = (0, 1, 3, 9)
TYPES = ("spurious", "miss", "wrong_tool", "correct_tool", "correct_reply")


def kind(y, p):
    if y == p:
        return 3 if y else 4
    return 0 if y == 0 else (2 if p else 1)


def loss(v, c):
    return v[0]+v[2]+v[1]/(1+c)


def outputs(z, w):
    scores = z.astype(float)@w.astype(float)
    require(abs(scores).max() <= 8*prefix.Q, "score range")
    winner = scores[:, 1:].argmax(axis=1)+1
    gap = scores[np.arange(len(z)), winner]-scores[:, 0]
    require((gap == np.rint(gap)).all(), "exact Q24")
    return (gap.astype(np.int64), winner)


def choose(gap, winner, truth, mass, c):
    """Increasing thresholds. Remove all equal-scored calls as one unit."""
    events = defaultdict(list)
    errors = F(0)
    calls = 0
    for g, w, y, m in zip(gap, winner, truth, mass, strict=True):
        p = int(w) if g > 0 else 0
        bad = m if p != y and p else F(0)
        miss = m/(1+c) if y else F(0)
        errors += bad if p else miss
        if p:
            events[int(g)].append(miss-bad)
            calls += 1
    candidate = (errors, calls, 0)
    for threshold, batch in sorted(events.items()):
        calls -= len(batch)
        errors += sum(batch)
        candidate = min(candidate, (errors, calls, threshold))
    require(errors == sum(m for m, y in zip(mass, truth) if y)/(1+c), "reply limit")
    return candidate


def optimize(rows, cluster, z, models):
    truth = [s.y for s in rows]
    mass = weights(rows, cluster)
    results = {str(c): {} for c in COSTS}
    for k in range(8):
        gap, winner = outputs(z, models[k])
        for c in COSTS:
            errors, n, threshold = choose(gap, winner, truth, mass, c)
            results[str(c)][k] = (errors + k.bit_count()*PENALTY, n, k.bit_count(), k, threshold)
    lock = {}
    for c, candidates in results.items():
        picks = {"base": candidates[0], "full": candidates[7], "select": min(candidates.values())}
        lock[c] = {key: [m, tau, calls, str(value)] for key, (value, calls, _, m, tau)
                   in picks.items()}
    return lock


def episodes(folder, study, name, rows):
    _, archive = load(folder, study.domain, name)
    by_sample = {r.sample: i for i, r in enumerate(rows)}
    episodes = []
    for ep in archive:
        if prefix.task_root(study.domain, ep["task_id"]) in study.blocks[2]:
            episodes.append([by_sample[s.sample] for s in prefix.project(study.domain, name, ep)])
    require(sorted(sum(episodes, [])) == list(range(len(rows))) and
            len(episodes) == 4*len(study.blocks[2]), "episode coverage")
    return episodes


def evaluate(rows, cluster, episodes, guess):
    mass = weights(rows, cluster)
    groups = sorted({cluster[s.source] for s in rows})
    by_group = {k: [F(0)]*5 for k in groups}
    counts = [0]*5
    for step, p, m in zip(rows, guess, mass, strict=True):
        i = kind(step.y, p)
        by_group[cluster[step.source]][i] += m*len(groups)
        counts[i] += 1
    require(all(sum(v) == 1 for v in by_group.values()), "group mass")
    first = complete = empty = 0
    for order in episodes:
        if not order:
            empty += 1
            continue
        before = next((j for j, i in enumerate(order) if guess[i] != rows[i].y), len(order))
        first += before
        complete += int(before == len(order))
    return [counts, [first, complete, empty], [list(map(str, v)) for v in by_group.values()]]


def aggregate(item):
    return tuple(sum(map(F, column))/len(item[2]) for column in zip(*item[2], strict=True))


def threshold_point(base, full):
    a, b = map(aggregate, (base, full))
    intercept = loss(b, 0) - loss(a, 0)
    slope = (b[0]+b[2]) - (a[0]+a[2])
    return [str(intercept), str(slope), str(-intercept/slope) if slope else None]


def score(folder, study, hist, name, models, masks, lock):
    rows = study.collect(name, 2)
    episodes_for_rows = episodes(folder, study, name, rows)
    z = design(rows, hist)
    out = {m: outputs(z, models[m]) for m in range(8)}
    unique, arms = {}, {}
    def add(arm, mask, threshold):
        code = "reply" if mask == -1 else f"{mask}/{threshold}"
        arms[arm] = code
        if code not in unique:
            if mask == -1:
                pred = np.zeros(len(rows), dtype=int)
            else:
                gap, choice = out[mask]
                pred = np.where(gap > threshold, choice, 0)
            unique[code] = evaluate(rows, study.cluster, episodes_for_rows, pred)
    for arm, m in (("reply", -1), ("base", 0), ("full", 7), ("select", masks["selected"])):
        add(arm, m, 0)
    for c, panel in lock.items():
        for arm, (m, threshold, _, _) in panel.items():
            add(c+"/"+arm, m, threshold)
    return dict(positions=len(rows), episodes=len(episodes_for_rows), arms=arms, panels=unique,
                full_minus_base=threshold_point(unique[arms["base"]], unique[arms["full"]]))


def run(folder, lockfile, results=None):
    teacher = json.loads((HERE/"teacher_lock.json").read_bytes())["domains"]
    fixed = json.loads((HERE/"history_lock.json").read_bytes())["folds"]
    locks, pending = {}, []
    for domain in prefix.DOMAINS:
        study = prepare(folder, domain)
        hist = histories(folder, study)
        for name in NAMES:
            key = domain+"/"+name
            old = teacher[domain]["folds"][name]
            entry, models = train(study, hist, name, old)
            require(dict(entry, pool="+".join(old["sources"])) == fixed[key], "model drift")
            rows = study.collect(name, 1)
            locks[key] = optimize(rows, study.cluster, design(rows, hist), models)
            if results:
                pending.append((key, study, hist, name, models, entry, locks[key]))
    refs = ("action_cost.py", "COST_PLAN.md", "history_lock.json", "history_cells.py")
    payload = dict(folds=locks, pins={k: sha256((HERE/k).read_bytes()).hexdigest() for k in refs})
    if results:
        require(json.loads(lockfile.read_bytes()) == payload, "choice drift")
        payload = dict(lock_sha256=sha256(lockfile.read_bytes()).hexdigest(), types=TYPES,
                       folds={k: score(folder, *args) for k, *args in pending})
    with (results or lockfile).open("x") as f:
        json.dump(payload, f, separators=(",", ":"), sort_keys=True)
        f.write("\n")


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
