"""Validate the latent moment and audit attribution by held-out performer."""

import numpy as np
import roll_bits as rb
import roll_switch as sw
import roll_weak as wk
import roll_latent as lat


def example():
    rng = np.random.default_rng(8755)
    ids = rng.integers(720, size=9)
    t = sw.orders()[ids].reshape(-1, 6, 6).astype(bool)
    x, y = wk.labels(t, 211)
    allowed = lat.allowed(x, y)
    assert allowed[np.arange(len(t)), ids].all()
    q, h = lat.posterior(np.zeros_like(t, dtype=float), allowed)
    assert abs(h - np.log(36)) < 1e-12
    assert np.allclose(q, (1 + y[:, :, None] * x[:, None, :]) / 6)
    s = rng.normal(size=q.shape)
    q, h = lat.posterior(s, allowed)
    assert 0 < h < np.log(36) and np.allclose(q.sum(2), 1)
    assert np.allclose(q[x[:, None, :] != y[:, :, None]], 0)
    rows = rng.normal(size=s.shape[:2])
    cols = rng.normal(size=s.shape[:2])
    z = s + rows[:, :, None] + cols[:, None, :]
    m, j = lat.posterior(z, allowed)
    assert abs(j - h) < 1e-11 and np.allclose(m, q)
    v, _ = lat.posterior(s.transpose(0, 2, 1), lat.allowed(y, x))
    assert np.max(abs(v.transpose(0, 2, 1) - q)) < 1e-11


def actors():
    g, u, _ = sw.seed_data()
    return u[g > 1]


def paired(a, b, people):
    ids = np.unique(people)
    delta = np.asarray(a) - np.asarray(b)
    assert delta.shape == people.shape
    z = np.array([delta[people == p].mean() * 100 / 6 for p in ids])
    rng = np.random.default_rng(261224)
    bs = z[rng.integers(len(z), size=(20000, len(z)))].mean(1)
    return np.array([z.mean(), *np.quantile(bs, [0.025, 0.975])])


def summarize():
    records = [sw.read(f"roll_latent_{i}") for i in range(5)]
    for p in wk.PATHS:
        runs = [r[p] for r in records]
        for i, r in enumerate(runs):
            assert r["seed"] == rb.SEEDS[i]
            rows = r["rows"]
            assert len(rows) == 27
            assert r["choice"] == min((min(a["loss"]), k) for k, a in rows.items())[1]
            assert (
                rows["start"]["fair"] == sw.read(f"roll_krylov_{i}")[p]["rows"]["plain_8"]["fair"]
            )
            for k, a in rows.items():
                assert a["temp"] == np.argmin(a["loss"])
                assert 0 <= a["entropy"] <= np.log(36) + 1e-12
                assert np.shape(a["actual"]) == (168,) and np.shape(a["fair"]) == (2, 151)
                assert abs(np.mean(a["actual"]) - a["truth_probability"]) < 1e-12
                assert np.all((np.array(a["actual"]) >= 0) & (np.array(a["actual"]) <= 1 + 1e-12))
                if k in ("start", "uniform_3", "uniform_30"):
                    assert np.allclose(a["actual"], 1 / 3)

        def values(k):
            return [r["rows"][r["choice"] if k == "selected" else k] for r in runs]

        def mean(a):
            return np.mean([r["fair"] for r in a], axis=(0, 1))

        table = {k: mean(values(k)) for k in (*runs[0]["rows"], "selected")}
        for name in ("adam_compact", "joint_8"):
            table[name] = mean(
                [sw.read(f"roll_fast_bits_{i}")["data"][p]["rows"][name] for i in range(5)]
            )
        table["tuned"] = mean(sw.read("roll_tune")[p])
        for k, z in table.items():
            print(p, k, np.mean(z) * 100 / 6)
        for a, b in (
            ("selected", "start"),
            ("self_1_3_1", "cross_1_3_1"),
            ("self_1_3_2", "cross_1_3_2"),
            ("self_1_3_8", "start"),
            ("self_1_3_8", "joint_8"),
            ("self_1_3_8", "adam_compact"),
            ("self_1_3_8", "tuned"),
        ):
            print(p, a, b, paired(table[a], table[b], actors()))
        print("choices", [r["choice"] for r in runs])
        print("isolation", np.median([r["seconds"]["1_3"] + r["preparation"] for r in runs]))


if __name__ == "__main__":
    example()
    summarize()
