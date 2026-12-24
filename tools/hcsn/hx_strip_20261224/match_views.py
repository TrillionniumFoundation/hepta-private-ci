"""Reproduce predictions exactly before measuring set-level identifiability."""

import argparse
from functools import lru_cache
import itertools
import json
from pathlib import Path
import numpy as np
import torch
from script_view import create, Position, fit, digest, calibration, warmup, TASKS


@lru_cache(2)
def enumeration(n):
    choices = np.array(list(itertools.permutations(range(n))))
    order = np.eye(n)[choices]
    hits = order.diagonal(axis1=1, axis2=2).mean(1)
    for_trial = np.stack([(choices == (np.arange(n) + k) % n).mean(1) for k in range(n)], 1)
    np.testing.assert_allclose(for_trial.mean(1), 1 / n)
    return order.reshape(-1, n * n), hits


def match(x):
    n = x.shape[1]
    order, hits = enumeration(n)
    total = x.reshape(len(x), n * n) @ order.T
    labels = total >= total.max(1, keepdims=True) - 1e-10 * np.maximum(
        1, np.abs(total).max(1, keepdims=True)
    )
    mass = labels / labels.sum(1, keepdims=True)
    return labels, mass @ hits, mass[:, 0]


def row(x):
    selected = x == x.max(2, keepdims=True)
    return (selected.diagonal(axis1=1, axis2=2) / selected.sum(2)).mean(1)


def group_metrics(delta, base, target, c, n):
    d, b, y = (v.reshape(-1, n, v.shape[-2] * v.shape[-1]).numpy() for v in (delta, base, target))
    assert np.array_equal(b, np.broadcast_to(b[:, :1], b.shape))
    p = b + c * d

    def dot(u, v):
        return (u @ v.transpose(0, 2, 1)) / u.shape[-1]

    def centered(a):
        return a - a.mean(1, keepdims=True)

    def unit(a):
        r = np.linalg.norm(a, axis=-1, keepdims=True)
        return np.divide(a, r, out=np.zeros_like(a), where=r > 0)

    score = dot(p, y)
    mse = np.square(p[:, :, None] - y[:, None]).mean(3)
    np.testing.assert_allclose(
        mse,
        np.square(p).mean(2)[:, :, None] + np.square(y).mean(2)[:, None] - 2 * score,
        atol=1e-12,
    )
    proper = mse.diagonal(axis1=1, axis2=2).mean(1)
    wrong = (mse.sum((1, 2)) / n - proper) / (n - 1)
    pc, yc = centered(p), centered(y)
    middle = dot(pc, yc)
    np.testing.assert_allclose(
        wrong - proper, 2 * middle.trace(axis1=1, axis2=2) / (n - 1), atol=1e-11, rtol=1e-9
    )
    choices, correct, exact = match(-mse)
    for other in (score, middle):
        assert np.array_equal(choices, match(other)[0])
    if c > 0:
        assert np.array_equal(choices, match(dot(d, y))[0])
    else:
        assert choices.all()
    nearest = mse.argmin(2)
    repeated = (np.diff(np.sort(nearest, axis=1), axis=1) == 0).any(1)
    return np.column_stack(
        (
            row(-mse),
            row(middle),
            row(dot(unit(pc), unit(yc))),
            correct,
            exact,
            choices.sum(1) > 1,
            repeated,
            wrong - proper,
        )
    )


@torch.no_grad()
def assess(model, sets, row0):
    delta = [torch.cat([model(v) for v in x.split(192)]).double() for x, *_ in sets]
    if [digest(v) for v in delta] != row0["predictions"]:
        raise ValueError("prediction drift")
    _, y, b, _, _ = sets[0]
    c, metadata = calibration(delta[0], y - b)
    assert c == row0["scale"] and metadata == row0["validation"]
    results = []
    for p, (_, y, b, u, n), ref in zip(delta[1:], sets[1:], row0["scores"], strict=True):
        people = u[::n]
        assert (u.reshape(-1, n) == people[:, None]).all()
        m = group_metrics(p, b, y, c, n)
        actors = np.stack([m[(people == who).numpy()].mean(0) for who in people.unique()])
        expected = np.asarray(ref[1])
        np.testing.assert_allclose(actors[:, 0], expected[:, 2], atol=1e-12)
        np.testing.assert_allclose(actors[:, 7], expected[:, 3] - expected[:, 0], atol=1e-12)
        assert actors.shape == (27, 8)
        results.append(actors.tolist())
    return results


def run(task, folder):
    torch.set_num_threads(1)
    torch.backends.mha.set_fastpath_enabled(False)
    x, y, sets, info = create(task)
    old = json.loads(Path(f"script_{task}.json").read_bytes())
    assert all(old[k] == v for k, v in info.items())
    warmup(x, y)
    rows = []
    for v in old["rows"]:
        k, seed = v["method"], v["seed"]
        net = Position(x, y) if k == "position" else fit(k, x, y, seed)[0]
        scores = assess(net, sets, v)
        rows.append(dict(method=k, seed=seed, predictions=v["predictions"], scores=scores))
        print(task, k, seed, flush=True)
    with (folder / f"match_{task}.json").open("x") as f:
        print(json.dumps(rows, separators=(",", ":"), allow_nan=False), file=f)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("task", choices=TASKS)
    p.add_argument("out", type=Path)
    a = p.parse_args()
    run(a.task, a.out)
