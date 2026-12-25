"""Fit 65 input scales by exact local sensitivities and select on a separate panel."""

import argparse
import json
from pathlib import Path
from time import process_time
import numpy as np
from scipy.special import softmax
import restart_jet as jet
from restart_compile import data, m
from restart_decouple import g as online

SCALES = (0.01, 0.025, 0.05)
RIDGE = (0.01, 0.1, 1.0)


def loss(p, y):
    return m.bit(p[np.arange(y.size), y.ravel()])


def select(plan, y, directions, current):
    estimates = []
    seen = []
    for name, direction in directions.items():
        unit = direction / max(float(abs(direction).max()), 1.0e-30)
        for step in ((0.0,) if name == "fixed" else SCALES):
            theta = unit * step
            q = plan.predict(theta, current)
            estimates.append([name, step, loss(q, y)])
            seen.append(theta)
    i = int(np.argmin([z[-1] for z in estimates]))
    theta = seen[i]
    slope = plan.scan(current=current)
    pred = (plan.slots != plan.cells) + slope * np.r_[plan.shift(theta), 0][plan.slots]
    exact = plan.scan(theta, current)
    pred = plan.scores(pred)
    actual = plan.scores(exact)
    return theta, dict(
        theta=theta.tolist(),
        trials=estimates,
        pick=i,
        linear_loss=loss(softmax(pred, axis=1), y),
        true_loss=estimates[i][2],
        linear_max=float(abs(pred - actual).max()),
        linear_rms=float(np.mean((pred - actual) ** 2) ** 0.5),
    )


def fit(plan, labels, selection, y, current, kind):
    start = process_time()
    info = {}
    directions = {"fixed": np.zeros(65)}
    if kind == "uniform":
        directions.update(smaller=-np.ones(65), larger=np.ones(65))
    elif kind != "fixed":
        gradient, F = plan.information(labels, current)
        assert abs(F - F.T).max() < 1.0e-10
        eigen = np.linalg.eigvalsh(F)
        diag = float(np.mean(np.diag(F)))
        assert eigen[0] > -1e-11 and diag > 0
        directions["gradient"] = -gradient
        errs = []
        for reg in RIDGE:
            H = F + np.eye(65) * reg * diag
            direction = -np.linalg.solve(H, gradient)
            errs.append(float(abs(H @ direction + gradient).max()))
            directions[f"fisher{reg}"] = direction
        info = dict(
            grad=gradient.tolist(),
            diagonal=diag,
            high=float(eigen[-1]),
            low=float(eigen[0]),
            residual=max(errs),
            size=labels.size,
        )
    elapsed = process_time() - start
    theta, doc = select(selection, y, directions, current)
    doc.update(method=kind, current=current, fit=elapsed, seconds=process_time() - start, info=info)
    return theta, doc


def trial(net, parts, current):
    train = m.cut(parts[0], 256)
    valid = data.split(parts[1], 256)
    mid = len(valid[0]) // 2

    def create(x):
        return jet.Plan(net, x)

    start = process_time()
    first = create(valid[0][:mid])
    selection = create(valid[0][mid:])
    original = create(train[0])
    clock = process_time() - start
    planned = []
    for key, plan, y in (
        ("fixed", None, None),
        ("uniform", None, None),
        ("train", original, train[1]),
        ("fresh", first, valid[1][:mid]),
    ):
        theta, trace = fit(plan, y, selection, valid[1][mid:], current, key)
        print(key, current, trace["trials"][trace["pick"]], trace["seconds"], flush=True)
        planned.append((theta, trace))
    del first, selection, original
    x, y = data.split(parts[1], 1024)
    test, labels = data.split(parts[2], 1024)
    v = create(x.reshape(-1, 256))
    z = create(test.reshape(-1, 256))
    nc, nt = m.read_stats(m.counts(x, 65)[0], y)
    c, _ = m.counts(test, 65)
    n = c.sum(-1, dtype=np.int64)
    rows = []
    for theta, record in planned:
        start = process_time()
        p = v.predict(theta, current)
        scores = online.experts(p[np.arange(y.size), y.ravel()], nc, nt)
        curve = [m.bit(b) for b in scores]
        d = online.GRID[np.argmin(curve)]
        tuning = process_time() - start
        start = process_time()
        q = z.predict(theta, current)
        query = process_time() - start
        b = online.predict(test, q, c, n, [d] * 8)
        write = process_time() - start - query
        record.update(
            choice=d,
            curve=curve,
            tune=tuning,
            query=query,
            apply=write,
            base=data.evaluate(q, labels),
            online=data.evaluate(b, labels),
        )
        print(
            "held",
            current,
            record["method"],
            record["base"]["bits"],
            d,
            record["online"]["bits"],
            flush=True,
        )
        rows.append(record)
    return dict(current=current, prepare=clock, rows=rows)


def run(root):
    jet.native()
    net = jet.base.load()
    vocab, parts = m.load(root, "tiny")
    assert vocab == jet.base.VOCAB
    return dict(model=jet.base.HASH, conditions=[trial(net, parts, b) for b in (True, False)])


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("root")
    args = a.parse_args()
    Path("restart_jet_fit.json").write_text(
        json.dumps(run(args.root), allow_nan=False, separators=(",", ":")) + "\n"
    )
