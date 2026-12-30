"""Eight raw points -> directly assigned HCSN/positive-memory digit head.

No sample statistics and no mutable learned state. The readout is HIA Core v9.
Public input is a PEN8RAW1 packet; no labels are accepted by the classifier.
"""
from functools import lru_cache
import hashlib
import struct
import numpy as np

from hia_action import choose_receipt
from pen_shapes import bank, normalize
from scale_replay import flow
from tools.hcsn.theta_memory_20261229.memory import from_tolerance

# Ordered features: position, velocity direction, phase boundary, theta lowpass.
READOUT = (-4, -2, -4, -2)
SCALES = (1800, 1300, 56000, 3100)
THETA = from_tolerance(.01, rho=1.1)
PHI = np.arange(6)*np.pi/3
PROJECTION = np.stack([np.cos(PHI), np.sin(PHI)])
SLOT = .6


def packet_array(packet):
    if type(packet) is not bytes or len(packet) < 12 or packet[:8] != b"PEN8RAW1":
        raise ValueError("PEN8RAW1 header")
    n = struct.unpack("<I", packet[8:12])[0]
    if not (1 <= n <= 100000) or len(packet) != 12 + n*16:
        raise ValueError("PEN8RAW1 length")
    xy = np.frombuffer(packet, dtype="u1", offset=12).reshape(n, 8, 2)
    if xy.max() > 100:
        raise ValueError("coordinate outside 0..100")
    return xy


def lowpass(signal):
    # Tabulate causal impulse response of the pinned unit-DC memory.
    gains = -np.expm1(-SLOT * THETA.rates)
    h = (THETA.features(SLOT * np.arange(8)) * gains) @ THETA.weights
    lags = np.arange(8)[:, None] - np.arange(8)[None, :]
    return np.tril(h[lags]) @ signal


def observe(p):
    v = np.diff(p, axis=1, prepend=p[:, :1])
    vel = v / np.sqrt(.3**2 + (v*v).sum(-1, keepdims=True))
    signal = np.concatenate([p, vel], axis=-1)
    cuts = np.concatenate([p @ PROJECTION, vel @ PROJECTION], axis=-1)
    drive = .3 + 1.15 * np.tile(cuts, (1, 1, 2))
    clock = np.broadcast_to(np.repeat([1.4, -.4], 12), drive.shape)
    b = flow(drive, clock)
    reset = flow(drive.reshape(-1, 1, 24), clock.reshape(-1, 1, 24)).reshape(b.shape)
    # Simpler matched state count and clocks, same normalized directions.
    linear = np.zeros_like(drive)
    decay = np.exp(-.75*(.05 + .95/(1 + np.exp(-clock))))
    s = np.tile(cuts, (1, 1, 2)) * .20
    for i in range(8):
        prev = 0. if i == 0 else linear[:, i-1]
        linear[:, i] = decay[:, i] * prev + (1-decay[:, i])*s[:, i]
    return p, vel, b, lowpass(signal), reset, linear


@lru_cache(maxsize=1)
def prototypes():
    return observe(bank()[0])


def mse(x, y):
    x = x.reshape(len(x), -1)
    y = y.reshape(len(y), -1)
    xy = np.square(x).sum(1)[:, None] + np.square(y).sum(1) - 2*x @ y.T
    return np.maximum(xy, 0) / x.shape[1]


def dtw(x, y):
    """All templates, |i-j|<=1, both endpoints pinned, squared cost."""
    steps = {}
    for i in range(8):
        for j in range(max(i-1, 0), min(i+2, 8)):
            cost = mse(x[:, i], y[:, j])
            if (i, j) != (0, 0):
                cost += np.minimum(np.minimum(steps.get((i-1, j), np.inf),
                                              steps.get((i, j-1), np.inf)),
                                   steps[i-1, j-1] if i*j else np.inf)
            steps[i, j] = cost
    return steps[7, 7] / 8


def score(features, weights):
    return np.tensordot(features, weights, axes=((-1,), (0,)))


def decide(logits):
    winners = logits == logits.max(axis=-1, keepdims=True)
    return np.where(winners.sum(-1) == 1, logits.argmax(-1), -1)


def rows_and_controls(x):
    a = observe(normalize(x))
    q = prototypes()
    _, starts = bank()
    s = (*SCALES, SCALES[2], SCALES[2])
    tables = [mse(u, v)*scale for u, v, scale in zip(a, q, s, strict=True)]
    # Each coordinate is the class minimum for one independent bank of detectors.
    def classes(d):
        return np.rint(np.minimum.reduceat(d, starts, axis=1)).astype("i8")
    pos, vel, b, theta, reset, linear = [classes(d) for d in tables]
    features = np.stack((pos, vel, b, theta), axis=-1)
    def mixed(z):
        return score(np.stack((pos, vel, z, theta), axis=-1), READOUT)
    logits = {
        "one_shape_per_class": -np.rint(tables[0][:, starts]).astype("i8"),
        "euclidean": -pos,
        "dtw": -classes(dtw(a[0], q[0]) * SCALES[0]),
        "direction_joint": -classes(4*tables[0] + 2*tables[1]),
        "position_direction": -4*pos-2*vel,
        "renewal_only": -b,
        "theta_only": -theta,
        "without_renewal": -4*pos-2*vel-2*theta,
        "without_theta": -4*pos-2*vel-4*b,
        "renewal_reset": mixed(reset),
        "linear_24": mixed(linear),
        "renewal_theta_hia": score(features, READOUT),
    }
    return features, logits


def run(packet):
    batch = packet_array(packet)
    out = {}
    observations = hashlib.sha256()
    program_sha = None
    for i in range(0, len(batch), 64):
        f, logits = rows_and_controls(batch[i:i+64])
        preds = {k: decide(z) for k, z in logits.items()}
        key = "renewal_theta_hia"
        for j, row in enumerate(f.tolist()):
            receipt = choose_receipt(row, READOUT, -(1 << 32), 1)
            idx, *scores = receipt["values"]
            if idx != preds[key][j] or scores != logits[key][j].tolist():
                raise ArithmeticError("HIA score or selection mismatch")
            preds[key][j] = idx
            observations.update(np.asarray(row, dtype="<i8").tobytes())
            observations.update(np.array([idx, *scores], dtype="<i8").tobytes())
            if program_sha is None:
                program_sha = receipt["program_sha256"]
            if program_sha != receipt["program_sha256"]:
                raise ArithmeticError("HIA program changed")
        for k, y in preds.items():
            out.setdefault(k, []).extend(y.tolist())
    return {k: np.asarray(v, dtype=int) for k, v in out.items()}, {
        "vm_calls": len(batch), "vm_output_ints_checked": len(batch)*11,
        "program_sha256": program_sha, "rows_and_output_sha256": observations.hexdigest(),
    }
