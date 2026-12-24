"""Boundary-only kernels, ablation selection, paired subject differences and delay checks."""

import numpy as np
import torch

import roll_channel as ch
import roll_residual as rr
import roll_fisher as field
import roll_switch as sw


def vector(row):
    x = np.asarray(row["fair"])
    assert x.shape == (2, 151) and np.isfinite(x).all() and 0 <= x.min() <= x.max() <= 6
    assert np.all(abs(x - np.asarray(row["wins"])) <= np.asarray(row["ties"]) + 1e-9)
    return x.mean(0) / 6


def contrast(v, u, g):
    result = {}
    for split, take in (
        ("all", g > 1),
        ("seen", g == 2),
        ("new", g == 3),
        ("unique", (g == 3) & (u != 1013)),
    ):
        who = np.unique(u[take])
        n = len(who)
        assert n == (26 if split == "unique" else 27)
        idx = np.random.default_rng(261224).integers(n, size=(20000, n))
        avg = {k: 100 * np.array([x[take & (u == a)].mean() for a in who]) for k, x in v.items()}
        stats = {}
        for k, x in avg.items():
            d = avg["bipolar"] - x
            lo, hi = np.quantile(d[idx].mean(1), [0.025, 0.975])
            stats[k] = [
                x.mean(),
                d.mean(),
                lo,
                hi,
                np.count_nonzero(d > 1e-8),
                np.count_nonzero(d < -1e-8),
            ]
        result[split] = {k: [float(z) for z in val] for k, val in stats.items()}
    return result


def check_rows(tab, arms, kind):
    assert sorted(tab) == sorted(ch.key(a, b) for a, b in arms)
    for row in tab.values():
        assert row["energy"] > 0 and max(row["rmse"]) <= 2.1
        q = row[kind]
        assert len(q["digest"]) == 64 and q["nll"] > 0
        vector(q)
        losses = np.array([s["loss"] for s in q["costs"]])
        assert losses.shape == (len(field.RIDGE), len(field.MULT))
        assert losses.min() == losses[tuple(q["option"])] == q["val"]
        for s in q["costs"]:
            assert s["steps"] <= 20
            if kind == "write":
                assert s["steps"] == 1 and s["residual"] < 1e-9
    sel = ch.select(tab, kind, arms)
    return {name: vector(tab[label][kind]) for name, label in sel.items()}


def replay(name, kind, chosen):
    doc = sw.read(f"roll_channel_{kind}_{name}")
    out = {}
    for p in ("1", "64"):
        z = doc[p]
        for i, d in enumerate(sw.DIRECTIONS):
            a = z[d]
            assert a["assignment"] == chosen["wins"][i]
            for j in (64, 512, 4096):
                k = "strong_" + str(j)
                hits = np.array(a[k])
                assert np.all(hits >= a["covered"]) and np.all(hits <= 6)
                assert np.array_equal(
                    hits, np.array(a["immediate"]) - a[k + "_lost"] + a[k + "_rescued"]
                )
        out[p] = np.mean([z[d]["strong_4096"] for d in sw.DIRECTIONS], axis=0) / 6
    return out


def archived():
    a = ch.read()
    b = ch.read("residual")
    raw = sw.read("roll_fisher_5")["raw"]
    fixed = sw.read("roll_residual_fixed")
    g, u, _ = sw.seed_data()
    keep = g > 1
    for kind in field.METHODS:
        print(kind)
        first = check_rows(a, ch.ARMS, kind)
        second = check_rows(b, rr.ARMS, kind)
        sel = ch.select(a, kind)
        for k in ("exact", "undo", "raw"):
            assert max(a[sel[k]]["rmse"]) < 1e-10
            assert abs(a[sel[k]][kind]["nll"] - raw[kind]["nll"]) < 1e-8
            assert np.array_equal(first[k], vector(raw[kind]))
        f = fixed[kind]
        assert f["key"] == sel["bipolar"] and 0 < min(f["residual"]) <= max(f["residual"]) < 0.1
        data = {**first, **{"control_" + k: v for k, v in second.items()}}
        data.update({"fixed_" + k: vector(v) for k, v in f["scores"].items()})
        delay = {}
        for name in ch.SHOW:
            scores = replay(name, kind, a[sel[name]][kind])
            delay[name] = scores["64"]
            if name == "raw" and kind == "write":
                old = sw.read("roll_field_delay")
                for p in scores:
                    assert np.allclose(
                        scores[p], np.mean([old[p][d]["strong_4096"] for d in sw.DIRECTIONS], 0) / 6
                    )
        for subset, values in (("top", data), ("delayed", delay)):
            report = contrast(values, u[keep], g[keep])
            for k, v in report["all"].items():
                print(
                    subset,
                    k,
                    *[round(r, 4) for r in v],
                    round(100 * values[k][g[keep] == 2].mean(), 4),
                    round(100 * values[k][g[keep] == 3].mean(), 4),
                )


def numeric():
    rng = np.random.default_rng(4481)
    x = rng.normal(size=(2, 6, 8, 3))
    y = rng.normal(size=(2, 6, 8, 2))
    t = ch.audio.response(8).numpy()
    assert np.allclose(t, rr.response(8, "roll").numpy(), atol=1e-12, rtol=1e-12)
    print("K spectrum", np.linalg.eigvalsh(t.T @ t), "condition", np.linalg.cond(t))
    w = rng.normal(size=6)
    # The tangent remaps the temporal kernel, even before any fitted feature scaling.
    lhs = field.mm(field.design(t @ x, t @ y), w)
    rhs = field.mm(field.design(x, (t.T @ t) @ y), w)
    assert np.allclose(lhs, rhs, atol=1e-12, rtol=1e-12)
    for mode in ("exact", "undo"):
        assert np.abs(ch.transform(x, mode, 0.25) - x).max() < 1e-12
    for mode in rr.NAMES:
        z = rr.transform(x, mode, 0.25)
        assert np.isfinite(z).all()
        assert np.max(abs(z + rr.transform(-x, mode, 0.25))) < 1e-10
    k = 4
    changed = x.copy()
    changed[:, :, k:] += 3
    for name in ("roll", "bipolar", "compensated"):
        assert np.array_equal(
            ch.transform(x, name, 0.25)[:, :, :k], ch.transform(changed, name, 0.25)[:, :, :k]
        )
    for name in ("compensated", "bipolar"):
        err = []
        for rate in (1e-4, 5e-5, 2.5e-5):
            z = ch.transform(x, name, rate)
            err.append(np.linalg.norm(z - x))
        ratios = np.divide(err[:-1], err[1:])
        print(name, err, ratios)
        assert abs(ratios - (2 if name == "compensated" else 4)).max() < 0.05


if __name__ == "__main__":
    torch.set_num_threads(1)
    numeric()
    archived()
