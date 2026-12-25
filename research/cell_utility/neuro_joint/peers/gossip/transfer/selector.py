"""Packet-only optimizer. No archive, task list, group labels or test credentials."""
from pathlib import Path
from struct import Struct
import sys

import numpy as np

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[4]))
from neuro_joint.peers.runtime.worker import check, read, send


N, K = 12, 64
RIDGE = 1 / 256
SERVICE = N
EDGE = Struct("<Bd")
UPLOAD = K * 18
MODES = ("pair", "random", "full", "compact", "mean")


def encode(prior, first, second):
    values = np.stack((first, second))
    check(prior.shape == (K,) and ((0 <= prior) & (prior <= 1)).all() and
          values.shape == (2, K), "summary shape")
    return np.rint(prior * 65535).astype("<u2").tobytes() + values.astype("<f8").tobytes()


def decode(raw):
    check(type(raw) is bytes and len(raw) == UPLOAD, "summary length")
    p = np.frombuffer(raw[:2 * K], dtype="<u2") / 65535.
    a, b = np.frombuffer(raw[2 * K:], dtype="<f8").reshape(2, K)
    check(np.isfinite(a).all() and np.isfinite(b).all() and (b >= 0).all() and
          b.sum() <= 1 + 1e-12 and np.abs(a).sum() <= 1 + 1e-12, "moments")
    return p, a, b


def partitions(ids):
    if not ids:
        yield ()
        return
    i = ids[0]
    for k in range(1, len(ids)):
        for rest in partitions(ids[1:k] + ids[k + 1:]):
            yield ((i, ids[k]), *rest)


def assignments(packets):
    check(len(packets) == N and len(set(packets)) == N, "distinct endpoint summaries")
    canonical = tuple(sorted(range(N), key=packets.__getitem__))
    groups = list(partitions(canonical))
    result = np.empty((len(groups), N), dtype=int)
    for row, pairs in zip(result, groups, strict=True):
        for i, j in pairs:
            row[i], row[j] = j, i
    check(len(result) == 10395, "matching count")
    return result


def capped(x):
    p = np.maximum(x, 0)
    if p.sum() <= 1:
        return p
    v = np.sort(p)[::-1]
    shifts = (np.cumsum(v) - 1) / np.arange(1, len(p) + 1)
    return np.maximum(p - shifts[np.flatnonzero(v > shifts)[-1]], 0)


def joint(g, h):
    # Objective 2g'a - a'Ha. Concavity bounds suboptimality by the
    # maximum linearized improvement over {a >= 0, sum(a) <= 1}.
    step = 1 / np.linalg.eigvalsh(h)[-1]
    a = np.zeros_like(g)
    for iteration in range(100000):
        direction = g - h @ a
        gap = 2 * (max(0., float(direction.max())) - float(direction @ a))
        if gap < 1e-11:
            check(np.all(a >= 0) and a.sum() <= 1 + 1e-12, "infeasible mixture")
            return a, max(0., gap), iteration
        a = capped(a + step * direction)
    raise ValueError("full arm did not converge")


def solve(packets):
    p, u, b = (np.stack(x) for x in zip(*(decode(raw) for raw in packets), strict=True))
    alternatives = assignments(packets)
    alpha, gain, full = np.zeros((3, N, N))
    equal = np.zeros(N)
    gaps, iterations = [], []
    for i in range(N):
        d = p - p[i]
        g = d @ u[i]
        h = (d * b[i]) @ d.T + RIDGE * np.eye(N)
        alpha[i] = np.clip(g / np.diag(h), 0, 1)
        gain[i] = alpha[i] * (2 * g - alpha[i] * np.diag(h))
        full[i], gap, steps = joint(g, h)
        gaps.append(gap)
        iterations.append(steps)
        average = d.sum(axis=0) / (N - 1)
        equal[i] = np.clip((average @ u[i]) / (average**2 @ b[i] + RIDGE), 0, 1)
        check(abs(full[i, i]) < 1e-12, "self coefficient")
    objective = gain[np.arange(N), alternatives].sum(axis=1)
    winner = int(objective.argmax())
    random = int(np.random.default_rng(2412267).integers(len(alternatives)))
    matched = np.zeros_like(alpha)
    assigned = alternatives[winner]
    matched[np.arange(N), assigned] = alpha[np.arange(N), assigned]
    uniform = (1 - np.eye(N)) * equal[:, None] / (N - 1)
    report = dict(candidates=len(alternatives), maximum_gap=max(gaps), iterations=max(iterations),
                  best=float(objective[winner]), runner_up=float(np.partition(objective, -2)[-2]),
                  tied_at_1e_minus_12=int((objective >= objective.max() - 1e-12).sum()))
    return dict(p=p, u=u, b=b, alpha=alpha, gain=gain, full=full, mean=uniform,
                pair=matched, assigned=assigned, random=alternatives[random],
                alternatives=alternatives, report=report)


def prior(solution, mode, i):
    p = solution["p"]
    coefficient = solution[mode][i]
    return p[i] + coefficient @ (p - p[i])


def deliver(solution, packets, mode, i):
    if mode in ("compact", "mean"):
        name = "full" if mode == "compact" else mode
        return prior(solution, name, i).astype("<f8").tobytes()
    if mode == "full":
        senders = tuple(j for j in range(N) if j != i)
        a = solution["full"][i]
    else:
        senders = [solution["assigned" if mode == "pair" else "random"][i]]
        a = solution["alpha"][i]
    return b"".join(EDGE.pack(j, a[j]) + packets[j][:2 * K] for j in senders)


def apply(body, own, mode):
    if mode in ("compact", "mean"):
        check(len(body) == K * 8, "aggregate")
        value = np.frombuffer(body, dtype="<f8")
    else:
        width = EDGE.size + 2 * K
        check(len(body) == width * (N - 1 if mode == "full" else 1), "edge bytes")
        seen, total, value = set(), 0., own.copy()
        for start in range(0, len(body), width):
            j, a = EDGE.unpack_from(body, start)
            check(j < N and j not in seen and 0 <= a <= 1, "edge assignment")
            neighbor = np.frombuffer(body[start + EDGE.size:start + width], dtype="<u2") / 65535.
            value += a * (neighbor - own)
            total += a
            seen.add(j)
        check(total <= 1 + 1e-12, "excess mass")
    check(((value >= -1e-12) & (value <= 1 + 1e-12)).all(), "probability")
    return value


if __name__ == "__main__":
    mode, hex_id = sys.argv[1:]
    key = bytes.fromhex(hex_id)
    check(mode in MODES, "service mode")
    packets = []
    for i in range(N):
        op, run, src, dst, stamp, body = read(sys.stdin.buffer)
        check((op, run, src, dst, stamp) == (b"V", key, i, SERVICE, 0), "upload")
        packets.append(body)
    solution = solve(packets)
    for i in range(N):
        send(sys.stdout.buffer, b"D", key, SERVICE, i, 0, deliver(solution, packets, mode, i))
