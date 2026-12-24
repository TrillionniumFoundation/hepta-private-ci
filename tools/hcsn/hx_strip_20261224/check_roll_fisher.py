"""Test the exact score Hessian, transmitted parameters and validation-only selector."""

import argparse
from hashlib import sha256
from math import lgamma
import numpy as np
import torch

import roll_fisher as f
import roll_switch as sw
from roll_decision import partition


def check():
    rng = np.random.default_rng(9952)
    x = [rng.normal(size=(6, 6, 8, i)) for i in (3, 4)]
    features, scales = f.prepare(*x)
    z = f.design(*features)
    h, c = f.stats(z)
    a = torch.tensor(z)
    reg = 0.37
    y = torch.zeros(z.shape[-1], dtype=torch.double, requires_grad=True)

    def loss(w):
        s = a @ w
        return (partition(s) - s.diagonal(dim1=-2, dim2=-1).sum(-1)).mean() + reg * (w @ w) / 2

    m = h + reg * np.eye(len(h))
    np.testing.assert_allclose(torch.autograd.grad(loss(y), y)[0].numpy(), -c, atol=1e-12)
    np.testing.assert_allclose(torch.autograd.functional.hessian(loss, y).numpy(), m, atol=1e-12)
    for k in (0.0, 0.1, 1.0, 100.0):
        w = torch.tensor(rng.normal(size=len(y)) * k, requires_grad=True)
        v, g = f.fgrad(w.detach().numpy(), z, reg)
        np.testing.assert_allclose(loss(w).item(), v, atol=1e-11)
        np.testing.assert_allclose(torch.autograd.grad(loss(w), w)[0].numpy(), g, atol=1e-11)
        u = torch.autograd.functional.hessian(loss, w).numpy()
        assert np.linalg.eigvalsh(15 * m - u).min() > 0
    w, r = f.fit(z, h, c, reg, "write")
    assert abs(f.mm(z, w) - f.reapply(x, w.reshape(3, 4) / np.outer(*scales))).max() < 1e-11
    assert r["safe"] <= lgamma(7) - r["drop_bound"] + 1e-11
    print("score Hessian and objective pass", r["residual"], r["drop_bound"])
    # Independent row and column changes leave the covariance and full loss unchanged,
    # provided the target permutation changes too.
    l, k = rng.permutation(6), rng.permutation(6)
    zz = z[:, l][:, :, k]
    np.testing.assert_allclose(h, f.stats(zz)[0], atol=1e-12)
    old = f.mm(z, w)
    gold = np.broadcast_to(np.eye(6, dtype=bool), old.shape)
    assert (
        abs(sw.loss(old, gold, 1, "set") - sw.loss(f.mm(zz, w), gold[:, l][:, :, k], 1, "set"))
        < 1e-12
    )


def records(v, shape, has_matrix):
    for k in ("features", "design", "stats"):
        assert 0 <= v[k] < np.inf
    assert v["shape"] == shape
    for mode in f.METHODS:
        row = v[mode]
        losses = []
        total = 0.0
        ridge = None
        for m, cost in zip(f.RIDGE, row["costs"], strict=True):
            assert 0 < cost["fit"] < np.inf and 0 < cost["valid"] < np.inf
            total += cost["fit"] + cost["valid"]
            if ridge is None:
                ridge = cost["ridge"] / m
            assert ridge > 0 and abs(cost["ridge"] / m - ridge) <= ridge * 1e-12
            assert 0 <= cost["grad"] < np.inf and 0 <= cost["objective"] < np.inf
            if mode == "write":
                assert 0 <= cost["residual"] < 1e-9 and cost["steps"] == 1 and cost["calls"] == 0
                assert (
                    cost["drop_bound"] > 0
                    and cost["safe"] <= lgamma(7) - cost["drop_bound"] + 1e-10
                )
            else:
                assert (
                    cost["code"] in (0, 1)
                    and 0 < cost["steps"] <= 20
                    and cost["calls"] >= cost["steps"]
                )
                assert cost["objective"] <= lgamma(7) + 1e-10
            assert len(cost["loss"]) == len(f.MULT) and np.isfinite(cost["loss"]).all()
            losses.append(cost["loss"])
        assert abs(total - row["total"]) < 1e-8
        assert list(np.unravel_index(np.argmin(losses), np.shape(losses))) == row["option"]
        assert np.min(losses) == row["val"] and 0 <= row["nll"] < np.inf
        for name in ("wins", "fair", "ties"):
            x = np.array(row[name])
            assert x.shape == (2, 151) and 0 <= x.min() <= x.max() <= 6 + 1e-11
        assert (
            abs(np.array(row["fair"]) - np.array(row["wins"])) <= np.array(row["ties"]) + 1e-11
        ).all()
        assert ("sha" in row) == (mode == "write" and has_matrix)


def stats(values, a, g, mask):
    x = np.asarray(values).mean(0)
    t = x[mask]
    people = np.unique(a[mask])
    macro = np.mean([x[mask & (a == u)].mean() for u in people])
    return np.array([t.mean(), macro]) * 100 / 6


def inspect(replay=False):
    key = sw.read("roll_keys_5")
    mask = np.array(key["group"]) > 1
    g = np.array(key["group"])[mask]
    a = np.array(key["actor"])[mask]
    keep = ~((a == 1013) & (g == 3))
    assert keep.sum() == 150 and len(np.unique(a[keep & (g == 3)])) == 26
    valid = sw.read("roll_select")["options"]
    groups = {}
    rows = []
    for i in range(6):
        data = sw.read(f"roll_fisher_{i}")
        old = sw.read(f"roll_switch_{i}")
        assert set(data) == set(old) == set(valid[i])
        for name, v in data.items():
            records(v, {"raw": [36, 32], "attention": [16, 16]}.get(name, [24, 24]), i == 5)
            ref = old[name]["set"]
            prev = [ref[k]["assignment"] for k in sw.DIRECTIONS]
            groups.setdefault((name, "old"), []).append(
                [
                    min(valid[i][name]["set"]["loss"]),
                    0,
                    0,
                    *stats(prev, a, g, g == 2),
                    *stats(prev, a, g, g == 3),
                    *stats(prev, a, g, (g == 3) & keep),
                    *stats(prev, a, g, g > 1),
                ]
            )
            for method in f.METHODS:
                c = v[method]
                wins = c["wins"]
                times = (
                    v["design"]
                    + v["features"]
                    + c["total"]
                    + (v["stats"] if method == "write" else 0)
                )
                groups.setdefault((name, method), []).append(
                    [
                        c["val"],
                        c["nll"],
                        times,
                        *stats(wins, a, g, g == 2),
                        *stats(wins, a, g, g == 3),
                        *stats(wins, a, g, (g == 3) & keep),
                        *stats(wins, a, g, g > 1),
                    ]
                )
                rows.append(
                    (
                        c["val"],
                        i,
                        name,
                        method,
                        c["option"],
                        int(np.array(c["ties"]).sum()),
                        np.array(c["fair"]).mean() * 100 / 6,
                    )
                )
    print("validation, test NLL, seconds, group/actor pairs known/new/no repeat/all")
    for k, r in sorted(groups.items()):
        s = np.mean(r, axis=0)
        s[2] = np.median(np.asarray(r)[:, 2])
        print(*k, " ".join("%.5f" % v for v in s))
    print("best", min(rows), min(r for r in rows if r[1] == 5 and r[3] == "write"))
    doc = sw.read("roll_field")
    _, _, m, _, _, _, _ = min(r for r in rows if r[1] == 5 and r[3] == "write")
    r = sw.read("roll_fisher_5")[m]
    assert doc["name"] == m and doc["loss"] == r["write"]["val"] and doc["source"] == key["inputs"]
    assert sha256(np.array(doc["matrix"]).tobytes()).hexdigest() == r["write"]["sha"]
    assert len(doc["towers"]) == (0 if m == "raw" else 2)
    assert len(bytes.fromhex(doc["scores"])) == 32
    delayed = sw.read("roll_field_delay")
    if replay:
        assert delayed == f.serialized(replay=True)
    for k, case in delayed.items():
        for j, direction in enumerate(sw.DIRECTIONS):
            v = case[direction]
            assert v["assignment"] == r["write"]["wins"][j]
            assert (np.array(v["covered"]) <= v["strong_4096"]).all()
            assert (np.array(v["top_covered"]) <= v["top_4096"]).all()
            assert (np.array(v["ratio_sufficient"]) <= v["top_covered"]).all()
        for label in (
            "assignment",
            "covered",
            "immediate",
            "strong_512",
            "strong_4096",
            "strong_4096_bits",
            "tanh_4096",
            "gate_4096",
        ):
            v = np.array([z[label] for z in case.values()]) / (8 if label.endswith("_bits") else 1)
            print(k, label, np.round(stats(v, a, g, g > 1), 5))
    print("edit timing separately excludes encoder pretraining")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--math-only", action="store_true")
    p.add_argument("--replay", action="store_true")
    args = p.parse_args()
    torch.set_num_threads(1)
    check()
    if not args.math_only:
        inspect(args.replay)
