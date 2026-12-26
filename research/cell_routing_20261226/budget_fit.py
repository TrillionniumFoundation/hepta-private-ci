"""Aggregate categorical choice ranks, excluding both a source and six owners each time."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np

from prefix import HERE, file_bytes, require
from retail_pointer import DB, behavior, context, episodes, people, reference, split
from roster import TEACHERS, start
from switch_fit import signals

FILES = ("BUDGET_PLAN.md", "budget_fit.py", "roster.py", "retail_pointer.py",
         "switch_fit.py", "prefix.py", "sources.json")


def pattern(c):
    return signals(c) + 16*int(c.x[c.rule[0],19]) + 32*int(len(c.x) >= 3)


def eligible(orders, s):
    return [c for k in s.keys if (c := context(orders[k],s.words)) is not None]


def label(c, chosen):
    if not chosen or len(chosen) == len(c.products):
        return 0
    require(chosen < set(c.products), "demonstration label")
    return next((i for i,j in enumerate(c.rule[:2],1) if c.products[j] in chosen), 3)


def additions(tau, teacher, users, orders, owners):
    counts = Counter()
    for e in episodes(tau,teacher):
        k = e["task_id"]
        if k not in owners or e["reward_info"]["reward"] != 1:
            continue
        u = owners[k]
        s = start(e,u,users,orders)
        if s is None:
            continue
        y = behavior(e,orders)
        rows = [(pattern(c),label(c,y.get(c.order,set()))) for c in eligible(orders,s)]
        if any(a for _,a in rows):
            counts["episodes"] += 1
            counts["orders"] += len(rows)
            yield u,rows
    yield None,counts


def main(tau, retail):
    orders, _, owners, _ = reference(retail)
    users = json.loads(file_bytes(retail,DB))["users"]
    index = {u:i for i,u in enumerate(people(owners))}
    by_cell = np.zeros((4,36,64,4), dtype=np.int64)
    info = {}
    # Isolate each source's contribution before choosing three. Avoid using the
    # excluded labels even to set shrinkage, feature boundaries, or tie preferences.
    for t,name in enumerate(TEACHERS):
        for u,rows in additions(tau,t,users,orders,owners):
            if u is None:
                info[name] = rows
                continue
            for j,a in rows:
                by_cell[t,index[u],j,a] += 1
        require(by_cell[t].sum() == info[name]["orders"], "local count")
    fit = {}
    for t,name in enumerate(TEACHERS):
        allowed = [j for j in range(4) if j != t]
        local = by_cell[allowed]
        folds = []
        for f in range(6):
            active, excluded = split(owners,f)
            z = local[:,[index[u] for u in active]].sum(axis=(0,1))
            whole = local.sum(axis=(0,1))
            held = local[:,[index[u] for u in excluded]].sum(axis=(0,1))
            require(np.array_equal(whole-held,z) and z.min() >= 0, "withdrawal")
            # Only pooled bucket counts across the 30 suppliers are exported.
            folds.append(z.tolist())
        require(np.array_equal(np.sum(folds,axis=0), 5*local.sum(axis=(0,1))), "exposures")
        fit[name] = folds
    out = dict(code={k:sha256((HERE/k).read_bytes()).hexdigest() for k in FILES}, info=info, fit=fit)
    print(json.dumps(out, sort_keys=True, separators=(",",":")))


if __name__ == "__main__":
    main(*(Path(v) for v in sys.argv[1:]))
