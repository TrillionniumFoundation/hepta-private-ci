"""No-BP speaker registration. Support rows are removed before evaluating any query."""

import hashlib
import json
import sys
import time
from pathlib import Path

import torch
from torch.nn import functional as F

from acoustic_cv import encode
from acoustic_model import ARMS, fit, hit, laplacian, project, transform, zscore
from hear_search import load

SEEDS = [151, 257, 353]
SHOTS = [1, 3, 5]
now = time.perf_counter
MODES = ["frozen", "offset", "centroid", "edit", "quadratic", "batch", "enrolled_graph"]


def partitions(y, seed):
    gen = torch.Generator().manual_seed(seed)
    by_class = []
    for label in range(20):
        ix = torch.where(y == label)[0]
        if len(ix) < 6:
            raise ValueError("insufficient support")
        by_class.append(ix[torch.randperm(len(ix), generator=gen)])
    for k in SHOTS:
        support = torch.cat([perm[:k] for perm in by_class])
        q = torch.ones(len(y), dtype=torch.bool)
        q[support] = False
        if len(y) != int(q.sum()) + 20 * k or not bool(
            (y[support].bincount() == k).all()
        ):
            raise ValueError("overlap")
        yield k, support, torch.where(q)[0]


def fit_local(z, c, base):
    """Return independent-sentence heads, and dual factors for a numerical check."""
    center = z.mean(0)
    s = F.normalize(z - center)
    y = F.one_hot(c, 20).float()
    centroids = F.normalize(y.T @ s).T
    t = now()
    gram = s @ s.T
    target = y - s @ base
    reg = 0.25 * torch.eye(len(s))
    dual = torch.linalg.solve(gram + reg, target)
    updated = base + s.T @ dual
    seconds = now() - t
    t = now()
    beta = torch.linalg.solve(((gram + 1) / 2).square() + reg, target)
    poly = now() - t
    return center, s, centroids, updated, dual, beta, seconds, poly


def evaluate(z, t, base, support, query):
    start = now()
    m, s, h, w, dual, beta, sec, poly = fit_local(z[support], t[support], base)
    total = now() - start
    x = F.normalize(z[query] - m)
    old = x @ base
    sim = x @ s.T
    reg = old + sim @ dual
    pred = x @ w
    gap = float((pred - reg).abs().max())
    if gap >= 2e-5:
        raise ArithmeticError(gap)
    out = [old, x @ h, pred, old + ((1 + sim) / 2).square() @ beta]
    return [hit(p, t[query]) for p in out], dict(
        all_heads=total,
        linear=sec,
        extra_poly=poly,
        dual=gap,
        changed=int((pred.argmax(1) != reg.argmax(1)).sum()),
    )


@torch.no_grad()
def panel(train, held, person):
    x, y = train
    v, t = held
    info = {"speaker": person, "n": len(v), "methods": {}, "records": []}
    start = now()
    p = project(x, y)
    info["project"] = now() - start
    whole = []
    new = []
    independent = []
    for k in ARMS:
        (m, w), elapsed = fit(x, y, k, p)
        start = now()
        z = transform(v, k, p)
        scores = F.normalize(z - m) @ w
        inference = now() - start
        new.append((z, w))
        independent.append(scores)
        whole.append(zscore(F.normalize(z - z.mean(0)) @ w))
        info["methods"][k] = dict(
            fit=elapsed, inference=inference, correct=hit(scores, t), width=len(m)
        )
    start = now()
    raw = torch.cat(whole, 1)
    mat = torch.eye(len(v)) + 4 * laplacian(v.flatten(1), 8)
    plain = torch.cholesky_solve(raw, torch.linalg.cholesky(mat)).split(20, 1)
    info["unlabelled_seconds"] = now() - start
    for k, u in zip(ARMS, plain, strict=True):
        info["methods"][k]["batch"] = hit(u, t)
    for seed in SEEDS:
        for shots, s, q in partitions(t, seed):
            row = {
                "seed": seed,
                "shots": shots,
                "n": len(q),
                "support": hashlib.sha256(s.numpy().tobytes()).hexdigest(),
                "hits": {},
                "diagnostics": {},
            }
            start = now()
            system = mat.clone()
            system[s, s] += 32
            rhs = raw.clone()
            rhs[s] += 32 * (20 * F.one_hot(t[s], 20).float() - 1).repeat(1, len(ARMS))
            anchored = torch.cholesky_solve(rhs, torch.linalg.cholesky(system)).split(
                20, 1
            )
            row["graph_seconds"] = now() - start
            for k, (z, w), a, b, d in zip(
                ARMS, new, independent, plain, anchored, strict=True
            ):
                metrics, diag = evaluate(z, t, w, s, q)
                row["hits"][k] = [
                    hit(a[q], t[q]),
                    *metrics,
                    hit(b[q], t[q]),
                    hit(d[q], t[q]),
                ]
                row["diagnostics"][k] = diag
            info["records"].append(row)
    return info


def run(path, official):
    torch.set_num_threads(1)
    lock = json.loads(Path("acoustic_fold.json").read_text())
    for k in ARMS:
        if lock[k] != f"scaled_{k}_k8_reg4":
            raise ValueError("graph")
    (x, y, s), test = load(path, official)
    start = now()
    fit_data = encode(x[s != 11], "roll"), y[s != 11]
    prep = now() - start
    panels = []
    if official:
        v, t, h = test
        if len(t) != 2264 or int(((h == 4) | (h == 5)).sum()) != 1840:
            raise ValueError("test")
        tasks = [(i, v[h == i], t[h == i]) for i in (4, 5)]
    else:
        if test is not None:
            raise ValueError("test")
        tasks = [(11, x[s == 11], y[s == 11])]
    for i, v, t in tasks:
        start = now()
        target = encode(v, "roll"), t
        cost = now() - start
        row = panel(fit_data, target, i)
        row["prep"] = cost
        panels.append(row)
        print(i, row["n"], row["methods"]["hybrid"], flush=True)
        for k in SHOTS:
            subset = [r for r in row["records"] if r["shots"] == k]
            for name in ARMS:
                print(
                    name,
                    k,
                    *[
                        round(sum(col) / 3 / subset[0]["n"] * 100, 2)
                        for col in zip(*(r["hits"][name] for r in subset), strict=True)
                    ],
                    flush=True,
                )
    return {
        "official": official,
        "train_prep": prep,
        "modes": MODES,
        "speakers": panels,
    }


if __name__ == "__main__":
    if len(sys.argv) != 3 or sys.argv[2] not in ["development", "official"]:
        raise ValueError("phase")
    label = sys.argv[2]
    result = run(sys.argv[1], label == "official")
    Path(f"enroll_{label}.json").write_text(
        json.dumps(result, separators=(",", ":"), allow_nan=False) + "\n"
    )
