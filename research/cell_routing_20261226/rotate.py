"""Training-only role swaps with an exact, dominance-pruned gate search."""
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np

from compact import q24
from match_eval import load
from pointer_fit import design, estimate, key, moments
from prefix import HERE, require
from retail_pointer import reference, split
from switch_fit import BITS, prefer, samples, signals

FILES = ("ROTATE_PLAN.md", "rotate.py", "switch_fit.py", "match_eval.py", "match_lock.json",
         "pointer_fit.py", "retail_pointer.py", "prefix.py", "sources.json", "compact.py")
RUNS = 120
HEADS = 18
SIZE = 30


def schedule(fold):
    rng = np.random.default_rng(528740+fold)
    rows = []
    for _ in range(4):
        a = rng.permutation(SIZE)
        rows.extend(np.roll(a, -j) for j in range(SIZE))
    table = np.stack(rows)
    require(np.all(np.sort(table, axis=1) == np.arange(SIZE))
            and np.all(np.sort(table, axis=0) == np.arange(SIZE).repeat(4)[:,None]), "design")
    return table


def batch_vote(choice, widths):
    """Exact early exit from prefixes, using the full winner only for vectorized replay."""
    n, length = choice.shape
    require(length == HEADS and len(widths) == n and np.all(choice >= 0) and
            np.all(choice < widths[:,None]) and np.all((widths >= 2) & (widths <= 5)), "ballots")
    labels = np.arange(5)
    tally = (choice[:,:,None] == labels).cumsum(axis=1, dtype=np.int16)
    winner = tally[:,-1].argmax(axis=1)
    margin = tally[np.arange(n), :, winner][:,:,None] - tally
    ignore = (labels == winner[:,None]) | (labels >= widths[:,None])
    need = np.arange(length-1, -1, -1)[None,:,None] + (labels < winner[:,None])[:,None,:]
    done = ((margin >= need) | ignore[:,None,:]).all(axis=2)
    require(done[:,-1].all() and not np.any(done[:,:-1] & ~done[:,1:]), "forced prefix")
    return winner, 1+done.argmax(axis=1)


def best(counts):
    delta = counts[:, 2]
    work = counts[:, 3].sum(axis=0)
    # A bit with no positive row weakly worsens every constraint and the objective.
    # Clearing it also weakly improves both tie breaks.
    use = np.flatnonzero(np.any(delta > 0, axis=0))
    masks = BITS[:1<<len(use), :len(use)] @ (1 << use)
    view = BITS[masks]
    scores = view @ delta.T
    hits = scores.sum(axis=1)
    costs = view @ work
    ok = np.all(scores >= 0, axis=1) & (costs*2 <= work.sum())
    ids = [prefer(hits, costs, keep) for keep in (ok, np.ones_like(ok))]
    return [[int(masks[i]), int(hits[i]), int(costs[i])] for i in ids]


def train(order, owners, data, heads):
    idx, bins, original, widths, targets, by_head = [], [], [], [], [], []
    for i, owner in enumerate(owners):
        for c, y in data[owner]:
            idx.append(i)
            bins.append(signals(c))
            original.append(y[c.rule[0]])
            widths.append(len(y))
            targets.append((*y, *((0,)*(5-len(y)))))
            by_head.append((heads @ c.x.T).argmax(axis=1))
    u, j, base, widths, y, votes = map(np.asarray, (idx, bins, original, widths, targets, by_head))
    pooled = np.zeros((SIZE, 4, 16), dtype=np.int32)
    every = []
    for row in order:
        judge = np.flatnonzero(np.isin(u, row[HEADS:]))
        winner, cost = batch_vote(votes[judge][:,row[:HEADS]], widths[judge])
        sample = np.stack((np.ones_like(winner), base[judge], y[judge,winner]-base[judge], cost), axis=1)
        counts = np.zeros_like(pooled)
        np.add.at(counts, (u[judge], slice(None), j[judge]), sample)
        pooled += counts
        every.append(best(counts))
    require(int(pooled[:,0].sum()) == 48*len(idx), "equal rotation coverage")
    return dict(combined=best(pooled), each=every, work=int(pooled[:,3].sum()),
                histogram=pooled.sum(axis=0).tolist(), size=len(idx),
                judge_coverage=(pooled[:,0]>0).sum(axis=0).tolist())


def main(tau, retail, old, new):
    orders, _, owners, _ = reference(retail)
    data = samples(tau, orders, owners)
    new.mkdir(exist_ok=False)
    folds = []
    for i, m in enumerate(load(old)):
        active, _ = split(owners, i)
        profiles = []
        for u in active:
            rows = [(0, c.x, np.asarray(y, dtype=np.uint8)) for c,y in data[u]]
            profiles.append(q24(estimate(moments(*design(rows, True)))).ravel())
        heads = np.stack(profiles)
        require(np.array_equal(heads[:HEADS], m["singles"]), "same initial committee")
        row = train(schedule(i), active, data, heads)
        row["digest"] = key(heads)
        np.save(new/f"fold{i}.npy", heads, allow_pickle=False)
        folds.append(row)
    out = dict(source={k:sha256((HERE/k).read_bytes()).hexdigest() for k in FILES}, folds=folds)
    print(json.dumps(out, sort_keys=True, separators=(",", ":")))


if __name__ == "__main__":
    main(*(Path(p) for p in sys.argv[1:]))
