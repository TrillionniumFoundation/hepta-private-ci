"""Archive-only audit after all workers exit. No feedback to any client."""
from hashlib import sha256

import numpy as np

from ..online import metrics, soft
from ..runtime.worker import HEADER, K, N, check, floats


def network(mode, t, cut):
    edges = np.zeros((N, N), dtype=int)
    eye = np.eye(N)
    if not t or mode == "self":
        return eye, edges, 0
    degree = dict(periodic=7, ring=2, butterfly=1, random=1, dense=7)[mode]
    if mode != "dense":
        total = 98 // degree
        activation = {(112 * r + total - 1) // total: r for r in range(1, total + 1)}
        if t not in activation:
            return eye, edges, 0
        r = activation[t]
        if mode == "random":
            offset = int(np.random.default_rng(2412267 + r).integers(1, N))
        if mode == "butterfly":
            offset = 2 ** ((r - 1) % 3)
    for i in range(N):
        for j in range(i):
            if cut and 33 <= t < 65 and i >= 4 > j:
                continue
            if mode == "ring" and i - j not in (1, 7):
                continue
            if mode in ("butterfly", "random") and i ^ j != offset:
                continue
            edges[i, j] = edges[j, i] = 1
    denom = degree + 1
    return eye + (edges - np.diag(edges.sum(axis=1))) / denom, edges, degree


def project(z):
    # Active-set version independent of the client's sorted threshold.
    active = np.ones(K, dtype=bool)
    for _ in range(K):
        shift = (z[active].sum() - 1) / active.sum()
        remove = active & (z < shift)
        if not remove.any():
            return np.maximum(z - shift, 0.)
        active[remove] = False
    raise AssertionError("empty support")


def rms(rows):
    return np.linalg.norm(rows) / np.sqrt(N)


def audit(tasks, mode, cut, output):
    observed, digests, count, fixture = output
    base, trust = np.zeros((N, K)), np.zeros((N, 2))
    z = previous = soft(base)
    fingerprints = [sha256() for _ in range(N)]
    scores = np.full((len(tasks), N, 3, 2), np.nan)
    frames = np.zeros((N, N), dtype=int)
    products = np.empty((0, N, N))
    log = []
    mean_error = max_delta = 0.
    exact = tenth = None
    negative = 0
    for t, batch in enumerate(tasks):
        w, edges, degree = network(mode, t, cut)
        frames += edges
        local = soft(base)
        delta = local - previous
        previous = local
        outgoing = z + delta
        expected = w @ outgoing
        # Reproduce each worker's deterministic summation order for the byte check.
        z = np.empty_like(outgoing)
        for i in range(N):
            num = (degree + 1 - int(edges[i].sum())) * outgoing[i]
            for j in np.flatnonzero(edges[i]):
                num += outgoing[j]
            z[i] = local[i] if mode == "self" else num / (degree + 1)
            fingerprints[i].update(floats(z[i]))
        check(np.max(np.abs(z - expected)) < 1e-12, "mix matrix")
        mean = local.mean(axis=0)
        mean_error = max(mean_error, np.max(np.abs(z.mean(axis=0) - mean)))
        projected = np.stack([project(row) for row in z])
        negative += int((z < -1e-12).any(axis=1).sum())
        actual, readout = rms(z - mean), rms(projected - mean)
        products = np.concatenate((w @ products, w[None, :, :]), axis=0)
        norm = np.linalg.svd(products - 1 / N, compute_uv=False)[:, 0]
        drift = rms(delta - delta.mean(axis=0))
        certificate = float(norm @ np.asarray([r[0] for r in log] + [drift]))
        check(readout <= actual + 1e-12 and actual <= certificate + 1e-12, "tracking bound")
        if t >= 65:
            if tenth is None and norm[65] <= .1 + 1e-12:
                tenth = t
            if exact is None and norm[65] <= 1e-12:
                exact = t
        log.append((drift, actual, readout, certificate, int(edges.sum())))
        share = soft(trust)
        for i, (x, y) in enumerate(batch):
            estimates = np.column_stack((x @ local[i], x @ projected[i]))
            reference = np.column_stack((estimates, estimates @ share[i]))
            values = observed[t][i]
            check(np.isfinite(values).all() and ((values >= -1e-12) & (values <= 1 + 1e-12)).all(),
                  "probabilities")
            if len(y):
                max_delta = max(max_delta, np.max(np.abs(reference - values)))
                scores[t, i] = [metrics(p, y) for p in values.T]
                base[i] += ((x - y[:, None])**2).mean(axis=0)
                trust[i] += ((estimates - y[:, None])**2).mean(axis=0)
    check([h.digest() for h in fingerprints] == digests, "signed trajectory digest mismatch")
    check(np.array_equal(frames, count), "traffic mismatch")
    check(max_delta < 1e-12 and mean_error < 1e-12, "prediction or mean")
    cumulative = np.nansum(scores[:, :, :, 0], axis=0)
    regret = float(np.max(cumulative[:, 2] - cumulative[:, :2].min(axis=1)))
    check(regret <= 2 * np.log(2) + 1e-10, "adaptive bound")
    table = np.asarray(log)
    phases = {}
    for name, left, right in (("before", 0, 33), ("partition", 33, 65),
                              ("reconnect", 65, 73), ("later", 73, len(log))):
        window = table[left:right]
        if len(window):
            vals = window.mean(axis=0)
            phases[name] = dict(drift=float(vals[0]), rms=float(vals[1]), projected=float(vals[2]),
                                upper=float(vals[3]), frames=int(window[:, 4].sum()))
    total = int(frames.sum())
    report = dict(frames=total, payload=total * K * 8, exchange=total * (K * 8 + HEADER.size),
                  fixture=fixture, max_mean_error=float(mean_error), max_forecast_error=float(max_delta),
                  negative_states=negative, recovery_exact_tick=exact, recovery_tenth_tick=tenth,
                  max_regret=regret, phases=phases, signed_trajectory_match=True)
    return scores, report
