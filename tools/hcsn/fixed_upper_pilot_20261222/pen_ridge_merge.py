"""Research-only merge of the seven-by-ten fixed-feature PenDigits ridge head.

Every row has six finite real features, a final one, and exactly one class.
Participants supply disjoint rows in a common frozen basis. The caller owns
membership, row provenance and authorization. The packets reveal moments and
class counts. They have no privacy, signing, publication or deployment semantics.
"""
from dataclasses import dataclass
from hashlib import sha256
import json
import math
import struct

import numpy as np


HEADER = struct.Struct(">4sIHHI32s")
TRI = np.triu_indices(6)
PACKET_BYTES = HEADER.size + 8 * (21 + 60) + 2 * 9
_MAGIC = b"PRM1"


def _need(ok, why):
    if not ok:
        raise ValueError(why)


def _finite(a, shape):
    _need(isinstance(a, np.ndarray) and a.dtype == np.float64 and
          a.shape == shape and np.isfinite(a).all(), "finite float64 array")


def _number(n, limit):
    _need(type(n) is int and 1 <= n <= limit, "integer range")


def _key(label):
    _need(type(label) is str and len(label) == 64 and
          all(c in "0123456789abcdef" for c in label), "expected digest")


def _weight_key(prior):
    _finite(prior, (7, 10))
    return sha256(prior.astype("<f8", copy=False).tobytes()).hexdigest()


@dataclass(frozen=True)
class Round:
    """Generation, exact ordered participant row counts and frozen basis."""
    generation: int
    counts: tuple[int, ...]
    basis_sha: str
    assignment_sha: str
    prior_sha: str
    strength: float

    def __post_init__(self):
        _number(self.generation, 2**32-1)
        _need(type(self.counts) is tuple, "ordered counts")
        _number(len(self.counts), 65535)
        for count in self.counts:
            _number(count, 65535)
        for key in (self.basis_sha, self.assignment_sha, self.prior_sha):
            _key(key)
        _need(type(self.strength) is float and math.isfinite(self.strength)
              and self.strength > 0, "positive finite penalty")

    @property
    def identity(self):
        body = ["pen-ridge-merge-v1", self.generation, self.counts, self.basis_sha,
                self.assignment_sha, self.prior_sha, self.strength.hex()]
        return sha256(json.dumps(body, separators=(",", ":")).encode()).digest()


def freeze(generation, counts, basis_sha, assignment_sha, prior, strength):
    return Round(generation, tuple(counts), basis_sha, assignment_sha,
                 _weight_key(prior), float(strength))


def contribute(plan, sender, x, y):
    """Construct one fixed-length packet. Input labels are integers from 0 to 9."""
    _need(type(sender) is int and 0 <= sender < len(plan.counts), "sender")
    n = plan.counts[sender]
    _finite(x, (n, 7))
    _need(np.all(x[:, 6] == 1), "last column must be the intercept")
    _need(isinstance(y, np.ndarray) and y.shape == (n,) and
          np.issubdtype(y.dtype, np.integer) and np.all((0 <= y) & (y < 10)), "labels")
    labels = y.astype(np.int64)
    features = x[:, :6]
    with np.errstate(over="raise", invalid="raise"):
        xx = (features.T @ features)[TRI]
        xy = features.T @ np.eye(10)[labels]
    _finite(xx, (21,))
    _finite(xy, (6, 10))
    counts = np.bincount(labels, minlength=10)[:9]
    header = HEADER.pack(_MAGIC, plan.generation, sender, len(plan.counts), n, plan.identity)
    return (header + xx.astype("<f8").tobytes() + xy.astype("<f8").tobytes()
            + counts.astype("<u2").tobytes())


def _read(plan, packet):
    _need(type(packet) is bytes and len(packet) == PACKET_BYTES, "packet size")
    tag, generation, sender, k, n, key = HEADER.unpack_from(packet)
    _need(tag == _MAGIC and generation == plan.generation and k == len(plan.counts)
          and sender < k and n == plan.counts[sender] and key == plan.identity, "round identity")
    numbers = np.frombuffer(packet, dtype="<f8", count=81, offset=HEADER.size)
    _need(np.isfinite(numbers).all(), "finite moments")
    counts = np.frombuffer(packet, dtype="<u2", count=9, offset=HEADER.size+81*8)
    last = n-int(counts.sum())
    _need(last >= 0, "class totals")
    rhs = np.empty((7, 10))
    rhs[:6] = numbers[21:].reshape(6, 10)
    rhs[6] = np.r_[counts, last]
    gram = np.empty((7, 7))
    gram[TRI] = numbers[:21]
    gram[TRI[1], TRI[0]] = numbers[:21]
    gram[:6, 6] = gram[6, :6] = rhs[:6].sum(axis=1)
    gram[6, 6] = n
    _finite(gram, (7, 7))
    return sender, gram, rhs


@dataclass(frozen=True)
class Decision:
    weights: np.ndarray
    applied: bool
    missing: tuple[int, ...]
    rows_received: int
    payload_bytes: int
    scaled_residual: float | None


def merge(plan, prior, packets):
    """Ordered complete-set merge. On absence keep the prior unchanged."""
    _need(_weight_key(prior) == plan.prior_sha, "prior identity")
    received = {}
    for packet in packets:
        sender, gram, rhs = _read(plan, packet)
        _need(sender not in received, "duplicate participant")
        received[sender] = (gram, rhs)
    rows = sum(plan.counts[j] for j in received)
    size = len(received)*PACKET_BYTES
    missing = tuple(j for j in range(len(plan.counts)) if j not in received)
    if missing:
        return Decision(prior.copy(), False, missing, rows, size, None)
    with np.errstate(over="raise", invalid="raise"):
        matrix = np.eye(7)*plan.strength
        target = plan.strength*prior
        for j in range(len(plan.counts)):
            matrix += received[j][0]
            target += received[j][1]
        _finite(matrix, (7, 7))
        _finite(target, (7, 10))
        np.linalg.cholesky(matrix)
        weights = np.linalg.solve(matrix, target)
        _finite(weights, (7, 10))
        residual = np.max(np.abs(matrix@weights-target))/(1+np.max(np.abs(target)))
        _need(np.isfinite(residual) and residual < 1e-10, "stationarity residual")
    return Decision(weights, True, (), rows, size, float(residual))
