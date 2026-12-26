"""Account-only matching based on observed teacher choices. No evaluation teacher is opened."""
from functools import lru_cache
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np

from compact import q24
from pointer_fit import design, estimate, key, moments
from prefix import HERE, require
from retail_pointer import reference, split, train_data

R = 9
J = 12
NAMES = ("local", "external", "optimal")
RAND = 128


def optimal(weights):
    n = len(weights)
    require(weights.shape == (n, n) and 0 < n <= 12, "bounded assignment")
    @lru_cache(None)
    def search(remaining):
        if not remaining:
            return 0, ()
        i = n-remaining.bit_count()
        best = -10**20
        winner = None
        for j in range(n):
            if remaining & (1 << j):
                tail, partner = search(remaining ^ (1 << j))
                v = int(weights[i, j])+tail
                if v > best:
                    best = v
                    winner = (j, *partner)
        return best, winner
    return search((1 << n)-1)


def stable(left, right):
    """Both tables have the same orientation. Larger scores preferred."""
    n = len(left)
    require(left.shape == right.shape == (n, n) and 0 < n <= 12, "preference tables")
    order = np.argsort(-left, axis=1, kind="stable")
    free = list(range(n))
    proposed = [0]*n
    hold = [-1]*n
    def priority(i, j):
        return int(right[i, j]), -i
    while free:
        i = free.pop()
        require(proposed[i] < n, "no partner")
        j = int(order[i, proposed[i]])
        proposed[i] += 1
        old = hold[j]
        if old == -1 or priority(i, j) > priority(old, j):
            hold[j] = i
            if old >= 0:
                free.append(old)
        else:
            free.append(i)
    match = tuple(hold.index(i) for i in range(n))
    for i, j in enumerate(match):
        for k in range(n):
            if (int(left[i, k]), -k) > (int(left[i, j]), -j):
                require(priority(hold[k], k) > priority(i, k), "blocking pair")
    require(n <= sum(proposed) <= n*n, "proposal budget")
    return match, sum(proposed)


def evaluate(w, rows):
    """One independent scalar per model and local teacher, aggregated over this owner's rows."""
    hit = np.zeros(len(w), dtype=np.int64)
    for _, x, y in rows:
        choice = (w @ x.T).argmax(axis=1)
        hit += y[choice]
    require(rows, "empty preference sample")
    return (hit*1_000_000)//len(rows)


def score(table, assignment):
    return sum(int(table[i, j]) for i,j in enumerate(assignment))


def edges(assignment):
    require(len(assignment) == R and sorted(assignment) == list(range(R)), "one to one")
    return [i*R+j for i,j in enumerate(assignment)]


def create(active, train, fold):
    senders, judges = active[:2*R], active[2*R:]
    require(len(judges) == J and len(set(active)) == len(active) == 2*R+J, "roles")
    stats = [moments(*design(train[u], True)) for u in senders]
    singles = np.stack([q24(estimate(a)).ravel() for a in stats])
    pool = q24(estimate(sum(stats))).reshape(1, -1)
    pairs = np.stack([q24(estimate(a+b)).ravel() for a in stats[:R] for b in stats[R:]])
    left, right = np.zeros((R, R), int), np.zeros((R, R), int)
    for i in range(R):
        left[i] = evaluate(pairs[i*R:(i+1)*R], train[senders[i]])
        right[:, i] = evaluate(pairs[i::R], train[senders[R+i]])
    values = np.array([evaluate(pairs, train[u]) for u in judges]).reshape(J,R,R)
    s = np.array([evaluate(singles, train[u]) for u in judges])
    table = values.sum(axis=0)
    local, p = stable(left, right)
    external, q = stable(table, table)
    value, best = optimal(table)
    assignment = dict(local=local, external=external, optimal=best, ordered=tuple(range(R)))
    quality = {k:score(table, v) for k,v in assignment.items()}
    require(value == max(quality.values()), "assignment maximum")
    agreement = []
    for one in values:
        alternative, _ = stable(table-one, table-one)
        _, target = optimal(table-one)
        agreement.append([sum(i == j for i,j in zip(a,b,strict=True)) for a,b in
                          [(external, alternative), (best, target)]])
    rng = np.random.default_rng(528600 + fold)
    selections = {k:np.array(edges(v), dtype="<i8") for k,v in assignment.items()}
    selections["random"] = np.array([edges(rng.permutation(R)) for _ in range(RAND)], dtype="<i8")
    selections["best_single"] = np.array([s.sum(axis=0).argmax()], dtype="<i8")
    selections["best_pair"] = np.array([table.argmax()], dtype="<i8")
    models = dict(pairs=pairs, singles=singles, pool=pool, **selections)
    check = dict(proposals=[p, q], quality=quality, retained=agreement,
                 eligible_senders=sum(len(train[u]) for u in senders),
                 judge_rows=sum(len(train[u]) for u in judges),
                 score_budget=dict(local=2*R*R, external=J*R*R, best_single=2*R*J),
                 overlap={k:len(set(selections[k]) & set(selections["optimal"]))
                          for k in assignment}, digest={k:key(v) for k,v in models.items()})
    return models, check


def main(tau, retail, output):
    orders, _, owners, _ = reference(retail)
    train = train_data(tau, orders, owners)
    output.mkdir(exist_ok=False)
    files = ("MATCH_PLAN.md","match_fit.py","retail_pointer.py","pointer_fit.py",
             "compact.py","prefix.py","sources.json")
    report = dict(folds=[], source={k:sha256((HERE/k).read_bytes()).hexdigest() for k in files})
    for i in range(6):
        active, held = split(owners, i)
        require(not set(held) & set(active), "split")
        m, summary = create(active, train, i)
        np.savez(output/f"fold{i}.npz", **m)
        report["folds"].append(summary)
    print(json.dumps(report, sort_keys=True, indent=2))


if __name__ == "__main__":
    main(*(Path(a) for a in sys.argv[1:]))
