"""Post hoc GRID risk frontier. Place next to grid.py. Prints aggregate data only."""
from fractions import Fraction as F
import hashlib
import json
from pathlib import Path
import sys

import numpy as np

if "COLUMNS" not in globals():
    from grid import COLUMNS, PINS, READ, RULES, columns, data, fit, outcomes, read, rules, temperature


def integers(*arrays):
    def scale(x):
        return float(x).as_integer_ratio()[1]

    unit = max(scale(x) for a in arrays for x in a.flat)

    def convert(x):
        n, d = float(x).as_integer_ratio()
        return n * (unit // d)

    return unit, [np.frompyfunc(convert, 1, 1)(a) for a in arrays]


def positive_definite(g):
    """Fraction-free elimination on each integer symmetric part."""
    a = g + g.transpose(0, 2, 1)
    previous = 1
    while a.shape[1]:
        pivot = a[:, :1, :1]
        assert np.all(pivot > 0)
        if a.shape[1] == 1:
            return
        raw = pivot * a[:, 1:, 1:] - a[:, 1:, :1] * a[:, :1, 1:]
        assert np.all(raw % previous == 0)
        a = raw // previous
        previous = pivot


def frontier(X, targets):
    """Check the whole efficient edge of the represented floating-point FIT."""
    G, h, u, _ = targets
    n, _, k = X.shape
    assert k == 55 and n == 96
    dx, (X,) = integers(X)
    dg, (G, h, u) = integers(G, h, u)
    positive_definite(G)
    den = 6 * n * dg * dx**2

    def project(v):
        return (X.reshape(-1, k).T @ v.ravel()).tolist()

    def risk(i):
        p = X[:, :, i]
        d = (G @ p[:, :, None])[:, :, 0]
        e = (G.transpose(0, 2, 1) @ p[:, :, None])[:, :, 0]
        val = (den // 6 * 5 + (p * (d - 2 * dx * h)).sum())
        return F(val, den), project(d + e - 2 * dx * h)

    credit = project(u * dx)
    old = k - 1
    tight = COLUMNS.index(("legacy", 2., 1.))
    q0, g0 = risk(old)
    q1, g1 = risk(tight)
    strict_j = min((g0[i] - credit[i]) - (g0[old] - credit[old])
                   for i in range(k) if i != old)
    strict_q = min(g1[i] - g1[tight] for i in range(k) if i != tight)
    assert strict_j > 0 and strict_q > 0 and q0 > q1

    def support(g):
        beta = F(g[tight] - g[old], credit[tight] - credit[old])
        v = [g[i] - beta * credit[i] for i in range(k)]
        margin = min(v[i] - v[old] for i in range(k) if i not in (old, tight))
        assert 0 < beta < 1 and v[old] == v[tight] and margin > 0
        return beta, margin / den

    b0, m0 = support(g0)
    b1, m1 = support(g1)
    dq = F(g0[tight] - g0[old], den)
    curve = q1 - q0 - dq
    assert 0 < b1 < b0 < 1 and curve > 0 and dq + 2 * curve < 0
    cap = (q0 + q1) / 2

    def q(t):
        return q0 + t * (dq + curve * t)

    lo, hi = F(0), F(1)
    for _ in range(50):
        mid = (lo + hi) / 2
        if q(mid) <= cap:
            hi = mid
        else:
            lo = mid
    assert q(lo) > cap >= q(hi)
    multiplier = 1 / (b0 + hi * (b1 - b0)) - 1
    gap = multiplier * (cap - q(hi))
    assert 0 <= gap < F(1, 10**17)
    return float(hi), dict(positive_grams=n, strict_j0=float(F(strict_j, den)),
                           strict_q=float(F(strict_q, den)), beta=[float(b0), float(b1)],
                           min_support_margin=float(min(m0, m1)),
                           risk_curve=list(map(float, [q0, dq, curve])),
                           midpoint_cap=float(cap), midpoint_slack=float(cap - q(hi)),
                           midpoint_gap_bound="1e-17", safe_gap=0)


def laws(inputs, prior):
    early, late, covered, cmd, groups = inputs
    x, old = columns(inputs, prior)
    weight = rules(early, covered, cmd, groups, prior)
    full = COLUMNS + [("legacy", *prior["arms"]["both"]["actual_temperature"])]
    w = np.stack([weight[name] for name, _, _ in full], axis=1)
    paid = np.stack([temperature(late, t) for _, _, t in full], axis=2) * w[:, None, :]
    x = np.concatenate([x, old[:, :, None]], axis=2)
    assert np.min(x - paid) >= -1e-14 and np.max(abs(x.sum(1) - 1)) < 1e-12
    return x, w, paid


def mixture(t):
    x = np.zeros(55)
    x[-1] = 1 - t
    x[COLUMNS.index(("legacy", 2., 1.))] = t
    return x


def scores(inp, targets, primitives, weights, draws):
    x, w, paid = (v @ weights for v in primitives)
    early, late = inp[:2]
    c = (early + late) / 2

    def kl(a):
        mask = a > 0
        terms = np.zeros_like(a)
        terms[mask] = a[mask] * np.log(a[mask] / c[mask])
        return terms.sum(1)

    v = (kl(early) + kl(late)) / (2 * np.log(2))
    j0, q, mu = outcomes(x, targets).T
    sigma = 1 + w * (1 - w) * v**2
    zs = ((paid - w[:, None] * x)[:, None] * draws).sum(2) * (v / sigma)[:, None]
    assert zs.shape == (len(x), 2)
    z = zs.mean(1)
    utility = mu + 0.5 * z + 0.5 * z**2
    j = q - utility / 6
    cross = q - (mu + 0.5 * z + 0.5 * zs.prod(1)) / 6
    assert np.allclose(cross - j, (zs[:, 0] - zs[:, 1])**2 / 48, rtol=0, atol=1e-14)
    return np.column_stack([j0, q, mu, j, cross, z, utility, sigma])


def edge_report(rows, ps, targets):
    # The two endpoints use the same observation policy. Conditional output
    # laws and Z vary affinely, so each mean objective has degree at most two.
    X, w, _ = ps
    assert np.array_equal(w @ mixture(0.), w @ mixture(1.))
    step = X @ (mixture(1.) - mixture(0.))
    qq = np.einsum("bi,bij,bj->b", step, targets[0], step) / 6
    dz = rows["risk55"][:, 5] - rows["safe55"][:, 5]
    quadratic = np.column_stack([qq, qq, np.zeros(len(qq)), qq - dz**2 / 12])
    linear = rows["risk55"][:, :4] - rows["safe55"][:, :4] - quadratic
    return linear, quadratic


def train(base, prior):
    inp, y = data(base, "fit")
    X, _, _ = laws(inp, prior)
    t, proof = frontier(X, y)
    arms = {"safe55": mixture(0.), "mid55": mixture(t), "risk55": mixture(1.)}
    for name, names in [("dynamic54", RULES), ("static9", ["uniform"]),
                        ("no_legacy45", [r for r in RULES if r != "legacy"])]:
        cols = [i for i, key in enumerate(COLUMNS) if key[0] in names]
        z, _ = fit(X[:, :, :-1], y, cols)
        arms[name] = np.r_[z, 0.]
    arms["equal"] = np.eye(55)[COLUMNS.index(("uniform", 1., 1.))]
    arms["legacy"] = mixture(0.)
    return arms, proof, set(y[3])


def run(base, lock=None):
    protocol = "ALL16_NDU_JOINT_PROTOCOL_V1.json"
    read(base, protocol)
    assert READ[protocol] == "46b44576e416a017a9ed412f0fe0024bc02e808232313371792e41bb90c24b54"
    prior = read(base, "ALL16_FITTED/PARAMS.json")
    assert READ["ALL16_FITTED/PARAMS.json"] == "a815044951585c8f64a20fdf74f6ab1a7f8437a4c72e034e21c68efda5ba0f0c"
    arms, proof, seen = train(base, prior)
    seal = hashlib.sha256()
    for name, z in arms.items():
        seal.update(name.encode() + bytes(1) + np.asarray(z, dtype="<f8").tobytes())
    result = dict(fit_sha256=seal.hexdigest(), fit_bounds=proof, numpy=np.__version__,
                  fields=["J0", "q", "mu", "J", "J_cross_Z2", "Z", "U", "Sigma"])
    if lock is not None:
        assert lock == seal.hexdigest()
    for split in (PINS if lock else ["fit"]):
        inp, y = data(base, split)
        if split in ("external", "replica"):
            assert not seen.intersection(y[3])
        seen.update(y[3])
        ps = laws(inp, prior)
        draws = np.array([r["u_by_rep"] for r in read(base, "ALL16_" + split.upper() + "/BANK.json")])
        rows = {k: scores(inp, y, ps, z, draws) for k, z in arms.items()}
        if split == "fit":
            reference = {k: a["fit_metrics"] for k, a in prior["arms"].items()}
        else:
            old = read(base, "ALL16_SCORE_" + split.upper() + "/RESULT.json")
            assert old["metrics"] == prior["metrics"]
            reference = {k: a["mean"] for k, a in old["arms"].items()}
        historical_error = 0.
        for arm, expected in reference.items():
            if arm in ("both", "equal"):
                check = rows["legacy" if arm == "both" else arm]
            else:
                alt = dict(prior, arms={"both": prior["arms"][arm]})
                check = scores(inp, y, laws(inp, alt), arms["legacy"], draws)
            diff = np.max(np.abs(check.mean(0)[[3, 1, 6, 5, 2, 7]] - expected))
            historical_error = max(historical_error, diff)
            assert diff < 1e-10, (split, arm, diff)
        assert len(reference) == 7
        d = rows["mid55"] - rows["legacy"]
        paired = np.array([d[y[3] == s].mean(0) for s in np.unique(y[3])])
        lin, quad = edge_report(rows, ps, y)
        t = 1 - arms["mid55"][-1]
        assert np.max(np.abs(d[:, :4] - t * (lin + t * quad))) < 1e-12
        result[split] = dict(n=len(d), speakers=len(paired), seven_arm_max_error=historical_error,
                             means={k: v.mean(0).tolist() for k, v in rows.items()},
                             edge_delta_linear=lin.mean(0).tolist(),
                             edge_delta_quadratic=quad.mean(0).tolist(),
                             mid_minus_legacy_lower_speakers=(paired < 0).sum(0).tolist())
    result["input_hashes"] = READ
    print(json.dumps(result, separators=(",", ":"), allow_nan=False))


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("run with assertions enabled")
    run(Path(sys.argv[1]), sys.argv[2] if len(sys.argv) > 2 else None)
