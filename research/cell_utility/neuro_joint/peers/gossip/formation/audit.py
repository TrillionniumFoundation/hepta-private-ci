"""Check the decision graph, direct forecasts, counters and state trajectories offline."""
from hashlib import sha256

import numpy as np

from .choose import BOUNDARY, STOP, assignment, choose, pack
from ..order_study import cycles, project_all
from ..verify import project
from ...online import metrics, soft
from ...runtime.worker import HEADER, K, N, check, floats


def advance(total, batch):
    for i, (x, y) in enumerate(batch):
        if len(y):
            total[i] += ((x - y[:, None])**2).mean(axis=0)


def prefix(tasks):
    loss = np.zeros((N, K))
    for batch in tasks[:BOUNDARY]:
        advance(loss, batch)
    return loss


def edges(ring):
    if ring is None:
        return frozenset()
    return frozenset(tuple(sorted((ring[i - 1], ring[i]))) for i in range(N))


def quantization_check(raw, quantized, chosen):
    """Post hoc sensitivity only. Never an input to the live coordinator."""
    if chosen is None:
        return None
    beta, epsilon = .5 * BOUNDARY, .5 / 65535
    def table(mean):
        p = soft(BOUNDARY * mean)
        difference = mean[:, None, :] - mean[None, :, :]
        posterior = p[None, :, :] - p[:, None, :]
        distance = (difference * posterior).sum(axis=-1)
        radius = 2 * epsilon * np.abs(posterior).sum(axis=-1) + (
            beta * epsilon * (np.ptp(difference, axis=-1) + 4 * epsilon))
        return distance, radius
    truth, _ = table(raw)
    estimate, bound = table(quantized)
    original = edges(chosen)
    margins, gaps = [], []
    for candidate in cycles()[0]:
        alternative = edges(candidate)
        if alternative == original:
            continue
        only = alternative - original
        removed = original - alternative
        def gap(values):
            return sum(values[e] for e in only) - sum(values[e] for e in removed)
        gaps.append(gap(truth))
        margins.append(gap(estimate) - sum(bound[e] for e in original ^ alternative))
    return dict(exact_gap=float(min(gaps)), worst_adjusted_margin=float(min(margins)),
                same_unique_optimum=bool(min(gaps) > 1e-12))


def selection(tasks):
    loss = prefix(tasks)
    raw = [pack(row) for row in loss]
    ring, report = choose(raw)
    quantized = np.stack([np.frombuffer(packet, dtype="<u2") for packet in raw]) / 65535.
    report["max_loss_error"] = float(np.max(np.abs(quantized - loss / BOUNDARY)))
    rng = np.random.default_rng(2412267)
    for _ in range(16):
        ids = rng.permutation(N)
        renamed, _ = choose([raw[i] for i in ids])
        restored = None if renamed is None else tuple(int(ids[i]) for i in renamed)
        check(edges(ring) == edges(restored), "renaming dependence")
    report["renamings"] = 16
    report["posthoc_quantization"] = quantization_check(loss / BOUNDARY, quantized, ring)
    return ring, report


def routes(mode, ring):
    if mode == "self" or (mode == "learned" and ring is None):
        return [() for _ in range(N)], set()
    if mode == "periodic":
        return [tuple(j for j in range(N) if j != i) for i in range(N)], set(range(57, 113, 8))
    active = tuple(range(N)) if mode == "original" else ring
    return [tuple(assignment(active, i)) for i in range(N)], {
        57 + (r * 7) // 3 for r in range(24)}


def verify_live(tasks, mode, ring, output):
    predictions, sent, hashes, fixture = output
    peers, dates = routes(mode, ring)
    costs = np.zeros((N, K))
    trust = np.zeros((N, 2))
    digests = [sha256() for _ in range(N)]
    scores = np.full((STOP - BOUNDARY, N, 2), np.nan)
    max_error = 0.
    for t, batch in enumerate(tasks):
        local = soft(costs)
        if t <= BOUNDARY or not dates:
            z = local.copy()
        else:
            z = z + (local - previous)
        if t in dates:
            prior = z.copy()
            for i in range(N):
                for neighbor in peers[i]:
                    z[i] += prior[neighbor]
                z[i] /= len(peers[i]) + 1
        previous = local
        check(np.max(np.abs(z.mean(axis=0) - local.mean(axis=0))) < 1e-12, "mean drift")
        mix = soft(trust)
        for i, (x, y) in enumerate(batch):
            digests[i].update(floats(z[i]))
            if len(y):
                p = np.column_stack((x @ local[i], x @ project(z[i])))
                q = np.column_stack((p, p @ mix[i]))
                evidence = predictions[t][i]
                check(np.isfinite(evidence).all(), "non-finite forecast")
                max_error = max(max_error, float(np.max(np.abs(evidence - q))))
                if t >= BOUNDARY:
                    trust[i] += ((p - y[:, None])**2).mean(axis=0)
                    scores[t - BOUNDARY, i] = metrics(evidence[:, 2], y)
        advance(costs, batch)
    check(max_error < 1e-12 and [h.digest() for h in digests] == hashes, "live audit")
    desired = np.array([[len(dates) if j in peers[i] else 0 for j in range(N)] for i in range(N)])
    check(np.array_equal(sent, desired), "actual topology differs")
    selection_bytes = N * (2 * HEADER.size + 24 + 2) if mode == "learned" else 0
    direct = int(sent.sum()) * (HEADER.size + K * 8)
    check(selection_bytes + direct <= 45080, "message budget")
    return scores, dict(direct=direct, frames=int(sent.sum()), coordination=selection_bytes,
                        exchange=direct + selection_bytes, fixture=fixture, max_error=max_error,
                        trajectory_match=True)


def enumerate_rings(tasks, ring, live):
    order, crossed, _ = cycles()
    selected = next((i for i, route in enumerate(order) if edges(route) == edges(ring)), None)
    target = {0: ["original"]}
    if selected is not None:
        target.setdefault(selected, []).append("learned")
    row = np.arange(len(order))[:, None]
    base = prefix(tasks)
    previous = soft(base)
    z = np.broadcast_to(previous, (len(order), N, K)).copy()
    trust = np.zeros((len(order), N, 2))
    scores = np.full((len(order), STOP - BOUNDARY, N, 2), np.nan)
    error = 0.
    for t in range(BOUNDARY, STOP):
        local = soft(base)
        z += local - previous
        previous = local
        if t in {57 + (56 * r) // 24 for r in range(24)}:
            ordered = z[row, order]
            z[row, order] = (ordered + np.roll(ordered, 1, 1) + np.roll(ordered, -1, 1)) / 3.
        bank = project_all(z)
        weights = soft(trust.reshape(-1, 2)).reshape(trust.shape)
        for i, (x, y) in enumerate(tasks[t]):
            if not len(y):
                continue
            own = x @ local[i]
            peer = bank[:, i] @ x.T
            blend = weights[:, i, 0:1] * own + weights[:, i, 1:2] * peer
            for idx, names in target.items():
                for name in names:
                    expected = live[name][0][t][i][:, 2]
                    error = max(error, float(np.max(np.abs(blend[idx] - expected))))
            correct = ((blend > .5 + 1e-12) & (y == 1)) | ((blend < .5 - 1e-12) & (y == 0))
            scores[:, t - BOUNDARY, i, 0] = ((blend - y)**2).mean(axis=1)
            scores[:, t - BOUNDARY, i, 1] = correct.mean(axis=1)
            trust[:, i, 0] += ((own - y)**2).mean()
            trust[:, i, 1] += ((peer - y)**2).mean(axis=1)
        advance(base, tasks[t])
    check(error < 1e-12, "census forecast drift")
    return scores, target, dict(
        cycles=len(order), index=selected,
        crossed=None if selected is None else int(crossed[selected]), max_probability_error=error)
