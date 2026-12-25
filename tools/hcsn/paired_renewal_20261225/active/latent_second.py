"""New directions. Identical prior, initial direction, validation and test scoring."""

from pathlib import Path
import json, random
from time import perf_counter as now, process_time
import numpy as np
from scipy.optimize import minimize
import torch
from curvature import details, step
from latent_fit import fit
from latent import DIM, sample, initial, metrics, objective

OPTIONS = ["suffix", "probit", "newton", "lbfgs", "bp"]


def refit(tr, val, kind, limit=24):
    if kind in ("suffix", "bp"):
        return fit(tr, val, kind, limit)
    start = now()
    cpu = process_time()
    hist = []
    progress = []
    calls = 0
    w = initial(tr)

    def record(v):
        loss = objective(tr, v)
        nll, correct = metrics(val, v)
        if hist and loss > hist[-1][0] + 1.0e-6:
            raise ArithmeticError("nonmonotone")
        hist.append([loss, nll, correct, now() - start])

    record(w)
    if kind == "lbfgs":

        def fun(v):
            nonlocal calls
            calls += 1
            return details(tr, v, kind)

        answer = minimize(
            fun,
            w,
            method="L-BFGS-B",
            jac=True,
            callback=record,
            options=dict(maxiter=limit, gtol=1.0e-10, ftol=1.0e-13, maxcor=20),
        )
        if not np.isfinite(answer.fun) or answer.status not in (0, 1):
            raise ArithmeticError(answer.message)
        w = answer.x
    else:
        for _ in range(limit):
            old = w
            w, r = step(tr, w, kind)
            record(w)
            progress.append([r["backtracks"], float(r["damping"])])
            if np.linalg.norm(w - old) < 1.0e-9 * (1 + np.linalg.norm(w)):
                break
    return w, dict(
        method=kind,
        hist=hist,
        process=process_time() - cpu,
        wall=now() - start,
        calls=calls,
        progress=progress,
    )


def run():
    torch.set_num_threads(1)
    g = np.random.default_rng(1911971)
    w = g.normal(size=DIM)
    w /= np.linalg.norm(w)
    a = sample(g, 64, 12, w)
    b = sample(g, 128, 12, w)
    for method in OPTIONS:
        refit(a, b, method, 2)
    for seed in range(18000, 18024):
        g = np.random.default_rng(seed)
        teacher = g.normal(size=DIM)
        teacher /= np.linalg.norm(teacher)
        X = sample(g, 1024, 12, teacher)
        valid = sample(g, 1024, 12, teacher)
        test = sample(g, 2048, 12, teacher)
        for n in [256, 1024]:
            subset = tuple(v[:n] for v in X)
            rows = []
            order = OPTIONS.copy()
            random.Random(1711 + seed + n).shuffle(order)
            for kind in order:
                weight, r = refit(subset, valid, kind)
                stats = metrics(test, weight)
                if not np.isclose(
                    r["hist"][-1][0], objective(subset, weight), atol=1e-7, rtol=1e-8
                ):
                    raise ArithmeticError("final iterate")
                rows.append(
                    dict(
                        **r,
                        test=stats,
                        cosine=float(weight @ teacher / np.linalg.norm(weight)),
                        vector=weight.tolist(),
                    )
                )
            rec = dict(n=n, seed=seed, oracle=metrics(test, teacher), records=rows)
            if (seed - 18000) % 4 == 0 and n == 256:
                panel = []
            panel.append(rec)
            Path(f"new_{(seed - 18000) // 4}.json").write_text(
                json.dumps(panel, allow_nan=False, separators=(",", ":")) + "\n"
            )
            print(
                seed,
                n,
                *[
                    (r["method"], round(r["test"][0], 4), round(r["wall"], 3))
                    for r in rows
                ],
                flush=True,
            )


if __name__ == "__main__":
    run()
