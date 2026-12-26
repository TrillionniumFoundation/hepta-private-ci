"""Fit a small pre-vote controller from training accounts only."""
from collections import defaultdict
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np

from match_eval import load, vote
from prefix import HERE, require
from retail_pointer import behavior, contexts, episodes, reference, split

MASKS = np.arange(1 << 16, dtype=np.int32)
BITS = (MASKS[:, None] >> np.arange(16, dtype=np.int32)) & 1
CONDITIONS = ("protected", "budget", "retain", "free")
UNNAMED = sum(1 << j for j in range(16) if not j & 2)
FILES = ("SWITCH_PLAN.md", "match_lock.json", "match_eval.py", "switch_fit.py",
         "retail_pointer.py", "sources.json", "prefix.py")


def signals(c):
    top = c.rule[0]
    # All-message section starts at 16. Offsets 3 and 6 flag title and option hits.
    flags = (top != 0, sum(map(any, c.named)) == 1,
             c.x[:, 19].sum() >= 2, c.x[top, 22] != 0)
    return sum(int(v) << j for j, v in enumerate(flags))


def options(c, heads):
    require(len(heads) == 18, "single-head panel")
    votes = (heads @ c.x.T).argmax(axis=1)
    other, work = vote(votes, len(c.x))
    return signals(c), c.rule[0], other, work


def samples(tau, orders, owners):
    per = defaultdict(list)
    for teacher in range(3):
        for e in episodes(tau, teacher):
            k = e["task_id"]
            if k not in owners or e["reward_info"]["reward"] != 1:
                continue
            owner = owners[k]
            later = behavior(e, orders)
            for c in contexts(e, orders):
                require(orders[c.order]["user_id"] == owner, "owner")
                choices = tuple(int(p in later[c.order]) for p in c.products)
                if 0 < sum(choices) < len(choices):
                    per[owner].append((c, choices))
    require(sum(map(len, per.values())) == 655, "training reference")
    return per


def table(rows, heads):
    totals = np.zeros((4, 16), dtype=np.int32)
    for c, y in rows:
        j, a, b, count = options(c, heads)
        totals[:, j] += (1, y[a], y[b]-y[a], count)
    return totals


def prefer(score, cost, legal):
    require(len(score) == len(cost) == len(legal) and legal.any(), "feasible")
    allowed = legal & (score == np.max(score[legal]))
    tied = allowed & (cost == np.min(cost[allowed]))
    return int(np.flatnonzero(tied)[0])


def select(counts):
    n, baseline, delta, work = counts.sum(axis=0, dtype=np.int32)
    by_owner = BITS @ counts[:, 2].T
    score = by_owner.sum(axis=1)
    cost = BITS @ work
    protected = np.all(by_owner >= 0, axis=1)
    budget = 2*cost <= work.sum()
    allowed = dict(protected=protected & budget, budget=budget, retain=protected,
                   free=np.ones_like(budget))
    result = {}
    for k, subset in allowed.items():
        i = prefer(score, cost, subset)
        result[k] = dict(mask=i, gain=int(score[i]), cost=int(cost[i]),
                         losing=int(np.sum(by_owner[i] < 0)), feasible=int(subset.sum()))
    return dict(rows=int(n.sum()), baseline=int(baseline.sum()), work=int(work.sum()),
                sizes=n.tolist(), plans=result)


def main(tau, retail, models):
    orders, _, owners, _ = reference(retail)
    data = samples(tau, orders, owners)
    folds = []
    previous = json.loads((HERE/"match_lock.json").read_bytes())["folds"]
    for fold, m in enumerate(load(models)):
        active, held = split(owners, fold)
        judges = active[18:]
        require(len(judges) == 12 and not set(judges) & set(held), "participants")
        counts = np.stack([table(data[u], m["singles"]) for u in judges])
        row = select(counts)
        require(row["rows"] == previous[fold]["judge_rows"], "panel parity")
        row["delete"] = [select(np.delete(counts, j, axis=0))["plans"]["protected"]["mask"]
                         for j in range(len(judges))]
        row["stats"] = counts.tolist()
        folds.append(row)
    obj = dict(code={f:sha256((HERE/f).read_bytes()).hexdigest() for f in FILES}, folds=folds)
    print(json.dumps(obj, sort_keys=True, separators=(",", ":")))


if __name__ == "__main__":
    main(*(Path(a) for a in sys.argv[1:]))
