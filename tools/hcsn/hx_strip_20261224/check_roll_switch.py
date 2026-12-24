"""Audit cross-modal addressing without raw media. Optionally replay all trained scores."""

import argparse
import numpy as np
from scipy.special import logsumexp
import roll_switch as core
from roll_switch import DIRECTIONS, ROUTES, TEMPS, read


def calculus():
    rng = np.random.default_rng(2338)
    x = rng.normal(size=(3, 6, 6))
    h = rng.normal(size=x.shape)
    r, c = rng.permutation(6), rng.permutation(6)
    v = np.eye(6)[np.argsort(h, axis=-1)[:, 0, :]].astype(bool)
    for name in ROUTES:
        beta = 2.0
        p = core.router(x, beta, name)
        assert (p >= 0).all() and np.max(abs(p.sum(-1) - 1)) < 1e-13
        u = core.router(x[:, r][:, :, c], beta, name)
        np.testing.assert_allclose(p[:, r][:, :, c], u, rtol=1e-12, atol=1e-13)
        np.testing.assert_allclose(core.loss(x, v, beta, name), -np.log(p[v]).mean(), atol=1e-13)
        assert np.isfinite(core.loss(x * 1e3, v, 1000, name))

        def psi(y):
            if name == "row":
                return logsumexp(y * beta, axis=-1).sum() / beta
            return logsumexp(beta * (y.reshape(-1, 36) @ core.orders().T), axis=-1).sum() / beta

        a = (psi(x + 1e-5 * h) - psi(x - 1e-5 * h)) / 2e-5
        assert abs(a - (p * h).sum()) < 1e-8
        if name == "set":
            assert abs(p.sum(-2) - 1).max() < 1e-13
            np.testing.assert_allclose(
                p.swapaxes(-1, -2), core.router(x.swapaxes(-1, -2), beta, name), atol=1e-13
            )
            plus = x + rng.normal(size=(3, 1, 6)) + rng.normal(size=(3, 6, 1))
            np.testing.assert_allclose(core.router(plus, beta, name), p, atol=1e-13)
    assert 7 * (1 - np.tanh(3)) + 0.2 < 0.25
    t = np.stack([v, v.transpose(0, 2, 1)])
    bad = np.roll(t, 1, axis=-1)
    z = core.run(np.stack([t, bad, 0.65 * t + 0.35 * bad]), t, (8, 64))
    for k in ("initial", "rewrite", "immediate", "strong_64", "strong_8"):
        assert z[k][0].all() and z[k][2].all() and not z[k][1].any()
    print("passed derivatives, permutations, adverse mix, two writes and wrong address")


def audit(v, delays):
    assert set(v) == set(DIRECTIONS)
    for row in v.values():
        r = {k: np.asarray(t) for k, t in row.items()}
        for k, x in r.items():
            assert x.shape == (151,) and np.isfinite(x).all()
            if k.endswith("margin"):
                assert x.min() >= (-1 if k == "margin" else 0.3) - 1e-11 and x.max() <= 1 + 1e-11
            else:
                assert (
                    x.dtype.kind == "i"
                    and x.min() >= 0
                    and x.max() <= (48 if k.endswith("_bits") else 6)
                )
        for k in ("immediate", "initial", "rewrite", "assignment"):
            assert (r[k] >= r["covered"]).all()
        for d in delays:
            for m in ("tanh", "gate", "strong", "weak"):
                k = f"{m}_{d}"
                w, b = r[k], r[k + "_bits"]
                assert (w * 8 <= b).all() and (b <= 42 + w).all()
            k = f"strong_{d}"
            assert (r[k] >= r["covered"]).all() and (r[k] + r[k + "_stale"] <= 6).all()
            lost, gain = r[k + "_lost"], r[k + "_rescued"]
            assert (r[k] == r["immediate"] - lost + gain).all()
            assert (lost + gain <= r[k + "_changed"]).all()
            assert (r[k + "_changed"] + r["covered"] <= 6).all()


def inspect(replay=False):
    opt = read("roll_select")
    if replay:
        assert opt == core.selected()
    assert len(opt["options"]) == 6
    base = read("roll_keys_5")
    a = np.array(base["actor"])
    g = np.array(base["group"])
    assert a.shape == g.shape == (175,)
    assert np.bincount(g).tolist() == [0, 24, 114, 37]
    assert (
        len(set(a[g == 1])) == 8 and set(a[g == 2]) == set(a[g == 3]) and len(set(a[g == 2])) == 27
    )
    assert not set(a[g == 1]) & set(a[g > 1])
    options = []
    groups = {}
    for i, modes in enumerate(opt["options"]):
        keys = read(f"roll_keys_{i}")
        assert keys["index"] == i and keys["seed"] == [11, 37, 83, 127, 211, None][i]
        assert all(keys[k] == base[k] for k in ("group", "actor", "inputs"))
        out = read(f"roll_switch_{i}")
        if replay:
            assert out == core.evaluate(i)
        expected = (
            {"write_roll", "write_tanh", "raw"} if i == 5 else {"roll", "lif", "tanh", "attention"}
        )
        assert set(modes) == set(out) == set(keys["models"]) == expected
        for m, z in modes.items():
            h = keys["models"][m]
            assert h["method"] == m and h["fit"] > 0 and h["query"] > 0 and len(h["sha"]) == 64
            assert h["weights"] == {"raw": 8736, "attention": 9094}.get(m, 9056)
            assert (
                h["residual"] < 1e-7
                if i == 5
                else len(h["loss"]) == 18 and np.isfinite(h["loss"]).all()
            )
            assert set(z) == set(out[m]) == set(ROUTES)
            for k, q in z.items():
                ls = q["loss"]
                assert np.isfinite(ls).all() and 0 <= min(ls) and len(ls) == len(TEMPS)
                assert TEMPS[np.argmin(ls)] == q["beta"]
                options.append([min(ls), i, m, k])
                audit(out[m][k], (64, 512))
                groups.setdefault((m, k), []).append(out[m][k])
    assert min(options) == opt["winner"]
    l = read("roll_longest")
    if replay:
        assert l == core.longest()
    assert set(l) == {"oracle", "wrong", "selected"}
    _, i, m, k = opt["winner"]
    print("validation", opt["winner"])
    for d, row in read(f"roll_switch_{i}")[m][k].items():
        assert all(l["selected"][d][b] == v for b, v in row.items())
    for name, v in l.items():
        audit(v, (64, 512, 4096))
        for row in v.values():
            if name != "selected":
                for n in (64, 512, 4096):
                    for stem in ("strong", "tanh", "gate"):
                        assert row[f"{stem}_{n}"] == [6 if name == "oracle" else 0] * 151
    return a[g > 1], g[g > 1], groups, l


def metric(data, key, actors, subset, dirs=DIRECTIONS):
    x = np.array([[r[d][key] for d in dirs] for r in data]).mean((0, 1))
    x = x / (48 if key.endswith("_bits") else 6) * 100
    subjects = np.array([x[subset & (actors == m)].mean() for m in sorted(set(actors[subset]))])
    return x[subset].mean(), subjects


def show():
    a, g, groups, l = inspect(args.replay)

    def showrow(arm, data, keys):
        for part in (2, 3, 0):
            sub = g == part if part else g > 1
            print(
                arm,
                part,
                " ".join(
                    "%.3f/%.3f" % (s, m.mean()) for s, m in (metric(data, k, a, sub) for k in keys)
                ),
            )

    for arm, data in sorted(groups.items()):
        showrow(arm, data, ("assignment", "covered", "immediate", "strong_512", "strong_512_bits"))
    for arm, item in l.items():
        showrow(
            arm,
            [item],
            (
                "strong_4096",
                "strong_4096_bits",
                "strong_4096_stale",
                "strong_4096_lost",
                "strong_4096_rescued",
                "weak_4096",
                "tanh_4096",
                "gate_4096",
            ),
        )
        for d in DIRECTIONS:
            print(arm, d, "minimum", min(item[d]["margin"]), min(item[d]["confident_margin"]))
            for part in (2, 3):
                print(
                    part,
                    {
                        k: int(np.asarray(r)[g == part].sum())
                        for k, r in item[d].items()
                        if not k.endswith("margin") and not ("_64" in k or "_512" in k)
                    },
                )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--replay", action="store_true")
    p.add_argument("--math-only", action="store_true")
    args = p.parse_args()
    calculus()
    if not args.math_only:
        show()
