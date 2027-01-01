"""Offline Pen readout fitting on approved, fixed features. No runtime authority."""

from dataclasses import dataclass
from typing import Callable

import numpy as np


@dataclass(frozen=True)
class Moment:
    slot: int
    rows: int
    gram: np.ndarray
    gradient: np.ndarray


@dataclass(frozen=True)
class Trial:
    payload: bytes
    attempts: int
    accepted_on_fit: bool
    improvement: float


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def finite(array, shape):
    data = np.asarray(array, dtype=np.float64)
    require(data.shape == shape and np.isfinite(data).all(), "expected finite matrix")
    return data


def read_head(payload: bytes) -> np.ndarray:
    """Decode the 1,960-byte suffix of a separately verified HCSNPD01 fixture."""
    require(type(payload) is bytes and len(payload) == 1960, "readout extent")
    values = np.frombuffer(payload, dtype="<f4")
    weights = values[:480].reshape(10, 48).T
    return finite(np.vstack((weights, values[480:])), (49, 10))


def emit_head(weights: np.ndarray) -> bytes:
    weights = finite(weights, (49, 10))
    require(np.abs(weights).max() <= np.finfo("f4").max, "unrepresentable readout")
    return weights[:-1].T.astype("<f4").tobytes() + weights[-1].astype("<f4").tobytes()


def residual(logits, labels):
    labels = np.asarray(labels)
    require(labels.ndim == 1 and labels.size > 0 and labels.dtype.kind in "iu", "labels")
    require(labels.min() >= 0 and labels.max() < 10, "label domain")
    scores = finite(logits, (len(labels), 10))
    shifted = scores - scores.max(axis=1, keepdims=True)
    energy = np.exp(shifted)
    normalizer = energy.sum(axis=1, keepdims=True)
    rows = np.arange(len(labels))
    loss = float((np.log(normalizer[:, 0]) - shifted[rows, labels]).sum())
    diff = energy / normalizer
    diff[rows, labels] -= 1.0
    require(np.isfinite(loss), "loss")
    return loss, diff


def contribute(slot: int, features, logits, labels) -> Moment:
    """One disjoint partition, unscaled features and logits of the same parent."""
    require(type(slot) is int and slot >= 0, "slot")
    _, diff = residual(logits, labels)
    n = len(diff)
    design = np.column_stack((finite(features, (n, 48)), np.ones(n)))
    return Moment(slot, n, finite(design.T @ design, (49, 49)),
                  finite(design.T @ diff, (49, 10)))


def total(contributions, expected_rows):
    """The local experiment caller binds inputs, origin and parent outside this sum."""
    sizes = tuple(expected_rows)
    require(sizes and all(type(n) is int and n > 0 for n in sizes), "assignment")
    packets = sorted(contributions, key=lambda t: t.slot)
    slots = [v.slot for v in packets]
    require(all(type(i) is int and 0 <= i < len(sizes) for i in slots), "slot range")
    require(len(slots) == len(set(slots)), "duplicate slot")
    gram = np.zeros((49, 49))
    grad = np.zeros((49, 10))
    for item in packets:
        require(item.rows == sizes[item.slot], "row count")
        gram += finite(item.gram, gram.shape)
        grad += finite(item.gradient, grad.shape)
    if len(slots) < len(sizes):
        return None
    return finite(gram, gram.shape), finite(grad, grad.shape)


def direction(gram, grad):
    """One step for summed cross entropy, squared-distance penalty of strength 1."""
    matrix = finite(gram, (49, 49))
    gradient = finite(grad, (49, 10))
    proposal = np.linalg.solve(np.eye(49) + 0.5 * matrix, -gradient)
    return finite(proposal, (49, 10))


def fit_trial(parent: bytes, contributions, expected_rows,
              fit_loss: Callable[[bytes], float]) -> Trial:
    """Evaluate rounded trials using the actual fit scorer. Never evaluate development here."""
    weights = read_head(parent)
    pair = total(contributions, expected_rows)
    if pair is None:
        return Trial(parent, 0, False, 0.0)
    step = direction(*pair)
    reference = float(fit_loss(parent))
    require(np.isfinite(reference) and reference >= 0, "baseline")
    for i in range(9):
        proposal = emit_head(weights + step * (2.0 ** -i))
        if proposal == parent:
            break
        change = read_head(proposal) - weights
        cost = float(fit_loss(proposal))
        require(np.isfinite(cost) and cost >= 0, "trial")
        gain = reference - (cost + 0.5 * float(np.square(change).sum()))
        if gain > 0:
            return Trial(proposal, i + 1, True, gain)
    else:
        i = 9
    return Trial(parent, i, False, 0.0)
