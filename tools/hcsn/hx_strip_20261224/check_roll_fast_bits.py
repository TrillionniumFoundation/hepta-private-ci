"""Check direct versus factorized score derivatives, paired CPU budgets and actor aggregation."""

import numpy as np
from roll_fast_bits import Clock, ARMS, ITER, objective
import roll_bits as rb
import roll_weak as wk
import roll_switch as sw
import roll_fisher as field
from roll_tune import EPOCHS, LRS


def numeric():
    rng = np.random.default_rng(5528)
    for g, t, d, e in ((5, 8, 36, 32), (3, 1, 5, 2), (2, 31, 4, 7)):
        u, v = [rng.normal(size=(g, 6, t, j)) for j in (d, e)]
        u -= u.mean(1, keepdims=True)
        v -= v.mean(1, keepdims=True)
        x, y = [
            rng.permuted(np.broadcast_to(np.array([-1, 1] * 3, dtype=float), (g, 6)), axis=1)
            for _ in range(2)
        ]
        op = Clock(u, v)
        z = field.design(u, v)
        mask = wk.codes(x, y)
        w = rng.normal(size=d * e)
        assert np.allclose(op.score(w), field.mm(z, w))
        assert np.allclose(op.marginal(x, y), wk.moments(z, x, y)[0])
        assert abs(op.trace() - field.stats(z)[0].trace()) < 1e-9
        adj = rng.normal(size=(g, 6, 6))
        assert abs(np.sum(op.score(w) * adj) - w @ op.adjoint(adj)) < 1e-9
        for ok in (mask, mask.all(2, keepdims=True)):
            for scale in (0.01, 200):
                left = wk.objective(scale * w, z, ok, 0.003)
                right = objective(scale * w, op, ok, 0.003)
                for a, b in zip(left, right):
                    assert np.allclose(a, b, rtol=1e-9, atol=1e-9)


def summary():
    keys = (*ARMS, "tuned")
    docs = [sw.read(f"roll_fast_bits_{i}") for i in range(5)]
    tuned = sw.read("roll_tune")
    info = sw.read("roll_sep_error")
    for doc in docs:
        assert sorted(map(tuple, doc["order"])) == sorted(
            (path, k) for k in ARMS for path in wk.PATHS
        )
    g, u, _ = sw.seed_data()
    people = np.unique(u[g > 1])
    idx = np.random.default_rng(261224).integers(len(people), size=(20000, len(people)))
    u = u[g > 1]
    out = {}
    for path in wk.PATHS:
        assert len(info[path]["rows"]) == 15
        assert abs(info[path]["info"]["approx"] - 36 * 32 * 0.9) < 1e-8
        assert 0 < info[path]["info"]["cosine"] < 1
        models = {k: [] for k in keys}
        for i, doc in enumerate(docs):
            pack = doc["data"][path]
            assert pack["seed"] == rb.SEEDS[i] and pack["adam_error"] < 1e-8
            rows = pack["rows"]
            old = sw.read(f"roll_weak_{i}")[path]["rows"]
            ref = sw.read(f"roll_mass_fit_{i}")[path]["rows"]
            for k, r in rows.items():
                assert r["val"] == np.min(r["loss"]) and r["cpu"] >= r["encode"] > 0
                if k in ITER:
                    method, reg, steps = ITER[k]
                    assert r["iterations"] <= steps and field.RIDGE[r["selection"][0]] == reg
                    if steps == 20:
                        prior = old[method]["sweep"][r["selection"][0]]
                        assert np.allclose(r["loss"][0], prior["loss"], rtol=1e-6, atol=1e-7)
                if k in ("single", "full"):
                    assert r["fair"] == old[k]["fair"]
                if k in ("adam", "adam_compact"):
                    assert r["fair"] == ref["local"]["fair"]
                    assert np.max(abs(np.asarray(r["loss"]) - ref["local"]["loss"])) < 1e-8
                models[k].append(r)
            a = tuned[path][i]
            assert [row["lr"] for row in a["history"]] == list(LRS)
            win = min(
                (v, l, ep, j)
                for l, r in enumerate(a["history"])
                for ep in EPOCHS
                for j, v in enumerate(r["loss"][ep - 1])
            )
            assert list(win) == [a["val"], *a["selection"]]
            models["tuned"].append(a)

        def metric(k, q):
            return np.array([r[q] for r in models[k]])

        def actor(k):
            v = metric(k, "fair").mean((0, 1))
            return np.array([v[u == person].mean() * 100 / 6 for person in people])

        base = "adam_compact"
        rows = {}
        for k in keys:
            a = actor(k)
            c = metric(k, "cpu")
            margins = {}
            for v in (base, "tuned"):
                d = a - actor(v)
                iv = np.quantile(d[idx].mean(1), [0.025, 0.975])
                margins[v] = [float(d.mean()), *iv.tolist()]
            thresholds = []
            for cut in (0.60, 0.55):
                mask = metric(k, "val") <= cut
                both = mask & (metric(base, "val") <= cut)
                ratio = metric(base, "cpu")[both] / c[both]
                thresholds.append(
                    [
                        int(mask.sum()),
                        int(both.sum()),
                        float(c[both].sum()),
                        float(metric(base, "cpu")[both].sum()),
                        float(np.median(ratio)),
                    ]
                )
            rows[k] = dict(
                top=float(metric(k, "fair").mean() * 100 / 6),
                actor=float(a.mean()),
                loss=float(metric(k, "nll").mean()),
                cpu=float(np.median(c)),
                val=float(metric(k, "val").mean()),
                differences=margins,
                thresholds=thresholds,
            )
        out[path] = rows
    return out


if __name__ == "__main__":
    numeric()
    rows = summary()
    for path in wk.PATHS:
        for k in ("joint_8", "marginal_8", "sep_fixed", "tuned"):
            print(path, k, rows[path][k])
