"""Direct programming of HX input and recurrent matrices. See EDIT_ZH.md.

Run python3 trajectory_edit.py to regenerate the measurements. Hidden and
readout matrices use linear algebra. Only a scalar temperature is searched.
"""

import json
from pathlib import Path
from time import perf_counter

import numpy as np
from scipy.linalg import block_diag, eigh, null_space
from scipy.optimize import minimize_scalar
from scipy.special import logsumexp
from sklearn.datasets import load_digits
from threadpoolctl import threadpool_limits

import flow


D, DT, RHO, ALPHA = 0.32, 0.38, 0.35, 2.6
GAIN, ETA = 0.45 * DT, 1 - 0.4 * DT
WIDTH = 16


def anchor():
    c, p, dc, dp = flow.forces(np.array([D]))
    slope = 1 - DT * (1 + 0.8 * dc[0] + 0.65 * dp[0])
    feedback = 0.4 * DT * 0.65 * dp[0]
    return c[0], p[0], slope, feedback


def previous(values):
    return np.concatenate((np.zeros_like(values[:, :1]), values[:, :-1]), axis=1)


def keys(X, wire):
    """All rows send the previous message only, starting with zero."""
    K = np.concatenate((X, previous(wire), np.ones_like(X[:, :, :1])), axis=-1)
    return K.reshape(-1, K.shape[-1])


def inverse(X, wire):
    """Recover pre-tanh targets from complete log-boundary traces."""
    c0, p0, _, _ = anchor()
    v = (wire - RHO * previous(wire)) / ALPHA
    vprev = previous(v)
    c, p, *_ = flow.forces(D + vprev)
    risk = 0.65 * (p - p0)
    adapt = np.zeros_like(v)
    for t in range(1, wire.shape[1]):
        adapt[:, t] = ETA * adapt[:, t - 1] + DT * 0.4 * risk[:, t - 1]
    u = (v - vprev) / DT + vprev + 0.8 * (c - c0) + risk - adapt
    peak = float(np.max(np.abs(u)) / 0.45)
    if not np.isfinite(peak) or peak >= 1.0:
        raise ValueError(f"Unreachable trace. Maximum normalized drive {peak}")
    return keys(X, wire), np.arctanh(u / 0.45).reshape(-1, v.shape[-1]), peak


def stacked(params):
    return np.vstack([params["win"], params["w"], params["b"]])


def replace_hidden(params, theta):
    d = params["win"].shape[0]
    return dict(params, win=theta[:d], w=theta[d:-1], b=theta[-1])


def edit(theta, K, targets, keep, ridge, anchors=None):
    """Minimize forced residual subject to zero change on protected keys."""
    if ridge < 0:
        raise ValueError("Negative ridge")
    U = null_space(keep, rcond=1e-11) if len(keep) else np.eye(len(theta))
    if not U.shape[1]:
        return theta.copy(), 0, 0
    if anchors is not None:
        # Minimum weighted edit among forced least-squares minimizers.
        H = anchors @ U
        L = np.linalg.cholesky(H.T @ H / len(H) + 1e-5 * np.eye(U.shape[1]))
        U = np.linalg.solve(L, U.T).T
    A = K @ U
    R = targets - K @ theta
    if ridge > 0:
        # Tikhonov penalty on the update, normalized by observed key RMS.
        scale = np.maximum(np.sqrt(np.mean(K**2, axis=0)), 1e-4)
        extra = np.sqrt(ridge * len(K)) * scale[:, None] * U
        A = np.vstack((A, extra))
        R = np.vstack((R, np.zeros((len(theta), theta.shape[1]))))
    # A may be zero up to null-space roundoff. A purely relative
    # cutoff on A would invert arbitrarily small numerical artifacts.
    left, s, right = np.linalg.svd(A, full_matrices=False)
    live = s > 1e-10 * np.linalg.norm(K)
    delta = right[live].T @ ((left[:, live].T @ R) / s[live, None])
    return theta + U @ delta, U.shape[1], int(live.sum())


def pole_modes(steps):
    """Realize conjugate poles and derive their linear readout filters."""
    _, _, slope, feedback = anchor()
    for radius in (0.70, 0.95):
        for angle in (np.arange(steps) + 0.5) * np.pi / steps:
            z = radius * np.exp(1j * angle)
            w = (z - slope - DT * feedback / (z - ETA)) * (z - RHO) / (GAIN * ALPHA * z)
            A = np.array([[slope, DT, GAIN * w], [feedback, ETA, 0.0],
                          [ALPHA * slope, ALPHA * DT, RHO + ALPHA * GAIN * w]])
            poles = np.linalg.eigvals(A)
            if np.min(np.abs(poles - z)) > 1e-10:
                raise ArithmeticError("Incorrect closed-loop pole")
            if np.max(np.abs(poles)) >= 1:
                continue
            state = np.array([GAIN, 0, ALPHA * GAIN])
            impulse = []
            for _ in range(steps):
                impulse.append(state[2])
                state = A @ state
            taps = np.array(impulse)
            taps = np.column_stack([taps.cumsum() / steps, taps])[::-1]
            F = np.column_stack((taps.real, taps.imag))
            Q = np.linalg.qr(F)[0]
            W = np.array([[w.real, w.imag], [-w.imag, w.real]])
            yield Q, W, [float(radius), float(angle), float(max(abs(poles)))]


def synthesize(X, Y):
    """Greedy grouped least squares in the sample covariance metric."""
    n, steps, d = X.shape
    Z = X.reshape(n, -1)
    Z = Z - Z.mean(0)
    gram, cross = Z.T @ Z / n, Z.T @ Y / n
    modes = [(np.kron(Q, np.eye(d)).reshape(d * steps, 4, d), W, info)
             for Q, W, info in pole_modes(steps)]
    basis = np.empty((d * steps, 0))
    incoming, blocks, choices = [], [], []
    for _ in range(WIDTH // 2):
        C = gram @ basis
        residual = gram - C @ np.linalg.solve(basis.T @ C + 0.001 * np.eye(basis.shape[1]), C.T)
        R = cross - C @ np.linalg.solve(basis.T @ C + 0.001 * np.eye(basis.shape[1]), basis.T @ cross)
        best = None
        for B, W, info in modes:
            Bflat = B.reshape(d * steps, -1)
            J = (Bflat.T @ R).reshape(4, d, -1)
            cov = (Bflat.T @ residual @ Bflat).reshape(4, d, 4, d)
            _, vectors = eigh(np.einsum("ijk,ilk->jl", J, J),
                              np.einsum("ijik->jk", cov) + 0.004 * np.eye(d))
            b = vectors[:, -1]
            b /= np.linalg.norm(b)
            candidate = B @ b
            M = candidate.T @ R
            T = candidate.T @ residual @ candidate + 0.001 * np.eye(4)
            score = np.sum(M * np.linalg.solve(T, M))
            if best is None or score > best[0]:
                best = (score, b, candidate, W, info)
        if best is None:
            raise ArithmeticError("No stable linear mode")
        _, b, candidate, W, info = best
        basis = np.column_stack((basis, candidate))
        incoming.extend((b, np.zeros_like(b)))
        blocks.append(W)
        choices.append(info)
    return np.column_stack(incoming), block_diag(*blocks), choices


def linear_teacher(X, win, w):
    """Actual tangent rollout, including the receiver and adaptation."""
    _, _, slope, feedback = anchor()
    m = v = a = np.zeros((len(X), len(w)))
    wire = []
    for t in range(X.shape[1]):
        u = X[:, t] @ win + m @ w
        v, a = slope * v + DT * a + GAIN * u, feedback * v + ETA * a
        m = RHO * m + ALPHA * v
        wire.append(m)
    return np.stack(wire, axis=1)


def evaluate(logits, y):
    ce = logsumexp(logits, axis=1) - logits[np.arange(len(y)), y]
    return dict(ce=float(ce.mean()), acc=float(np.mean(logits.argmax(1) == y)))


def calibrate(F, Y, valid, labels):
    """Ridge regression and one scalar temperature chosen on validation."""
    std, mean = F.std(0) + 1e-10, F.mean(0)
    Z = (F - mean) / std
    weight = np.linalg.solve(Z.T @ Z + 0.001 * len(Z) * np.eye(Z.shape[1]), Z.T @ Y) / std[:, None]
    bias = Y.mean(0) - mean @ weight
    pred = valid @ weight + bias
    best = minimize_scalar(lambda s: evaluate(s * pred, labels)["ce"],
                           bounds=(0, 100), method="bounded")
    return weight * best.x, bias * best.x, evaluate(best.x * pred, labels)


def wire_of(params, X):
    return flow.run("hx", params, X)[3]["wire"]


def rms(A):
    return float(np.sqrt(np.mean(A**2)))


def diagnose(X):
    """Fit from measured messages, then test protected traces and conflicts."""
    rng = np.random.default_rng(617)
    p = flow.init("hx", X.shape[2], WIDTH, 10, rng)
    target = flow.init("hx", X.shape[2], WIDTH, 10, rng)
    x = X[rng.permutation(len(X))[:128]]
    saturated = wire_of(target, x)
    K, Z, peak = inverse(x[:32], saturated[:32])
    raw, *_ = edit(stacked(p), K, Z, [], 0)
    stress = dict(peak=peak, weights_max=float(abs(raw - stacked(target)).max()),
                  unseen_max=float(abs(wire_of(replace_hidden(p, raw), x[32:]) - saturated[32:]).max()))
    p["win"] *= 0.125
    target["win"] *= 0.125
    old, desired = wire_of(p, x), wire_of(target, x)
    K, Z, peak = inverse(x[:32], desired[:32])
    solved, _, rank = edit(stacked(p), K, Z, [], 0)
    p2 = replace_hidden(p, solved)
    recovery = dict(rank=rank, peak=peak, condition=float(np.linalg.cond(K)),
                    weights_max=float(abs(solved - stacked(target)).max()),
                    unseen_max=float(abs(wire_of(p2, x[32:]) - desired[32:]).max()))
    if rank != K.shape[1] or max(recovery["weights_max"], recovery["unseen_max"]) > 1e-7:
        raise AssertionError(recovery)
    errors = []
    for noise in [1e-8, 1e-5, 1e-3]:
        K, Z, _ = inverse(x[:32], desired[:32] + noise * rng.normal(size=desired[:32].shape))
        perturbed, *_ = edit(stacked(p), K, Z, [], 0)
        errors.append(dict(noise=noise, weights_rms=rms(perturbed - stacked(target)),
                           unseen_rms=rms(wire_of(replace_hidden(p, perturbed), x[32:]) - desired[32:])))
    K, Z, _ = inverse(x[:1], desired[:1])
    preservation = []
    for count in [0, 1, 2, 3, 4, 8, 32]:
        protected = slice(1, 1 + count)
        keep = keys(x[protected], old[protected])
        solution, available, rank = edit(stacked(p), K, Z, keep, 0)
        after = wire_of(replace_hidden(p, solution), x)
        drift = float(abs(after[protected] - old[protected]).max()) if count else 0.0
        item = dict(protected=count, free_directions=available, edit_rank=rank,
                    forced_rms=rms(K @ solution - Z), update_rms=rms(solution - stacked(p)),
                    protected_max=drift, target_rms=rms(after[0] - desired[0]),
                    other_rms=rms(after[80:] - old[80:]))
        anchors = keys(x[33:80], old[33:80])
        weighted, *_ = edit(stacked(p), K, Z, keep, 0, anchors)
        new = wire_of(replace_hidden(p, weighted), x)
        item.update(weighted_protected_max=float(abs(new[protected] - old[protected]).max()) if count else 0.,
                    weighted_target_rms=rms(new[0] - desired[0]),
                    weighted_other_rms=rms(new[80:] - old[80:]))
        if max(drift, item["weighted_protected_max"]) > 1e-8:
            raise AssertionError(item)
        if rank == len(K) and max(item["target_rms"], item["weighted_target_rms"]) > 1e-8:
            raise AssertionError(item)
        preservation.append(item)
    try:
        inverse(x[:1], np.full_like(old[:1], 3))
    except ValueError:
        pass
    else:
        raise AssertionError("Impossible drive was accepted")
    return dict(recovery=recovery, near_saturation=stress, noise=errors, local_edit=preservation)


def fit(kind, seed, X, Y, valid, labels):
    """Fit on X, select by validation CE. Test rows are unavailable here."""
    init = flow.init("hx", X.shape[2], WIDTH, Y.shape[1], np.random.default_rng(seed))
    if kind == "flat":
        out, bias, metric = calibrate(X.reshape(len(X), -1), Y,
                                      valid.reshape(len(valid), -1), labels)
        return dict(out=out, bias=bias), dict(valid=metric)
    if kind == "random":
        train = flow.run("hx", init, X)[1]
        dev = flow.run("hx", init, valid)[1]
        out, bias, metric = calibrate(train, Y, dev, labels)
        return dict(init, out=out, bias=bias), dict(valid=metric)
    if kind not in ("poles", "inverse", "shuffled"):
        raise ValueError(kind)
    guide = np.random.default_rng(83).permutation(Y) if kind == "shuffled" else Y
    win, w, choices = synthesize(X, guide)
    wire = linear_teacher(X, win, w)
    winner, best_ce, records = None, np.inf, []
    for scale in [0.005, 0.02, 0.04, 0.08, 0.2]:
        params = dict(init, win=scale * win, w=w)
        theta = stacked(params)
        target = scale * wire
        record = dict(scale=scale)
        records.append(record)
        if kind == "inverse":
            try:
                K, Z, peak = inverse(X, target)
            except ValueError as exc:
                record["rejected"] = str(exc)
                continue
            candidate, _, rank = edit(theta, K, Z, [], 0.01)
            params = replace_hidden(params, candidate)
            record.update(peak=peak, rank=rank, before=rms(K @ theta - Z),
                          after=rms(K @ candidate - Z), weight_change=rms(candidate - theta))
        _, F, _, stats = flow.run("hx", params, X)
        V = flow.run("hx", params, valid)[1]
        out, bias, metric = calibrate(F, Y, V, labels)
        record.update(valid=metric, train_relative_wire_rms=rms(stats["wire"] - target) / rms(target),
                      out_norm=float(np.linalg.norm(out)))
        record["out_max"] = float(abs(out).max())
        if record["out_max"] > float(np.finfo(np.float16).max):
            record["rejected"] = "Readout exceeds binary16 finite range"
            continue
        if metric["ce"] < best_ce:
            best_ce = metric["ce"]
            winner = (dict(params, out=out, bias=bias), record)
    if winner is None:
        raise ArithmeticError("No reachable candidate")
    params, selected = winner
    return params, dict(choices=choices, scale=selected["scale"], valid=selected["valid"], trials=records)


def scores(params, X):
    if "win" not in params:
        return X.reshape(len(X), -1) @ params["out"] + params["bias"]
    return flow.run("hx", params, X)[0]


def test_once(params, X, y):
    logits = scores(params, X)
    out = evaluate(logits, y)
    out.update(correct=np.packbits(logits.argmax(1) == y).tobytes().hex(), n=len(y))
    if "win" not in params:
        return out
    stats = flow.run("hx", params, X)[3]
    exact = flow.run("hx", params, X, kernel=flow.exact)[0]
    linear = flow.run("linear", params, X)[0]
    blank = []
    for j in range(X.shape[1]):
        damage = X.copy()
        damage[:, j] = 0
        blank.append(evaluate(scores(params, damage), y)["acc"])
    out.update(blank_one=blank, linear=evaluate(linear, y),
               exact_change=int(np.sum(exact.argmax(1) != logits.argmax(1))),
               exact_max=float(abs(exact-logits).max()))
    out.update(crossing=stats["down_per_cell_step"], low=stats["low"], high=stats["high"])
    formats = {}
    for dtype in [np.float32, np.float16]:
        rounded = {k: v.astype(dtype).astype(float) for k, v in params.items()}
        q = flow.run("hx", rounded, X)[0]
        formats[dtype.__name__] = dict(evaluate(q, y), logit_rms=rms(q - logits))
    out["weight_roundtrip"] = formats
    return out


def digits_report():
    data = load_digits()
    y, x = data.target, data.images
    n, split = 3 * len(y) // 5, 4 * len(y) // 5
    x = (x - x[:n].mean((0, 1))) / (x[:n].std((0, 1)) + 1e-6)
    train = x[:n], np.eye(10)[y[:n]], x[n:split], y[n:split]
    results = dict(splits=[n, split-n, len(y)-split], diagnostics=diagnose(x[:n]))
    runs = [("flat", 13), ("shuffled", 13), ("poles", 13), ("inverse", 13)]
    runs.extend(("random", seed) for seed in (13, 41, 97, 211, 373))
    models, timing = {}, {r: [] for r in runs}
    totals = {r: [] for r in runs}
    rng = np.random.default_rng(883)
    for i in range(6):
        for j in rng.permutation(len(runs)):
            r = runs[j]
            start = perf_counter()
            params, metrics = fit(*r, *train)
            elapsed = perf_counter() - start
            scores(params, x[n:split])
            scores(params, x[split:])
            total = perf_counter() - start
            if i > 0:
                timing[r].append(elapsed)
                totals[r].append(total)
            models[r] = (params, metrics)
    for r in runs:
        params, metrics = models[r]
        name = r[0] if r[0] != "random" else f"random_{r[1]}"
        results[name] = dict(metrics, parameters=sum(v.size for v in params.values()),
                             fit_seconds=timing[r], median_seconds=float(np.median(timing[r])),
                             total_seconds=totals[r], median_total=float(np.median(totals[r])),
                             test=test_once(params, x[split:], y[split:]))
        if name == "inverse":
            results[name]["weights"] = {k: v.tolist() for k, v in params.items()}
    return results


if __name__ == "__main__":
    with threadpool_limits(limits=1):
        report = digits_report()
    output = Path(__file__).with_name("trajectory_results.json")
    output.write_text(json.dumps(report, allow_nan=False, indent=2) + "\n", encoding="utf-8")
