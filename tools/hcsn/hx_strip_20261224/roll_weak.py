"""A weak derivative at the uniform assignment gives the cross moment of a bit-only edit."""

import argparse
from hashlib import sha256
from time import process_time as cpu
import numpy as np
from scipy.special import softmax
from scipy.optimize import minimize
import torch

import roll_bits as rb
import roll_fisher as field
import roll_switch as sw
from roll_decision import save
from roll_dither import WIDTH
from write_bipolar import features

DIRECT = ("full", "observed", "blend", "isotropic", "diagonal", "single")
OPT = ("marginal", "joint")
PATHS = ("raw", "bipolar")


def labels(truth, seed):
    a, b = rb.codes(truth, seed)[:2]
    return a[..., 0], b[..., 0]


def codes(x, y):
    if (
        x.shape != y.shape
        or x.ndim != 2
        or x.shape[1] != 6
        or not (np.abs(x) == 1).all()
        or not (np.abs(y) == 1).all()
        or x.sum(1).any()
        or y.sum(1).any()
    ):
        raise ValueError("six balanced signs per group")
    # Which of the 720 assignments satisfy each destination target?
    grid = sw.orders().reshape(720, 6, 6)
    hit = (np.einsum("pij,gj->gpi", grid, x, optimize=True) * y[:, None, :]) > 0
    assert (hit.sum(1) == 360).all() and (hit.all(2).sum(1) == 36).all()
    return hit


def moments(z, x, y):
    # z is centered along both candidate axes. No hidden index pairs enter the solve.
    g, n, _, d = z.shape
    assert n == 6
    b = np.einsum("gijd,gj->gid", z, x, optimize=True).reshape(-1, d)
    c = b.T @ y.ravel() * ((n - 1) / (n * g))
    h = b.T @ b / (g * n)
    return c, h


def reduced(u, v, x, y):
    # Only one pooled motion sequence per group is needed for these two moments.
    m = np.einsum("gjte,gj->gte", v, x, optimize=True)
    b = (np.einsum("gitd,gte->gide", u, m, optimize=True) / u.shape[2]).reshape(len(u) * 6, -1)
    return (b.T @ y.ravel()) * (5 / (6 * len(u))), b.T @ b / (6 * len(u))


def objective(w, z, ok, ridge):
    # Full compatible-set event or average of marginal negative log probabilities.
    score = field.mm(z, w).reshape(len(z), -1) @ sw.orders().T
    p = softmax(score, axis=1)
    prob = np.einsum("gp,gpi->gi", p, ok, optimize=False)
    if prob.min() < 1e-70:
        from scipy.special import logsumexp

        z1 = np.where(ok, score[:, :, None], -np.inf)
        total = logsumexp(score, axis=1)
        loss = float((total[:, None] - logsumexp(z1, axis=1)).mean())
        pred = softmax(z1, axis=1).mean(-1)
    else:
        loss = float(-np.log(prob).mean())
        pred = p * np.einsum("gpi,gi->gp", ok, 1 / prob, optimize=False) / prob.shape[1]
    err = (p - pred) @ sw.orders()
    grad = z.reshape(-1, len(w)).T @ err.ravel() / len(z)
    return loss + 0.5 * ridge * float(w @ w), grad + ridge * w


def valid(scores, ok):
    # Stable reference fallback for nearly impossible predictions.
    raw = scores.reshape(len(scores), -1) @ sw.orders().T
    out = []
    for alpha in field.MULT:
        p = softmax(raw * alpha, axis=1)
        prob = np.einsum("gp,gpi->gi", p, ok, optimize=False)
        if prob.min() < 1e-70:
            from scipy.special import logsumexp

            v = alpha * raw
            out.append(
                float(
                    (
                        logsumexp(v, axis=1)[:, None]
                        - logsumexp(np.where(ok, v[:, :, None], -np.inf), axis=1)
                    ).mean()
                )
            )
        else:
            out.append(float(-np.log(prob).mean()))
    return out


def guarantee(z, x, y, w, c):
    n = 6
    length = 1 + 2 * WIDTH
    b = field.mm(z, w).reshape(len(z), 36) @ sw.orders().T
    utility = ((x[:, None, :] * y[:, :, None]).reshape(len(x), 36) @ sw.orders().T) / (
        2 * n * length
    )
    derivative = float(c @ w) / (2 * length * (n - 1) ** 2)
    exact = float((utility * (b - b.mean(1, keepdims=True))).mean())
    assert abs(exact - derivative) < 1e-10 * max(1, abs(derivative)) and derivative > 0
    limit = float((np.ptp(b, axis=1) ** 2).mean() / (4 * length))
    eta = min(1.0, derivative / limit)
    min_gain = eta * derivative - 0.5 * limit * eta**2

    def gain(step):
        return float(((softmax(b * step, axis=1) - 1 / 720) * utility).sum(1).mean())

    change = gain(eta)
    assert change >= min_gain - 1e-12
    return dict(slope=derivative, step=eta, lower=min_gain, achieved=change, full=gain(1.0))


def fit(name, z, c, h, f, train, v, check):
    d = len(c)
    start = cpu()
    if name in OPT:
        mask = train if name == "marginal" else train.all(2, keepdims=True)
        # Joint event Hessian need not be positive. Match units of feature regularization.
        scale = f.trace() / d * (1 / 25 if name == "marginal" else 1 / 5)
    else:
        matrix = {"full": f, "observed": h, "single": h, "diagonal": h, "isotropic": h}.get(name)
        if name == "blend":
            matrix = 0.5 * (h + f * (h.trace() / f.trace()))
        scale = matrix.trace() / d
    rows = []
    best = None
    for i, r in enumerate(field.RIDGE):
        if name == "single" and r != 3:
            continue
        reg = scale * r
        tic = cpu()
        if name in OPT:
            res = minimize(
                objective,
                np.zeros(d),
                args=(z, mask, reg),
                method="L-BFGS-B",
                jac=True,
                options=dict(maxiter=20, ftol=1e-12, gtol=1e-9),
            )
            assert res.status in (0, 1)
            w = res.x
            item = dict(iterations=int(res.nit), calls=int(res.nfev), train=float(res.fun))
        elif name in ("isotropic", "diagonal"):
            w = c / ((scale if name == "isotropic" else np.diag(matrix)) + reg)
            item = {}
        else:
            w, e = field.quadratic(matrix, c, reg)
            item = dict(residual=e)
        item.update(ridge=i, solve=cpu() - tic)
        cost = valid(field.mm(v, w), check)
        j = int(np.argmin(cost))
        item["loss"] = cost
        rows.append(item)
        if best is None or cost[j] < best[0]:
            best = (cost[j], i, j, w * field.MULT[j])
    val, i, j, w = best
    return w, dict(seconds=cpu() - start, sweep=rows, selection=[i, j], val=val)


def study(i, name, a, t):
    seed = rb.SEEDS[i]
    x, y = labels(t[:168], seed)
    check = codes(*labels(t[168:192], seed + 5000))
    mask = codes(x, y)
    start = cpu()
    raw = features(a) if name == "bipolar" else a
    encoding = cpu() - start
    start = cpu()
    (u, v), sd = field.prepare(*[z[:192] for z in raw])
    prepared = cpu() - start
    start = cpu()
    val = field.design(u[168:], v[168:])
    validation = cpu() - start
    start = cpu()
    c, h = reduced(u[:168], v[:168], x, y)
    short = cpu() - start
    start = cpu()
    z = field.design(u[:168], v[:168])
    design = cpu() - start
    start = cpu()
    f, _ = field.stats(z)
    fisher = cpu() - start
    a1, a2 = moments(z, x, y)
    diff = [float(abs(a1 - c).max()), float(abs(a2 - h).max())]
    assert max(diff) < 1e-8
    raw_c = (
        z.reshape(-1, z.shape[-1]).T
        @ (x[:, None, :] == y[:, :, None]).ravel().astype(float)
        * (5 / (3 * len(x)))
    )
    assert np.max(abs(raw_c - c)) < 1e-9
    tms = dict(
        encoding=encoding,
        prepared=prepared,
        validation=validation,
        reduced=short,
        design=design,
        fisher=fisher,
    )
    weights = {}
    for method in (*DIRECT, *OPT):
        w, info = fit(method, z, c, h, f, mask, val, check)
        if method in DIRECT:
            info["safe"] = guarantee(z, x, y, w, c)
        weights[method] = (w, info)
    # Recompute the legacy moment fit for its weights, independent of the external split.
    legacy, _ = rb.simultaneous(z, val, rb.codes(t[:168], seed), rb.codes(t[168:192], seed + 5000))
    old, prev = legacy["corrected"]
    err = float(abs(old - weights["full"][0]).max())
    assert err < 1e-9 and weights["full"][1]["selection"] == prev["selection"]
    cache = []
    for method, (w, info) in weights.items():
        matrix = w.reshape(36, 32) / np.outer(*sd)
        cache.append(matrix)
        info["digest"] = sha256(matrix.tobytes()).hexdigest()
        test = field.reapply([v[192:] for v in raw], matrix)
        info.update(field.totals(test, t[192:]))
        print(
            seed,
            name,
            method,
            info["selection"],
            float(np.mean(info["fair"]) / 6),
            info["seconds"],
            flush=True,
        )
    np.save(f"roll_cache/weak_{name}_{i}.npy", np.stack(cache), allow_pickle=False)
    return dict(
        seed=seed, rows={k: a[1] for k, a in weights.items()}, diff=diff, old=err, times=tms
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("index", type=int, choices=range(5))
    i = p.parse_args().index
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    a, t, g, _ = rb.material()
    assert (g[:168] == 0).all() and (g[168:192] == 1).all() and (g[192:] > 1).all()
    save(f"weak_{i}", {name: study(i, name, a, t) for name in PATHS})
