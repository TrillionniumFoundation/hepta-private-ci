"""Independent teacher exclusions. Outputs only fit counts, routes and model digests."""
from collections import Counter, defaultdict
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np

from compact import q24
from pointer_fit import design, estimate, key, moments
from prefix import HERE, require
from retail_pointer import behavior, contexts, episodes, reference, split
from rotate import FILES, schedule, train
from rotate_eval import PIN

LABELS = ("claude", "gpt", "mini", "o4")
SOURCE = (*FILES, "rotate_lock.json", "rotate_eval.py", "TEACHERS_PLAN.md", "teachers_fit.py")


def demonstrations(tau, orders, owners, excluded):
    counts = Counter()
    out = defaultdict(list)
    for i in range(4):
        if i == excluded:
            continue
        for e in episodes(tau, i):
            k = e["task_id"]
            if k not in owners or e["reward_info"]["reward"] != 1:
                continue
            u, later = owners[k], behavior(e, orders)
            for c in contexts(e, orders):
                require(orders[c.order]["user_id"] == u, "owner")
                y = tuple(int(t in later[c.order]) for t in c.products)
                if 0 < sum(y) < len(y):
                    out[u].append((c,y))
                    counts[LABELS[i]] += 1
    require(set(counts) == set(LABELS)-{LABELS[excluded]}, "excluded teacher")
    return out, counts


def fit_one(fold, active, data):
    tables = []
    for u in active:
        rows = [(0,c.x,np.asarray(y,dtype=np.uint8)) for c,y in data[u]]
        tables.append(moments(*design(rows, True)))
    heads = np.stack([q24(estimate(s)).ravel() for s in tables])
    pooled = q24(estimate(sum(tables))).ravel()
    missing = sum(not data[u] for u in active)
    checks = train(schedule(fold), active, data, heads)
    info = dict(missing=missing, digest=key(heads), pool=key(pooled),
                size=checks["size"], work=checks["work"], combined=checks["combined"],
                coverage=checks["judge_coverage"])
    return info, heads, pooled


def main(tau, retail, dest):
    raw = (HERE/"rotate_lock.json").read_bytes()
    require(sha256(raw).hexdigest() == PIN, "prior")
    old = json.loads(raw)
    orders, _, owners, _ = reference(retail)
    dest.mkdir(exist_ok=False)
    results = {}
    for i, name in enumerate(LABELS):
        data, counts = demonstrations(tau, orders, owners, i)
        rows = []
        for fold in range(6):
            active, held = split(owners,fold)
            require(not set(active).intersection(held), "account isolation")
            row, heads, pool = fit_one(fold,active,data)
            np.savez(dest/f"{name}{fold}.npz", heads=heads, pool=pool)
            if name == "o4":
                expected = old["folds"][fold]
                for k in ("digest", "size", "work", "combined"):
                    require(row[k] == expected[k], "training parity")
            rows.append(row)
        results[name] = dict(folds=rows, counts=counts)
    out = dict(source={k:sha256((HERE/k).read_bytes()).hexdigest() for k in SOURCE}, fit=results)
    print(json.dumps(out, sort_keys=True, separators=(",", ":")))


if __name__ == "__main__":
    main(*(Path(v) for v in sys.argv[1:]))
