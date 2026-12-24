"""Weak objective, masked-assignment derivatives and paired actor estimates."""

from itertools import combinations
import numpy as np
from scipy.special import logsumexp, softmax
import roll_weak as w
import roll_fisher as f
import roll_switch as sw
from roll_weak_clock import ARMS
from roll_bits import SEEDS


def differentials():
    rng = np.random.default_rng(92876)
    u, v = [rng.normal(size=(5, 6, 8, d)) for d in (3, 4)]
    u -= u.mean(1, keepdims=True)
    v -= v.mean(1, keepdims=True)
    x, y = [2.0 * (rng.normal(size=(5, 6)).argsort(1) < 3) - 1 for _ in range(2)]
    z = f.design(u, v)
    c, h = w.reduced(u, v, x, y)
    cc, hh = w.moments(z, x, y)
    assert np.max(abs(c - cc)) < 1e-12 and np.max(abs(h - hh)) < 1e-12
    ok = w.codes(x, y)
    zero = np.zeros(len(c))
    a = rng.normal(size=len(c))
    b = rng.normal(size=len(c))
    # Exact marginal and full compatible-set gradients at arbitrary and extreme logits.
    for mask, scale in ((ok, 25), (ok.all(2, keepdims=True), 5)):
        _, g = w.objective(zero, z, mask, 0.0)
        assert np.allclose(-scale * g, c, atol=1e-12, rtol=1e-12)
        for vec in (a, a * 250):
            loss, grad = w.objective(vec, z, mask, 0.023)
            eps = 1e-5
            fd = (
                w.objective(vec + eps * b, z, mask, 0.023)[0]
                - w.objective(vec - eps * b, z, mask, 0.023)[0]
            ) / (2 * eps)
            assert np.allclose(fd, b @ grad, atol=5e-6, rtol=1e-6)
            logits = f.mm(z, vec).reshape(len(z), 36) @ sw.orders().T
            baseline = logsumexp(logits, axis=1)[:, None]
            target = logsumexp(np.where(mask, logits[:, :, None], -np.inf), axis=1)
            assert abs(loss - ((baseline - target).mean() + 0.023 * (vec @ vec) / 2)) < 1e-9
    bits = []
    for cols in combinations(range(6), 3):
        a0 = -np.ones_like(x)
        a0[:, cols] = 1.0
        bits.append(w.reduced(u, v, a0, y)[1])
    assert np.max(abs(np.mean(bits, 0) - f.stats(z)[0])) < 1e-11
    for d in (c, a, b):
        gate = f.mm(z, d).reshape(len(z), 36) @ sw.orders().T
        reward = (
            (y[:, :, None] * x[:, None, :]).reshape(len(x), 36)
            @ sw.orders().T
            / (12 * (1 + 2 * w.WIDTH))
        )

        def gain(step):
            return (softmax(step * gate, axis=1) * reward).sum(1).mean()

        small = 1e-5
        fd = (gain(small) - gain(-small)) / (2 * small)
        assert abs(fd - c @ d / (50 * (1 + 2 * w.WIDTH))) < 1e-9
    w.guarantee(z, x, y, c, c)


def results():
    clocks = sw.read("roll_weak_clock")
    test = sw.read("roll_weak_terminal")
    assert test["groups"] == 151 and test["maximum"] < 1e-10 and max(test["directional"]) < 1e-8
    assert len(clocks) == len(SEEDS) * len(ARMS) * 2
    g, u, _ = sw.seed_data()
    u = u[g > 1]
    g = g[g > 1]
    people = np.unique(u)
    idx = np.random.default_rng(261224).integers(len(people), size=(20000, len(people)))
    for path in w.PATHS:
        by = {}
        times = {}
        floor = []
        for i, seed in enumerate(SEEDS):
            new = sw.read(f"roll_weak_{i}")[path]
            old = sw.read(f"roll_mass_fit_{i}")[path]["rows"]
            assert new["seed"] == seed and max(*new["diff"], new["old"]) < 1e-8
            assert new["rows"]["full"]["fair"] == old["corrected"]["fair"]
            for k, r in new["rows"].items():
                val, j, l = min(
                    (a, b["ridge"], j) for b in r["sweep"] for j, a in enumerate(b["loss"])
                )
                assert [j, l] == r["selection"] and r["val"] == val
                if k in w.DIRECT:
                    s = r["safe"]
                    assert (
                        0 < s["step"] <= 1
                        and s["achieved"] >= s["lower"] - 1e-12
                        and s["lower"] > 0
                    )
                    floor.append((s["lower"], s["full"]))
            records = dict(new["rows"], local=old["local"], end64=old["end64"])
            for k, r in records.items():
                if k in ARMS:
                    (c,) = [
                        x
                        for x in clocks
                        if x["seed"] == seed and x["path"] == path and x["method"] == k
                    ]
                    assert c["error"] < 1e-8 and c["selection"] == r["selection"]
                    assert abs(c["cpu"] - c["fit"] - c["design"] - c["encoded"]) < 1e-8
                    times.setdefault(k, []).append(c["cpu"])
                by.setdefault(k, []).append(np.mean(r["fair"], axis=0) / 6)
        print(path, "minimum gains", np.min(floor, 0))
        actor = {}
        for k, scores in by.items():
            v = np.mean(scores, axis=0)
            actor[k] = np.array([v[u == p].mean() * 100 for p in people])
            print(
                path,
                k,
                *[
                    round(x, 5)
                    for x in (
                        v.mean() * 100,
                        v[g == 2].mean() * 100,
                        v[g == 3].mean() * 100,
                        actor[k].mean(),
                        np.median(times.get(k, [0.0])),
                    )
                ],
            )
        for k in ("full", "observed", "single", "marginal", "joint"):
            d = actor[k] - actor["local"]
            print(
                k,
                "minus local",
                d.mean(),
                np.quantile(d[idx].mean(1), [0.025, 0.975]),
                "ratio",
                np.median(np.array(times["local"]) / times[k]),
            )


if __name__ == "__main__":
    differentials()
    results()
