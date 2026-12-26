"""Counterfactual replay of sparse committees on all observed public order rosters."""
from fractions import Fraction as F
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np

from match_fit import NAMES, R, RAND
from pointer_fit import key
from prefix import HERE, require
from retail_pointer import reference, split
from scale import evaluations

PIN = "4e6072ad8a07db7f6d4b52b3c55041e05e37061ef4002831c1c739d0ec9882bb"
STATIC = ("ordered", "dense", "singles", "pool", "best_single", "best_pair", "rule")
BASES = ("ordered", "singles", "pool", "rule", "random")


def load(folder):
    raw = (HERE/"match_lock.json").read_bytes()
    require(sha256(raw).hexdigest() == PIN, "frozen graph")
    doc = json.loads(raw)
    for k, h in doc["source"].items():
        require(sha256((HERE/k).read_bytes()).hexdigest() == h, "source")
    for i, row in enumerate(doc["folds"]):
        with np.load(folder/f"fold{i}.npz", allow_pickle=False) as f:
            m = {k:f[k] for k in f.files}
        require({k:key(v) for k,v in m.items()} == row["digest"], "parameters")
        yield m


def vote(choices, width):
    """Earliest forced answer under arbitrary unseen votes, tied by candidate position."""
    votes = np.zeros(width, dtype=int)
    stop = None
    winner = None
    for count, value in enumerate(choices, 1):
        votes[value] += 1
        if stop is None:
            lead = int(votes.argmax())
            remaining = len(choices)-count
            if all(j == lead or votes[lead]-votes[j] >= remaining+int(j < lead)
                   for j in range(width)):
                stop, winner = count, lead
    require(winner == votes.argmax(), "premature halt")
    return winner, stop


def choices(c, m):
    n = len(c.products)
    one = (m["singles"] @ c.x.T).argmax(axis=1)
    pair = (m["pairs"] @ c.x.T).argmax(axis=1)
    selected = dict(pool=int((m["pool"] @ c.x.T).argmax()), rule=c.rule[0],
                    best_single=int(one[m["best_single"][0]]), best_pair=int(pair[m["best_pair"][0]]))
    costs = {}
    replace = []
    for name in (*NAMES, "ordered", "singles", "dense"):
        seq = one if name == "singles" else pair if name == "dense" else pair[m[name]]
        selected[name], costs[name] = vote(seq, n)
        if name in NAMES:
            counts = 2*np.bincount(seq, minlength=n)
            for i, idx in enumerate(m[name]):
                j = idx % R
                require(idx//R == i, "endpoint")
                w = counts.copy()
                w[seq[i]] -= 2
                w[one[i]] += 1
                w[one[j+R]] += 1
                require(w.sum() == 2*R and w.min() >= 0, "counterfactual mass")
                replace.append(int(w.argmax()))
    random_counts = np.eye(n, dtype=np.int64)[pair[m["random"]]].sum(axis=1)
    actions = [selected[k] for k in (*NAMES, *STATIC)]
    return np.array([*actions, *replace, *random_counts.argmax(axis=1)], dtype=int), costs


def score_user(test, m):
    size = len(NAMES)+len(STATIC)+len(NAMES)*R+RAND
    success = np.zeros(size, dtype=np.int64)
    exact = np.zeros_like(success)
    evaluated = {}
    calls = 0
    for goal, seen in test:
        present = set()
        trial = np.ones(size, bool)
        for c in seen:
            idx, budget = choices(c, m)
            calls += 1
            for k, v in budget.items():
                evaluated[k] = evaluated.get(k, 0)+v
            if c.order not in goal:
                continue
            present.add(c.order)
            mask = np.array([x in goal[c.order] for x in c.products])
            trial &= mask[idx]
        trial &= (present == set(goal))
        success += trial
        exact += trial & all(len(s) == 1 for s in goal.values())
    return success, exact, evaluated, calls


def main(tau, retail, folder):
    orders, _, owners, goals = reference(retail)
    held_test = evaluations(tau, orders, owners, goals)
    trials, hit, exact = [], [], []
    edges = {k:[] for k in NAMES}
    compute, total = {}, 0
    agreement = {k:0 for k in NAMES}
    panel = (*NAMES, *STATIC)
    for fold, m in enumerate(load(folder)):
        _, held = split(owners, fold)
        for k in NAMES:
            agreement[k] += int((m[k] == m["ordered"]).sum())
        before = len(hit)
        for owner in held:
            a, b, count, calls = score_user(held_test[owner], m)
            trials.append(len(held_test[owner]))
            hit.append(a)
            exact.append(b)
            total += calls
            for k,v in count.items():
                compute[k] = compute.get(k, 0)+int(v)
        z = np.sum(hit[before:], axis=0)
        for i,k in enumerate(NAMES):
            start = len(panel)+i*R
            edges[k].extend((z[i]-z[start:start+R]).tolist())
    require(sum(trials) == 284 and len(trials) == 36 and total == 482, "fixed panel")
    a = np.stack(hit)
    b = np.stack(exact)
    require((b <= a).all(), "all targets")
    def stats(v, w, rep):
        return dict(hit=str(F(int(v.sum()), rep)), complete=str(F(int(w.sum()), rep)),
                    macro=str(sum(F(int(q), n*rep) for n,q in zip(trials,v,strict=True))/len(v)))
    result = {k:stats(a[:,i], b[:,i], 1) for i,k in enumerate(panel)}
    result["random"] = stats(a[:,-RAND:].sum(axis=1), b[:,-RAND:].sum(axis=1), RAND)
    require(result["rule"]["hit"] == "203" and result["rule"]["complete"] == "151", "rule")
    for k in NAMES:
        result[k]["pass"] = all(F(result[k][metric]) > F(result[base][metric])
                                for metric in ("hit", "macro") for base in BASES)
    report = dict(results=result, replacement_delta=edges, trials=trials, lock=PIN, calls=total,
                  evaluated_if_short=compute, ordered_overlap=agreement,
                  random_by_trial_total=a[:,-RAND:].sum(axis=0).tolist(),
                  per_owner=a[:, :len(panel)].tolist(), columns=panel,
                  code={n:sha256((HERE/n).read_bytes()).hexdigest() for n in ("scale.py","match_eval.py")})
    print(json.dumps(report, sort_keys=True, separators=(",", ":")))


if __name__ == "__main__":
    main(*(Path(x) for x in sys.argv[1:]))
