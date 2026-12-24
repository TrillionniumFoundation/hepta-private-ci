"""Test conditional free energy, full-event curvature and the one-dimensional counterexample."""

import numpy as np
from scipy.special import logsumexp
import roll_moment_step as ms
import roll_switch as sw
from check_roll_latent import actors, paired


def witness():
    u = np.array([5.0, -1, -1, -1, -1, -1]).reshape(1, 6, 1, 1)
    x = np.array([[1.0, 1.0, 1.0, -1.0, -1.0, -1.0]])
    model = ms.Moment(u, u, x, x)
    w = np.array([0.014])
    c = model.rhs(w, False)
    z, r = model.step(w, "pre", True)
    assert abs(model.reg - 540) < 1e-10
    assert abs(z[0] - (36 / (1 + 2 * np.exp(-36 * w[0])) - 6) / 720) < 1e-13
    assert c[0] > 720 * w[0] and model.rhs(w, True)[0] < 0
    assert r["energy"] > r["before"] + 4e-5 and r["loss"] > r["prior"] + 8e-5
    print("witness", z, r)


def test():
    rng = np.random.default_rng(43114)
    a, b = [rng.normal(size=(4, 6, 3, d)) for d in (3, 4)]
    a -= a.mean(1, keepdims=True)
    b -= b.mean(1, keepdims=True)
    x = np.tile([1.0, -1.0], (4, 3))
    q = ms.Moment(a, b, x, x[:, ::-1])
    for scale in (0.01, 0.2, 1.0, 50.0):
        w = rng.normal(size=12) * scale
        v = rng.normal(size=12)
        eps = 1e-5
        g = q.rhs(w, False) - q.mat(w)
        h = q.rhs(w, True)
        s, l = q.logits(w)
        ids = ms.lat.allowed(x, x[:, ::-1])
        p, _ = ms.lat.posterior(s.reshape(4, 6, 6), ids)
        assert np.allclose(q.posterior(l), p.reshape(4, 36))
        total = s @ sw.orders().T
        f = (logsumexp(total, axis=1) - np.log(720)).mean()
        gap = f - 0.5 * w @ (q.mat(w) - q.reg * w)
        assert abs(q.true(w) + q.energy(w) - gap - np.log(20)) < 1e-9
        for fn, expected in ((q.energy, g @ v), (q.true, -h @ v)):
            assert abs((fn(w + eps * v) - fn(w - eps * v)) / (2 * eps) - expected) < 1e-5
        z = q.op.score(v).reshape(4, 36) @ sw.orders().T
        assert np.all(np.ptp(z, axis=1) ** 2 <= 60 * np.var(z, axis=1) + 1e-10)
        for k in ms.ARMS:
            q.step(w, k, True)


def summary():
    docs = [sw.read(f"roll_moment_step_{i}") for i in range(5)]
    keys = (*ms.ARMS, *ms.COMPARE)
    for i, d in enumerate(docs):
        assert d["seed"] == ms.rb.SEEDS[i]
        assert sorted(map(tuple, d["order"])) == sorted((p, k) for p in ms.wk.PATHS for k in keys)
        prev = sw.read(f"roll_latent_{i}")
        ref = sw.read(f"roll_fast_bits_{i}")
        for p in ms.wk.PATHS:
            for k in keys:
                a = d[p][k]
                assert a["seconds"] >= a["prepared"] > 0
                r = a["steps"]["8"]
                assert np.shape(r["fair"]) == (151,) and r["nll"] >= 0
                hist = a["history"]
                if k in ms.COMPARE:
                    z = ref["data"][p]["rows"][k]
                    assert np.allclose(r["fair"], np.mean(z["fair"], axis=0))
                    assert abs(r["val"] - z["val"]) < 1e-9 and not hist
                    continue
                assert len(hist) == 16
                for j, z in a["steps"].items():
                    assert z["temp"] == np.argmin(z["loss"]) and z["val"] == min(z["loss"])
                    if k == "cold" and int(j) <= 8:
                        assert np.allclose(
                            z["fair"], np.mean(prev[p]["rows"][f"self_1_3_{j}"]["fair"], axis=0)
                        )
                for j, v in enumerate(hist):
                    if j:
                        assert abs(hist[j - 1]["energy"] - v["before"]) < 1e-10
                        assert abs(hist[j - 1]["loss"] - v["prior"]) < 1e-10
                    if k != "cold":
                        assert abs(v["slope"] - v["norm"]) < 5e-9 * max(1, abs(v["slope"]))
                    if k in ("safe", "search"):
                        assert v["prior"] - v["loss"] >= v["slope"] * v["rate"] * 0.5 - 1e-10
                        assert v["rate"] >= 1 / 16
                    else:
                        assert v["energy"] - v["before"] >= v["weak"] - 1e-10
    for p in ms.wk.PATHS:
        rows = {k: [r[p][k] for r in docs] for k in keys}

        def values(k):
            return np.mean([z["steps"]["8"]["fair"] for z in rows[k]], axis=0)

        tuned = np.mean([v["fair"] for v in sw.read("roll_tune")[p]], axis=(0, 1))
        for k, items in rows.items():
            z = values(k)
            times = [v["seconds"] for v in items]
            speed = [a["seconds"] / t for a, t in zip(rows["adam_compact"], times)]
            trace = [v for a in items for v in a["history"]]
            worse = [v["loss"] > v["prior"] + 1e-10 for v in trace]
            drops = [v["energy"] < v["before"] - 1e-10 for v in trace]
            print(
                p,
                k,
                np.mean(z) * 100 / 6,
                np.median(times),
                np.median(speed),
                sum(worse),
                sum(drops),
            )
            if k in ("pre", "search", "zero"):
                for name, b in [("tuned", tuned)] + [
                    (j, values(j)) for j in ("cold", "joint_8", "adam_compact")
                ]:
                    print("pair", p, k, name, paired(z, b, actors()))


if __name__ == "__main__":
    witness()
    test()
    summary()
