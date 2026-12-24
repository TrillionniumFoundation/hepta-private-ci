"""Control temporal contractions and accuracy versus converged regularized moment fits."""

import numpy as np
import roll_krylov as k
import roll_switch as sw
import roll_fisher as field
import roll_fast_bits as fast
import roll_bits as rb


def oracle():
    rng = np.random.default_rng(154)
    g, t = 4, 7
    x, y = [rng.normal(size=(g, 6, t, d)) for d in (5, 4)]
    x -= x.mean(1, keepdims=True)
    y -= y.mean(1, keepdims=True)
    n = x.shape[1]
    # The pooled temporal model equals the complete quadratic of all cross-group pairings.
    full = field.design(x, y)
    f, _ = field.stats(full)
    a, b = map(np.ravel, np.indices((g, g)))
    h, _ = field.stats(field.design(x[a], y[b]))
    assert np.allclose(k.pooled(x, y), h, atol=1e-12, rtol=1e-12)
    q = fast.Clock(x, y)
    c = rng.normal(size=len(f))
    lam = 0.3
    z = rng.normal(size=c.shape)
    assert np.max(abs(k.product(q, z, lam) - f @ z - lam * z)) < 1e-11
    bits = np.tile([-1.0, 1.0], (g, n // 2))
    inv = k.precondition(q, bits, bits, lam)
    l, r, _ = q.sep(bits, bits)
    scale = n**2 / ((n - 1) * t)
    center = (np.trace(l) / len(l) + np.trace(r) / len(r)) / 2
    shift = np.sqrt(center**2 + lam / scale) - center
    mat = scale * np.kron(l + shift * np.eye(len(l)), r + shift * np.eye(len(r)))
    assert np.allclose(mat @ inv(c), c)
    assert abs((mat - scale * np.kron(l, r)).trace() / len(c) - lam) < 1e-12
    w, _ = field.quadratic(f, c, lam)
    for solver in (lambda z: z, inv):
        gaps = []
        for _, z in k.krylov(lambda v: k.product(q, v, lam), c, solver, 40):
            gaps.append(k.assess(f, c, lam, z, w)["gap"])
        assert max(np.diff(gaps)) < 1e-12 and gaps[-1] < 1e-18


def summary():
    data = [sw.read(f"roll_krylov_{i}") for i in range(5)]
    cov = sw.read("roll_krylov_cov")
    for path in ("raw", "bipolar"):
        assert 0 < cov[path]["relative"] < sw.read("roll_sep_error")[path]["info"]["relative"]
        assert cov[path]["minimum"] >= -1e-10
        for i, doc in enumerate(data):
            assert doc[path]["seed"] == rb.SEEDS[i] and sorted(doc[path]["order"]) == sorted(
                k.OPTIONS
            )
            rows = doc[path]["rows"]
            for item in rows.values():
                assert item["temp"] == np.argmin(item["loss"])
                assert np.shape(item["fair"]) == (2, 151)
            for method in ("plain", "pre"):
                trajectory = [rows[f"{method}_{j}"] for j in k.STEPS]
                assert np.all(np.diff([z["gap"] for z in trajectory]) <= 1e-12)
                assert np.all(np.diff([z["seconds"] for z in trajectory]) >= 0)
                assert trajectory[-1]["residual"] < 1e-8
                assert trajectory[-1]["fair"] == rows["exact"]["fair"]
            assert rows["exact"]["residual"] < 1e-12
        for name in sorted(data[0][path]["rows"]):
            a = [v[path]["rows"][name] for v in data]
            ratio = [q[path]["rows"]["exact"]["seconds"] / r["seconds"] for r, q in zip(a, data)]
            print(
                path,
                name,
                np.mean([r["gap"] for r in a]),
                np.median(ratio),
                np.median([r["seconds"] for r in a]),
                np.mean([r["fair"] for r in a]) / 6,
            )


if __name__ == "__main__":
    oracle()
    summary()
