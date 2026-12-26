"""Bounded Q24 acceleration of the pinned R16 numerical reference.

Integer mode is unconditional within the inherited state profile. Optional
BLAS products require BACKEND_CLARIFICATION.md's explicit backend assumption.
"""
from collections import Counter
from dataclasses import dataclass, field
from math import isqrt
from pathlib import Path
import sys

import numpy as np

_here = Path(__file__).resolve().parent
_inherited = _here / "inherited"
if not _inherited.exists():
    _inherited = _here.parent.parent / "decentralized-cell-learning-r16-20261213/residual"
sys.path.insert(0, str(_inherited))
import residual_guard as reference

Q24 = reference.Q24
I64_MAX = reference.I64_MAX
Decision = reference.Decision
_integer_product = reference._integer_product
COUNTERS = Counter()


def _max_abs(array):
    if not array.size:
        return 0
    return max(abs(int(array.min())), abs(int(array.max())))


def transcribe_weights(weights, profile):
    if profile != "q24_exact":
        return reference.transcribe_weights(weights, profile)
    w = np.asarray(weights)
    if w.dtype != np.float64 or w.ndim != 2 or not np.isfinite(w).all():
        raise ValueError("finite binary64 matrix required")
    bits = w.view(np.uint64)
    exponent = (bits >> np.uint64(52)) & np.uint64(2047)
    if np.any(exponent > 1026):
        raise ValueError("Q24 reference coefficient exceeds magnitude 8")
    active = exponent >= 998
    q = np.zeros(w.shape, dtype=np.int64)
    mantissa = (bits[active] & np.uint64((1 << 52) - 1)) | np.uint64(1 << 52)
    shift = np.uint64(1051) - exponent[active]
    rounded = (mantissa >> shift) + ((mantissa >> (shift - np.uint64(1))) & np.uint64(1))
    q[active] = rounded.astype(np.int64)
    q[(bits >> np.uint64(63)) != 0] *= -1
    if _max_abs(q) > 8 * Q24:
        raise ValueError("Q24 reference coefficient exceeds magnitude 8")
    COUNTERS["quantized_coefficients"] += w.size
    return q, Q24


def _exact_product(left, right, use_blas=False):
    a, b = np.asarray(left, dtype=np.int64), np.asarray(right, dtype=np.int64)
    if a.ndim != 2 or b.ndim != 2 or a.shape[1] != b.shape[0]:
        raise ValueError("incompatible matrices")
    bound = a.shape[1] * _max_abs(a) * _max_abs(b)
    if not bound:
        COUNTERS["zero_products"] += 1
        return np.zeros((a.shape[0], b.shape[1]), dtype=np.int64)
    if bound > I64_MAX:
        COUNTERS["python_product_fallbacks"] += 1
        return a.astype(object) @ b.astype(object)
    if use_blas and bound <= (1 << 53):
        COUNTERS["conditional_blas_products"] += 1
        return (a.astype(np.float64) @ b.astype(np.float64)).astype(np.int64)
    COUNTERS["bounded_i64_products"] += 1
    return a @ b


def _norm_squared(residual, best):
    difference = residual[:, [best]] - residual
    if difference.shape[0] * _max_abs(difference) ** 2 <= I64_MAX:
        COUNTERS["bounded_i64_norm_columns"] += difference.shape[1]
        return (difference * difference).sum(axis=0, dtype=np.int64)
    COUNTERS["python_norm_columns"] += difference.shape[1]
    return np.asarray([sum(int(v) ** 2 for v in column) for column in difference.T], dtype=object)


class IntegerRidgeState(reference.IntegerRidgeState):
    def __init__(self, width, outputs, ridge, use_blas=False):
        super().__init__(width, outputs, ridge)
        self.use_blas = bool(use_blas)

    def witness(self, weights, profile="binary64_exact"):
        if profile != "q24_exact":
            return super().witness(weights, profile)
        if np.shape(weights) != (self.width, self.outputs):
            raise ValueError("candidate shape differs from ridge system")
        q, denominator = transcribe_weights(weights, profile)
        gram, rhs = self.moments()
        residual = _exact_product(gram, q, self.use_blas) - rhs * denominator
        COUNTERS["q24_witnesses"] += 1
        return ResidualWitness(q, denominator, residual, self.ridge, self.version,
                               not rhs.any(), profile, self.use_blas)


class ExactBlasIntegerRidgeState(IntegerRidgeState):
    def __init__(self, width, outputs, ridge):
        super().__init__(width, outputs, ridge, use_blas=True)


@dataclass(frozen=True)
class ResidualWitness:
    _q: np.ndarray = field(repr=False)
    denominator: int
    _residual: np.ndarray = field(repr=False)
    ridge: int
    version: int
    zero_rhs: bool
    profile: str
    use_blas: bool = False
    _norms: dict = field(default_factory=dict, repr=False, compare=False)

    def __post_init__(self):
        object.__setattr__(self, "_q", self._q.copy())
        object.__setattr__(self, "_residual", self._residual.copy())
        self._q.flags.writeable = False
        self._residual.flags.writeable = False

    @property
    def numerators(self):
        return self._q.copy()

    @property
    def residual(self):
        return self._residual.copy()

    def scores(self, rows):
        x = reference._binary_rows(rows, self._q.shape[0])
        return _exact_product(x, self._q, self.use_blas)

    def decide(self, rows):
        x = reference._binary_rows(rows, self._q.shape[0])
        scores = self.scores(x)
        winners = scores.argmax(axis=1)
        if self.zero_rhs:
            return [Decision(0, int(best), "zero_rhs_exact_solution") for best in winners]
        decisions = [None] * len(x)
        for best_value in np.unique(winners):
            best = int(best_value)
            ids = np.flatnonzero(winners == best)
            if best not in self._norms:
                self._norms[best] = _norm_squared(self._residual, best)
            norms = self._norms[best]
            norms_max = max((int(v) for v in norms), default=0)
            norm_x = x[ids].sum(axis=1)
            bound_max = int(norm_x.max()) * norms_max
            gaps = scores[ids, best, None] - scores[ids]
            if bound_max <= I64_MAX and norms_max <= I64_MAX:
                COUNTERS["bounded_i64_decision_groups"] += 1
                bounds = norm_x[:, None] * norms.astype(np.int64)[None, :]
                threshold = isqrt(bound_max) // self.ridge
                valid = gaps > threshold
                small = (gaps > 0) & ~valid
                scaled = gaps[small] * self.ridge
                valid[small] = scaled * scaled > bounds[small]
                valid |= (gaps == 0) & (bounds == 0) & (best < np.arange(scores.shape[1]))
                valid[:, best] = True
                accepted = valid.all(axis=1)
            else:
                COUNTERS["python_decision_rows"] += len(ids)
                accepted = []
                for row_norm, row_gaps in zip(norm_x, gaps):
                    valid = True
                    for other, (gap, norm) in enumerate(zip(row_gaps, norms)):
                        if other == best:
                            continue
                        gap, bound = int(gap), int(row_norm) * int(norm)
                        valid &= (bound == 0 and best < other) if gap == 0 else (
                            gap > 0 and (gap * self.ridge) ** 2 > bound)
                        if not valid:
                            break
                    accepted.append(valid)
            for idx, ok in zip(ids, accepted):
                decisions[int(idx)] = Decision(best if ok else None, best,
                                              "residual_certified" if ok else "unresolved")
        return decisions
