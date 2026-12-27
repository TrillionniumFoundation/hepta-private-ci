"""Fit support-aware allocations on observations from excluded actors and scripts."""
from concurrent.futures import ProcessPoolExecutor
import json
import os
from pathlib import Path

import numpy as np

from av_data import (counts, digest, distance, dump, experts, gram, identity,
                     load, weights)
from av_opt import Portfolio, cases
from resource_opt import require


def prefix(x):
    text = x[:, :4, :27]
    require(text.shape[1:] == (4, 27) and np.isin(text, [0., 1.]).all()
            and np.all(text.sum(2) == 1.), "characters")
    return text.argmax(2) @ (27**np.arange(4))


def unfamiliar(x, support):
    return ~np.isin(prefix(x), np.unique(prefix(support)))


def train_rows(root):
    people, x, y = load(root, 0)
    ref = json.loads(Path("av-prefix.json").read_bytes())
    with np.load(root / "prefix.npz", allow_pickle=False) as arr:
        import hashlib
        require(hashlib.sha256(arr["script"].tobytes()).hexdigest() == ref["digests"]["script"],
                "script labels")
        script = arr["script"][arr["group"] == 0]
    actors = list(dict.fromkeys(people.tolist()))
    require(len(actors) == 56 and len(set(script)) == 8, "design")
    for left in np.array_split(actors, 7):
        actor_out = np.isin(people, left)
        for code in sorted(set(script)):
            text_out = script == code
            hold = actor_out & text_out
            fit = ~actor_out & ~text_out
            require(len(set(people[fit])) == 48 and len(set(script[fit])) == 7 and hold.any()
                    and not set(people[fit]) & set(people[hold]) and
                    not set(script[fit]) & set(script[hold]), "exclusion")
            yield (np.flatnonzero(hold), people[fit], x[fit], y[fit], x[hold])


def predict(bundle):
    ids, train, x, y, obs = bundle
    return ids, experts(weights(train), x, y, obs), int(unfamiliar(obs, x).sum())


def source(root):
    lock = json.loads(Path("av-training.json").read_bytes())
    with np.load(root / "av-train.npz", allow_pickle=False) as f:
        original = dict(f)
    require(identity(original) == lock["train"], "baseline")
    folder = root / "novel"
    folder.mkdir(mode=0o700, exist_ok=True)
    _, _, y = load(root, 0)
    assembled = np.full((len(y), 3, 171), np.nan)
    total, new = 0, 0
    with ProcessPoolExecutor(max_workers=3) as pool:
        for ids, p, n in pool.map(predict, train_rows(root)):
            require(np.isnan(assembled[ids]).all(), "one prediction per row")
            assembled[ids] = p
            total += 1
            new += n
    require(total == 56 and np.isfinite(assembled).all(), "complete")
    q = gram(assembled, y) / np.array(lock["scale"])[None, :, None, None]
    z = distance(q[:, :, :2, :2])
    thresholds = np.quantile(z, [.25, .5, .75])
    data = dict(original, q=q, distance=np.searchsorted(thresholds, z))
    np.savez(folder / "script.npz", **data)
    np.save(folder / "thresholds.npy", thresholds, allow_pickle=False)
    return dict(training=identity(data), thresholds=digest(folder / "thresholds.npy"),
                fits=total, distinct_early=new, counts=counts(data))


def choices():
    for calibration in ("ordinary", "script"):
        for protection in ("open", "guard"):
            for name, spec in cases():
                yield calibration+"_"+protection+"_"+name, (calibration, protection, name, spec)


def task(data, spec, guarded):
    problem = Portfolio(data, *spec)
    if guarded:
        problem.upper[::4] = 0.
    return problem


def solve(item):
    root = Path(os.environ["AV_CACHE"])
    name, (calibration, protection, parent, spec) = item
    base = json.loads(Path("av-freeze.json").read_bytes())
    folder = root / "novel"
    path = root / "av-train.npz" if calibration == "ordinary" else folder / "script.npz"
    with np.load(path, allow_pickle=False) as obj:
        data = dict(obj)
    prob = task(data, spec, protection == "guard")
    old = calibration == "ordinary" and protection == "open"
    if old:
        dest = root / "tables" / (parent+".npy")
        r = base["policies"][parent]
        require(digest(dest) == r["table"], "parent table")
        x = np.load(dest, allow_pickle=False)
    else:
        r = prob.fit()
        x = np.array(r.pop("x"))
        dest = folder / (name+".npy")
        np.save(dest, x, allow_pickle=False)
    audit = prob.bound(x, r["tau"])
    require(abs(r["gap"]-audit["gap"]) < 1.e-10 and abs(r["value"]-audit["value"]) < 1.e-11
            and x.min() >= 0. and (x <= prob.upper).all() and (prob.A @ x-prob.B).max() < 1.e-11,
            "training check")
    _, _, q, _, _, net, spent = prob.value(x)
    return dict(**audit, table=digest(dest), status=r["status"], ce=prob.events.value(net, "fixed")[0],
                loss=(1.-prob.w @ q).tolist(), resource=1.+prob.w @ spent,
                input=identity(data), reused=old)


def training(root):
    src = source(root)
    a = json.loads(Path("av-training.json").read_bytes())
    z = json.loads(Path("av-freeze.json").read_bytes())
    require(z["inputs"] == digest("av-training.json") and
            all(digest(k) == v for k, v in z["locked"].items()), "base model")
    registry = dict(choices())
    with ProcessPoolExecutor(max_workers=3) as pool:
        rows = dict(zip(registry, pool.map(solve, registry.items()), strict=True))
    for name, r in rows.items():
        require(r["input"] == (src["training"] if name.startswith("script_") else a["train"]),
                "fixed input")
    return dict(parent=digest("av-freeze.json"), code=digest(__file__), design=digest("NOVEL.md"),
                inputs=src, policies=rows, worst_gap=max(r["gap"] for r in rows.values()))


if __name__ == "__main__":
    os.umask(0o077)
    result = training(Path(os.environ["AV_CACHE"]))
    dump(Path("novel-freeze.json"), result)
    print(len(result["policies"]), result["inputs"], result["worst_gap"])
