"""Evaluate policies on held-out paired requests, under equal sensor inventory."""
from pathlib import Path
import hashlib
import json
import sys
import time

import numpy as np
from planner import plan, execute, fit, MASK, BITS, buckets


def load(folder):
    samples = []
    for k in range(3):
        with np.load(folder / f"{k}.npz", allow_pickle=False) as d:
            assert str(d["checkpoint"]) == "e75e6748a4415e916df5e791db0716f0255b5967c3c612885b45c2f804bd84ae"
            samples.append((d["s"], d["y"]))
    return samples


def bootstrap(y, x, ids):
    diff = np.log(y.mean()/x.mean())/3
    estimates = np.log(y[ids].mean(1)/x[ids].mean(1))/3
    return [float(diff), *np.quantile(estimates, [.025, .975]).tolist()]


def selected(low, high, masks):
    pick = MASK[masks]
    return np.where(np.stack((pick, ~pick), 1), high, low)


def risk(err):
    return np.exp(3*(.45 * err.any(-1) + .55 * err.mean(-1)))


def evaluate(model, x, y):
    n = len(y)//2
    draft, fine = [v.reshape(n, 2, 4, 4) for v in (x[:, 0], x[:, 1])]
    truth = y.reshape(n, 2, 4)
    low, high = draft.argmax(-1) != truth, fine.argmax(-1) != truth
    def observe(rows, job, channel):
        return fine[rows, job, channel]
    full = plan(model, draft)
    balanced = plan(model, draft, balanced=True)
    rn = plan(model, draft, eta=0.)
    masks = {"fixed":np.full(n, 3), "balanced":balanced["static"], "static":full["static"]}
    for kind in ("dynamic", "reallocate"):
        masks[kind] = execute(model, full[kind], observe)[0]
    masks["balanced_dynamic"] = execute(model, balanced["dynamic"], observe)[0]
    masks["risk_neutral"] = execute(model, rn["dynamic"], observe)[0]
    counter = np.array([risk(selected(low, high, np.full(n, m))).mean(1) for m in range(1, 15)])
    totals, rows = {}, {}
    for key, m in masks.items():
        err = selected(low, high, m)
        totals[key] = risk(err).mean(1)
        np.testing.assert_allclose(totals[key], counter[m-1, np.arange(n)])
        rows[key] = dict(ce=float(np.log(totals[key].mean())/3),
                         exact=int((~err.any(-1)).sum()),
                         per_head=(~err).sum((0, 1)).tolist(),
                         changed_vs_static=int((m != masks["static"]).sum()),
                         split_counts=np.bincount(MASK[m].sum(1), minlength=4).tolist(),
                         sha256=hashlib.sha256(m.astype("u1").tobytes()).hexdigest())
    pairs = [("dynamic", "static"), ("dynamic", "reallocate"), ("dynamic", "risk_neutral"),
             ("static", "balanced"), ("balanced_dynamic", "balanced"),
             ("dynamic", "balanced_dynamic"), ("dynamic", "fixed")]
    rng = np.random.default_rng(622402)
    ids = rng.integers(n, size=(4999, n), dtype=np.int32)
    comparisons = {a+"-"+b:bootstrap(totals[a], totals[b], ids) for a, b in pairs}
    return dict(pairs=n, methods=rows, differences=comparisons,
                lower_bound_with_labels=float(np.log(counter.min(0).mean())/3),
                model_ce={k:float(np.log(full[k].mean())/3) for k in ("price", "dynamic_price")},
                changed_first=int((full["dynamic"][0] != full["reallocate"][0]).sum()))


def experiment(samples):
    model = fit(*samples[0])
    return {name:evaluate(model, *batch) for name, batch in zip(("normal", "stress"), samples[1:], strict=True)}


if __name__ == "__main__":
    samples = load(Path(sys.argv[1]))
    print(json.dumps(experiment(samples), indent=2, allow_nan=False))
