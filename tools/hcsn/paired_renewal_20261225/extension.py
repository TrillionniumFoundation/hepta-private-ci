"""Fixed follow-up, with decision-for-decision replay before access to new scores."""

import hashlib
import json
from pathlib import Path
import random
import sys
import time

import numpy as np
import torch
import torch.nn.functional as F

from av import VIEWS, build_av, prepare
from bench import SEEDS, fit
from summarize import intervals

ARMS = [
    "hx_write",
    "hx_bp",
    "flat_write",
    "sigmoid_write",
    "lif",
    "attention",
    "linear",
    "rbf",
]


def new_data(original, follow, manifest):
    meta = json.loads(Path(manifest).read_text())
    if (
        meta["inputs"] != 526
        or meta["verified_files"] != 528
        or meta["commit"] != "1658cd342dff90010aa843eaeebd53610a08b1dc"
    ):
        raise ValueError("unexpected follow-up metadata")
    with (
        np.load(original, allow_pickle=False) as a,
        np.load(follow, allow_pickle=False) as b,
    ):
        for name in [*VIEWS, "target", "group", "actor", "length"]:
            if hashlib.sha256(b[name].tobytes()).hexdigest() != meta["digests"][name]:
                raise ValueError(name)
        if set(a["actor"]) & set(b["actor"]) or len(set(b["actor"])) != 11:
            raise ValueError("actor overlap")
        target, actor, grp = b["target"], b["actor"], b["group"]
        if np.bincount(grp).tolist() != [0, 0, 396, 130]:
            raise ValueError("wrong counts")
        features = []
        for name, width in VIEWS.items():
            raw = a[name][a["group"] == 0].astype("float64")
            sd = raw.std((0, 1))
            centered = b[name].astype("float64") - raw.mean((0, 1))
            z = np.divide(centered, sd, out=np.zeros_like(centered), where=sd > 1e-5)
            features.append(z.clip(-5, 5) * np.sqrt(34 / width))
        x = torch.from_numpy(np.concatenate(features, -1)).float()
        return x, target, actor, grp, meta


@torch.no_grad()
def rbf(train, valid):
    start = time.perf_counter()
    x = train[0].flatten(1).double()
    center = x.mean(0)
    scale = (x - center).square().sum(1).mean().sqrt()
    base = (x - center) / scale

    def gram(t):
        return (
            -0.5 * torch.cdist((t.flatten(1).double() - center) / scale, base).square()
        ).exp()

    K = gram(train[0])
    V = gram(valid[0])
    y = F.one_hot(train[1], 6).double()
    mu = y.mean(0)
    eye = torch.eye(len(y), dtype=y.dtype)
    best, weights = -1, None
    for penalty in [0.001, 0.01, 0.1, 1.0]:
        coeff = torch.cholesky_solve(y - mu, torch.linalg.cholesky(K + penalty * eye))
        acc = float(((V @ coeff + mu).argmax(1) == valid[1]).float().mean())
        if acc > best:
            best, weights = acc, coeff
    return lambda t: gram(t) @ weights + mu, time.perf_counter() - start


def get_model(arm, seed, train, valid, epochs=24):
    if arm == "rbf":
        return rbf(train, valid)
    net = build_av(arm, seed)
    result = fit(net, arm, train, valid, seed, epochs)
    return net.eval(), result["seconds"]


@torch.no_grad()
def predict(model, batch):
    logits = model(batch)
    if not torch.isfinite(logits).all():
        raise ArithmeticError("predictions")
    return logits.argmax(1).numpy()


def run(base, metadata, new, extra, out):
    torch.set_num_threads(1)
    (train, valid, known, novel), _, _, info = prepare(base, metadata)
    archive = json.loads(Path("av_results.json").read_text())
    if info != archive["inputs"]:
        raise ValueError("primary panel drift")
    before = {(r["arm"], r["seed"]): r for r in archive["records"]}
    x, y, actor, groups, meta = new_data(base, new, extra)
    people = sorted(set(actor))
    by_group = {
        k: [int(((actor == p) & (groups == j)).sum()) for p in people]
        for k, j in [("familiar", 2), ("novel", 3)]
    }
    if by_group["familiar"] != [36] * 11 or sum(by_group["novel"]) != 130:
        raise ValueError("actor counts")
    results = []
    for arm in ARMS:
        get_model(arm, 53, train, valid, 1)
    for seed in SEEDS[:3]:
        order = ARMS.copy()
        random.Random(seed).shuffle(order)
        for arm in order:
            model, seconds = get_model(arm, seed, train, valid)
            old = before.get((arm, seed))
            if old:
                for part, batch in [("familiar", known), ("transfer", novel)]:
                    if (
                        "".join(map(str, predict(model, batch[0])))
                        != old[part]["predictions"]
                    ):
                        raise ValueError(("old predictions changed", arm, seed))
            start = time.perf_counter()
            pred = predict(model, x)
            infer = time.perf_counter() - start
            rec = dict(
                arm=arm,
                seed=seed,
                seconds=seconds,
                infer=infer,
                predictions="".join(map(str, pred)),
                replayed=384 if old else 0,
            )
            for k, j in [("familiar", 2), ("novel", 3)]:
                rec[k] = [
                    int(((pred == y) & (actor == p) & (groups == j)).sum())
                    for p in people
                ]
            results.append(rec)
            print(arm, seed, sum(rec["familiar"]), sum(rec["novel"]), flush=True)

    summary = {}
    for arm in ARMS:
        rows = [r for r in results if r["arm"] == arm]
        summary[arm] = dict(
            seconds=float(np.median([r["seconds"] for r in rows])),
            inference=float(np.median([r["infer"] for r in rows])),
            observed130=float(np.mean([sum(r["novel"]) for r in rows]) / 130),
        )
    for part, n in [("familiar", 36), ("novel", 12)]:
        means = {
            a: np.mean([r[part] for r in results if r["arm"] == a], 0) / n for a in ARMS
        }
        for arm in ARMS:
            summary[arm][part] = dict(
                score=float(means[arm].mean()),
                write_minus=intervals(means["hx_write"], means[arm]),
            )
    Path(out).write_text(
        json.dumps(
            dict(metadata=meta, counts=by_group, records=results, summary=summary),
            separators=(",", ":"),
            allow_nan=False,
        )
        + "\n"
    )


if __name__ == "__main__":
    run(*sys.argv[1:])
