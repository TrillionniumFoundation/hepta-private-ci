"""Exact assignment Fisher products without all candidate features or a dense covariance."""

from time import process_time as cpu
import numpy as np
import torch
import roll_fast_bits as fast
import roll_weak as wk
import roll_fisher as field
import roll_bits as rb
from roll_decision import save
from write_bipolar import features

STEPS = (1, 2, 4, 8, 16)
OPTIONS = ("exact", "plain", "pre", "separable")


def covariance(u):
    g, n, t, d = u.shape
    a = u.reshape(n * g, t * d)
    return (a.T @ a / (g * n)).reshape(t, d, t, d).transpose(0, 2, 1, 3)


def pooled(x, y):
    a, b = map(covariance, (x, y))
    g, n, t, d = x.shape
    e = y.shape[3]
    return (
        (a.reshape(t * t, -1).T @ b.reshape(t * t, -1))
        .reshape(d, d, e, e)
        .transpose(0, 2, 1, 3)
        .reshape(d * e, d * e)
        * n**2
        / ((n - 1) * t * t)
    )


def product(op, x, ridge):
    return op.adjoint(op.score(x)) / (op.g * (op.n - 1)) + ridge * x


def precondition(op, x, y, ridge):
    a, b, _ = op.sep(x, y)
    k = op.n**2 / ((op.n - 1) * op.t)
    s = (np.trace(a) / op.d + np.trace(b) / op.e) / 2
    r = (s * s + ridge / k) ** 0.5 - s

    def inv(z):
        return fast.sep_solve(a, b, z.reshape(op.d, op.e) / k, r)

    return inv


def krylov(mat, c, inv, n):
    r = c.copy()
    z = inv(r)
    p = z.copy()
    w = np.zeros_like(c)
    for i in range(1, n + 1):
        v = mat(p)
        numerator = float(r @ z)
        denom = float(p @ v)
        if numerator < 0 or denom <= 0:
            raise ArithmeticError("invalid SPD step")
        alpha = numerator / denom
        w += alpha * p
        r -= alpha * v
        yield i, w.copy()
        z = inv(r)
        if np.linalg.norm(r) < 1e-13 * np.linalg.norm(c):
            for j in range(i + 1, n + 1):
                yield j, w.copy()
            return
        p = z + ((r @ z) / numerator) * p


def assess(f, c, ridge, w, v):
    e = w - v
    h = f @ e + ridge * e
    gap = float(e @ h / (c @ v))
    return dict(
        gap=gap,
        relative=float(np.linalg.norm(e) / np.linalg.norm(v)),
        residual=float(np.linalg.norm(f @ w + ridge * w - c) / np.linalg.norm(c)),
        cosine=float((w @ v) / (np.linalg.norm(w) * np.linalg.norm(v))),
    )


def diagnose(raw, t, name):
    pair = [z[:168] for z in raw]
    if name == "bipolar":
        pair = features(pair)
    (u, v), sd = field.prepare(*pair)
    op = fast.Clock(u, v)
    f, _ = field.stats(field.design(u, v))
    h = pooled(u, v)
    assert np.max(abs(h - h.T)) < 1e-11
    mineig = float(np.linalg.eigvalsh(h).min())
    assert mineig > -1e-10
    fro = float(np.linalg.norm(h - f) / np.linalg.norm(f))
    table = {}
    for r in (3, 30):
        reg = float(f.trace() / len(f) * r)
        rhs = np.stack([op.marginal(*wk.labels(t[:168], seed)) for seed in rb.SEEDS], 1)
        exact, _ = field.quadratic(f, rhs, reg)
        approx, _ = field.quadratic(h, rhs, reg)
        table[str(r)] = [assess(f, c, reg, w, a) for c, w, a in zip(rhs.T, approx.T, exact.T)]
    print(name, fro, mineig, [np.mean([x["gap"] for x in row]) for row in table.values()])
    return dict(relative=fro, minimum=mineig, trace=float(h.trace()), table=table)


def iterates(k, op, x, y, c, ridge):
    if k == "exact":
        u = op.a.reshape(op.g, op.n, op.t, op.d)
        v = op.b.reshape(op.g, op.n, op.t, op.e)
        f, _ = field.stats(field.design(u, v))
        yield 0, field.quadratic(f, c, ridge)[0]
    else:
        inv = (lambda z: z) if k == "plain" else precondition(op, x, y, ridge)
        if k == "separable":
            yield 0, inv(c)
        else:
            for i, w in krylov(lambda z: product(op, z, ridge), c, inv, max(STEPS)):
                if i in STEPS:
                    yield i, w


def fit(k, raw, train, val, name):
    start = cpu()
    a = features(raw) if name == "bipolar" else raw
    (u, v), sd = field.prepare(*a)
    op = fast.Clock(u[:168], v[:168])
    test = fast.Clock(u[168:], v[168:])
    check = wk.codes(*val)
    x, y = train
    c = op.marginal(x, y)
    ridge = 30 * op.trace() / len(c)
    data = cpu() - start
    vals = []
    for i, w in iterates(k, op, x, y, c, ridge):
        loss = wk.valid(test.score(w), check)
        j = int(np.argmin(loss))
        m = (w * field.MULT[j]).reshape(op.d, op.e) / np.outer(*sd)
        vals.append(
            (
                k if not i else f"{k}_{i}",
                m,
                w,
                dict(temp=j, loss=loss, seconds=cpu() - start, prepare=data),
            )
        )
    return vals


def run(raw, t, name, seed):
    x = [a[:192] for a in raw]
    train = wk.labels(t[:168], seed)
    val = wk.labels(t[168:192], seed + 5000)
    rows = {}
    order = np.random.default_rng(228 + seed).permutation(OPTIONS).tolist()
    for k in order:
        for label, m, w, info in fit(k, x, train, val, name):
            rows[label] = (m, w, info)
    pair = features(raw) if name == "bipolar" else raw
    (a, b), sd = field.prepare(*[v[:168] for v in pair])
    op = fast.Clock(a, b)
    c = op.marginal(*train)
    f, _ = field.stats(field.design(a, b))
    reg = 30 * f.trace() / len(c)
    exact = rows["exact"][1]
    results = {}
    for label, (m, w, info) in rows.items():
        info.update(assess(f, c, reg, w, exact))
        assert np.max(abs(product(op, w, reg) - (f @ w + reg * w))) < 1e-8
        s = field.reapply([v[192:] for v in pair], m)
        info.update(field.totals(s, t[192:]))
        results[label] = info
    print(
        name,
        seed,
        *[
            (k, round(results[k]["gap"], 7), round(np.mean(results[k]["fair"]) / 6, 4))
            for k in ("exact", "plain_4", "pre_4", "pre_16")
        ],
        flush=True,
    )
    return dict(order=order, rows=results, seed=seed)


if __name__ == "__main__":
    torch.set_num_threads(1)
    a, t, _, _ = rb.material()
    for k in OPTIONS:
        fit(k, [v[:192] for v in a], wk.labels(t[:168], 11), wk.labels(t[168:192], 5011), "bipolar")
    for i, seed in enumerate(rb.SEEDS):
        save("krylov_" + str(i), {name: run(a, t, name, seed) for name in wk.PATHS})
    save("krylov_cov", {name: diagnose(a, t, name) for name in wk.PATHS})
