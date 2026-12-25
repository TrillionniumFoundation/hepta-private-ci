"""Fit the same end-label objective with latent-normal moments or L-BFGS BP."""

from pathlib import Path
from time import perf_counter as now, process_time
import random
import json
import sys
import numpy as np
import torch

from latent import (
    sample,
    initial,
    update,
    metrics,
    objective,
    torch_loss,
    METHODS,
    TAU,
    DIM,
)

SIZES = [64, 256, 1024]


def fit(train, valid, method, limit=24):
    start = now()
    cpu = process_time()
    w = initial(train)
    hist = []
    calls = 0

    def record():
        score = objective(train, w)
        loss, correct = metrics(valid, w)
        if not np.isfinite(score + loss):
            raise ArithmeticError("loss")
        if len(hist) and hist[-1][0] + 1e-6 < score:
            raise ArithmeticError((method, hist[-1], score))
        hist.append([score, loss, correct, now() - start])

    record()
    if method == "bp":
        data = tuple(map(torch.from_numpy, train))
        v = torch.tensor(w, dtype=torch.float64, requires_grad=True)
        opt = torch.optim.LBFGS(
            [v],
            max_iter=1,
            history_size=20,
            line_search_fn="strong_wolfe",
            tolerance_grad=1e-10,
            tolerance_change=1e-12,
        )

        def closure():
            nonlocal calls
            calls += 1
            opt.zero_grad(set_to_none=True)
            loss = torch_loss(data, v)
            loss.backward()
            return loss

    H = None
    if method == "full":
        a = train[0].reshape(-1, len(w))
        H = a.T @ a + TAU**2 * len(w) * np.eye(len(w))
    for step in range(0 if method == "moment" else limit):
        prev = w
        if method == "bp":
            opt.step(closure)
            w = v.detach().numpy().copy()
        else:
            w = update(train, w, method, H)
        record()
        if np.linalg.norm(w - prev) < 1.0e-9 * (1 + np.linalg.norm(w)):
            break
    return w, dict(
        method=method,
        hist=hist,
        process=process_time() - cpu,
        wall=now() - start,
        calls=calls,
    )


def run(file):
    torch.set_num_threads(1)
    results = []
    g = np.random.default_rng(781)
    w = g.normal(size=DIM)
    w /= np.linalg.norm(w)
    a = sample(g, 64, 12, w)
    b = sample(g, 128, 12, w)
    for method in METHODS:
        fit(a, b, method, 2)
    for seed in range(10):
        g = np.random.default_rng(7900 + seed)
        w0 = g.normal(size=DIM)
        w0 /= np.linalg.norm(w0)
        all_tr = sample(g, 1024, 12, w0)
        valid = sample(g, 1024, 12, w0)
        test = sample(g, 2048, 12, w0)
        long = sample(g, 1024, 64, w0)
        for n in SIZES:
            tr = tuple(a[:n] for a in all_tr)
            order = METHODS.copy()
            random.Random(19991 + seed + n).shuffle(order)
            row = dict(
                seed=seed,
                n=n,
                oracle=metrics(test, w0),
                oracle_long=metrics(long, w0) if n == 1024 else None,
                records=[],
            )
            for method in order:
                w, r = fit(tr, valid, method)
                r.update(
                    cosine=float(w @ w0 / np.linalg.norm(w)),
                    scale=float(np.linalg.norm(w)),
                    test=metrics(test, w),
                    vector=w.tolist(),
                )
                if n == 1024:
                    r.update(long=metrics(long, w))
                row["records"].append(r)
            results.append(row)
            file.write_text(
                json.dumps(results, separators=(",", ":"), allow_nan=False) + "\n"
            )
            print(
                seed,
                n,
                *[
                    (r["method"], round(r["test"][0], 4), round(r["wall"], 3))
                    for r in row["records"]
                ],
                flush=True,
            )


if __name__ == "__main__":
    run(Path(sys.argv[1]))
