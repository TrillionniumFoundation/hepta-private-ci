"""Offline research artifact for the fixed six-feature Pen ridge head.

Inputs are preprocessed 8 x 5 trajectories. The caller must independently
supply trusted expected pins and a common basis definition. This module never
selects a release, authenticates an operator or grants an inference permission.
"""
from dataclasses import dataclass
from hashlib import sha256
import math

import numpy as np

if __package__:
    from . import pen_ridge_merge as M
else:
    import pen_ridge_merge as M


def _need(ok, name):
    if not ok:
        raise ValueError(name)


def digest(b):
    return sha256(b).hexdigest()


def _key(k):
    _need(type(k) is str and len(k) == 64 and
          all(c in "0123456789abcdef" for c in k), "expected digest")


def _array(a, dims):
    _need(isinstance(a, np.ndarray) and a.dtype == np.float64 and
          a.shape == dims and np.all(np.isfinite(a)), "finite float64 layout")
    return a.astype("<f8", copy=False).tobytes()


def _read(raw, size):
    _need(type(raw) is bytes and len(raw) == size, "immutable byte count")
    values = np.frombuffer(raw, dtype="<f8")
    _need(np.all(np.isfinite(values)), "finite coordinates")
    return values


@dataclass(frozen=True)
class Basis:
    recipe: str
    matrix: bytes
    statistics: bytes

    def __post_init__(self):
        _key(self.recipe)
        _read(self.matrix, 240)
        _need(np.all(_read(self.statistics, 96)[6:] > 0), "positive scales")

    @classmethod
    def pack(cls, recipe, matrix, mean, scale):
        return cls(recipe, _array(matrix, (6, 5)), _array(mean, (6,)) + _array(scale, (6,)))


@dataclass(frozen=True)
class Pin:
    generation: int
    recipe: str
    round_id: str
    prior: str
    matrix: str
    statistics: str
    head: str
    artifact: str

    def __post_init__(self):
        _need(type(self.generation) is int and 1 <= self.generation < 2**32, "generation")
        for value in (self.recipe, self.round_id, self.prior, self.matrix,
                      self.statistics, self.head, self.artifact):
            _key(value)


@dataclass(frozen=True)
class Snapshot:
    pin: Pin
    basis: Basis
    weights: bytes

    def __post_init__(self):
        _need(type(self.basis) is Basis and type(self.pin) is Pin, "typed readout")
        _read(self.weights, 560)
        p = self.pin
        _need(self.basis.recipe == p.recipe, "basis recipe")
        _need(tuple(map(digest, self.parts)) == (p.matrix, p.statistics, p.head), "part pins")
        _need(digest(b"".join(self.parts)) == p.artifact, "artifact pin")

    @property
    def parts(self):
        return self.basis.matrix, self.basis.statistics, self.weights

    @classmethod
    def cold(cls, pin, matrix, statistics, head):
        """Standalone content read only. The trusted selection is external."""
        return cls(pin, Basis(pin.recipe, matrix, statistics), head)

    def next_head(self, pin, head):
        """Read one adjacent round, retaining the old reader and frozen basis."""
        _need(pin.generation == self.pin.generation + 1, "adjacent round")
        _need(pin.prior == self.pin.head, "predecessor")
        return Snapshot(pin, self.basis, head)

    def predict(self, raw):
        """Float64 reference on one trajectory, no implicit feature rescaling."""
        _need(isinstance(raw, np.ndarray) and raw.shape == (8, 5) and
              raw.dtype in (np.float32, np.float64) and np.isfinite(raw).all(), "trajectory")
        matrix = _read(self.basis.matrix, 240).reshape(6, 5).tolist()
        mean, scale = _read(self.basis.statistics, 96).reshape(2, 6).tolist()
        weights = _read(self.weights, 560).reshape(7, 10).tolist()
        state = [0.0] * 6
        for x in raw.tolist():
            next_state = []
            for s, row in zip(state, matrix):
                z = math.fsum(a*b for a,b in zip(row,x)) + 0.2*s
                _need(math.isfinite(z), "finite recurrence")
                next_state.append((s + math.tanh(z))*0.5)
            state = next_state
        f = [(s-m)/z for s,m,z in zip(state,mean,scale)] + [1.0]
        result = tuple(math.fsum(a*w[j] for a,w in zip(f,weights)) for j in range(10))
        _need(all(map(math.isfinite,result)), "finite logits")
        return result


def candidate(basis, plan, messages, previous=None):
    """Build a content candidate only from a complete, ordered merge.

    Missing participants return (decision, None). Input membership, artifact
    provenance, quality evaluation and any policy transition remain external.
    """
    _need(type(plan) is M.Round and type(basis) is Basis and basis.recipe == plan.basis_sha,
          "fixed basis")
    if previous is None:
        _need(plan.generation == 1, "initial round")
        w = np.zeros((7,10))
    else:
        _need(type(previous) is Snapshot and previous.basis == basis, "basis changed")
        _need(plan.generation == previous.pin.generation + 1, "adjacent round")
        w = _read(previous.weights, 560).reshape(7,10).astype(np.float64, copy=False)
    decision = M.merge(plan, w, messages)
    if not decision.applied:
        return decision, None
    head = _array(decision.weights, (7,10))
    pin = Pin(plan.generation, basis.recipe, plan.identity.hex(), plan.prior_sha,
              digest(basis.matrix), digest(basis.statistics), digest(head),
              digest(basis.matrix + basis.statistics + head))
    return decision, Snapshot(pin,basis,head)
