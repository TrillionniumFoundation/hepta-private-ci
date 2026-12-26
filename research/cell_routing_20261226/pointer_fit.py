"""Train fixed teacher heads with group-wise exclusion and additive pairwise edits."""
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np

from compact import D, RIDGE, q24
from optimizers import adam_steps, loss_grad
from prefix import HERE, require
from retail_pointer import DB, GOALS, SIZES, reference, split, train_data


def design(rows, paired):
    features = []
    targets = []
    for _, x, y in rows:
        require(x.dtype == np.uint8 and x.shape == (len(y), D) and x.max() == 1 and
                x[:, -1].min() == 1 and set(y.tolist()) == {0, 1}, "training sample")
        if paired:
            a = x[y == 1].astype(np.int64)
            b = x[y == 0].astype(np.int64)
            delta = (a[:, None, :]-b[None, :, :]).reshape(-1, D)
            features.append(delta)
            targets.append(np.ones(len(delta)))
        else:
            features.append(x)
            targets.append(y)
    if not features:
        return np.zeros((0, D)), np.zeros((0, 1))
    z = np.vstack(features).astype(float)
    t = np.concatenate(targets).astype(float)[:, None]
    return z, t


def moments(x, y):
    return np.column_stack([x.T@x, x.T@y]).astype(np.int64)


def estimate(total):
    return np.linalg.solve(total[:, :D]+RIDGE*np.eye(D), total[:, D:])


def panel(active, by_owner):
    rows = [row for owner in active for row in by_owner[owner]]
    x, y = design(rows, False)
    direct = estimate(moments(x, y))
    models = {"direct": q24(direct)}
    report = dict(labels=len(rows), candidates=len(x), teacher_counts=[], curve=[])
    for t in range(3):
        tx, ty = design([r for r in rows if r[0] == t], False)
        report["teacher_counts"].append(len(tx))
        models["teacher"+str(t)] = q24(estimate(moments(tx, ty)))
    rng = np.random.default_rng(528)
    start = [direct.copy(), rng.normal(0, .1, (D, 64)), np.zeros((64, 1))]
    for step, params in adam_steps(start, lambda p: loss_grad(x, y, p)[1]):
        if step == 128:
            for k, a in enumerate(params):
                models["bp"+str(k)] = q24(a)
    total = np.zeros((D, D+1), dtype=np.int64)
    observed = []
    for n, owner in enumerate(active, 1):
        local = by_owner[owner]
        observed.extend(local)
        total += moments(*design(local, True))
        if n in SIZES:
            px, py = design(observed, True)
            require(np.array_equal(total, moments(px, py)), "pooled pair equations")
            models["rank"+str(n)] = q24(estimate(total))
            require(total[D-1].tolist() == [0]*(D+1), "constant cancels")
            report["curve"].append([n, len(observed), len(px)])
    return models, report


def key(a):
    require(a.dtype == np.dtype("<i8"), "Q24 layout")
    return sha256(str(a.shape).encode()+a.tobytes()).hexdigest()


def main(tau, retail, output):
    orders, _, owners, _ = reference(retail)
    data = train_data(tau, orders, owners)
    output.mkdir(exist_ok=False)
    files = ("POINTER_PLAN.md", "retail_pointer.py", "pointer_fit.py", "compact.py",
             "prefix.py", "optimizers.py", "sources.json")
    r = dict(catalog=DB, reference=GOALS, labels=sum(map(len, data.values())),
             owners=len(data), folds=[],
             source={name: sha256((HERE/name).read_bytes()).hexdigest() for name in files})
    held = set()
    for fold in range(6):
        active, removed = split(owners, fold)
        require(held.isdisjoint(removed), "owner repeated")
        held.update(removed)
        m, counts = panel(active, data)
        np.savez(output/f"fold{fold}.npz", **m)
        counts["models"] = {k: key(v) for k, v in m.items()}
        r["folds"].append(counts)
    require(held == set(owners.values()), "owner coverage")
    print(json.dumps(r, sort_keys=True, indent=2))


if __name__ == "__main__":
    main(*(Path(x) for x in sys.argv[1:]))
