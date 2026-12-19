"""Exact action certificates for a bounded, binary-input ridge research head.

This is a numerical reference, not a production authorization boundary. A
witness certifies the exact ridge system in its snapshot, not a BLAS dot product.
All products used to accept an action are exact; no tolerance is used.
"""
from dataclasses import dataclass, field

import numpy as np

Q24 = 1 << 24
I64_MAX = (1 << 63) - 1
MAX_ROWS = 1_000_000


def _integer_product(left, right):
    """Int64 left times arbitrary-integer right with proved limb bounds."""
    a = np.asarray(left, dtype=np.int64)
    b = np.asarray(right, dtype=object)
    if a.ndim != 2 or b.ndim != 2 or a.shape[1] != b.shape[0]:
        raise ValueError("incompatible matrices")
    width = a.shape[1]
    max_a = max((abs(int(v)) for v in a.flat), default=0)
    max_b = max((abs(int(v)) for v in b.flat), default=0)
    out = np.zeros((a.shape[0], b.shape[1]), dtype=object)
    if not max_a or not max_b:
        return out
    if width * max_a * max_b <= I64_MAX:
        return (a @ b.astype(np.int64)).astype(object)
    allowed = I64_MAX // (width * max_a)
    if allowed < 1:
        return a.astype(object) @ b
    bits = max(1, min(30, allowed.bit_length() - 1))
    mask = (1 << bits) - 1
    signs = [1 if int(v) >= 0 else -1 for v in b.flat]
    magnitudes = [abs(int(v)) for v in b.flat]
    for shift in range(0, max_b.bit_length(), bits):
        limb = np.fromiter(
            (s * ((v >> shift) & mask) for s, v in zip(signs, magnitudes)),
            dtype=np.int64, count=b.size,
        ).reshape(b.shape)
        out += (a @ limb).astype(object) * (1 << shift)
    return out


def transcribe_weights(weights, profile):
    """Return integer Q and D; nearest Q24 rounds exact ties away from zero."""
    w = np.asarray(weights)
    if w.dtype != np.float64 or w.ndim != 2 or not np.isfinite(w).all():
        raise ValueError("finite binary64 matrix required")
    ratios = [float(v).as_integer_ratio() for v in w.flat]
    if profile == "binary64_exact":
        denominator = max((d for _, d in ratios), default=1)
        values = [n * (denominator // d) for n, d in ratios]
    elif profile == "q24_exact":
        denominator = Q24
        values = []
        for n, d in ratios:
            whole, remainder = divmod(abs(n) * Q24, d)
            rounded = whole + int(2 * remainder >= d)
            values.append(rounded if n >= 0 else -rounded)
        if any(abs(v) > 8 * Q24 for v in values):
            raise ValueError("Q24 reference coefficient exceeds magnitude 8")
    else:
        raise ValueError("unknown numerical profile")
    return np.asarray(values, dtype=object).reshape(w.shape), denominator


def _identifiers(values):
    values = list(values)
    if any(not isinstance(v, (int, np.integer)) or isinstance(v, (bool, np.bool_))
           for v in values):
        raise ValueError("integer sample identifiers required")
    result = [int(v) for v in values]
    if not result or len(result) != len(set(result)):
        raise ValueError("nonempty unique identifiers required")
    return result


def _binary_rows(rows, width):
    a = np.asarray(rows)
    if a.ndim != 2 or a.shape[1] != width or a.dtype.kind not in "iu":
        raise ValueError("integer binary row matrix required")
    if not np.all((a == 0) | (a == 1)):
        raise ValueError("rows must be binary")
    return a.astype(np.int64, copy=False)


@dataclass(frozen=True)
class Decision:
    action: int | None
    proposed: int
    reason: str


class IntegerRidgeState:
    """Exact sufficient statistics maintained from validated live binary rows.

    Promotion to int64 precedes every moment product, including uint8 inputs.
    <=1e6 rows plus ridge<=1e6 keeps exact statistics well inside int64.
    """

    def __init__(self, width, outputs, ridge):
        if not isinstance(width, int) or not 1 <= width <= 128:
            raise ValueError("width must be an integer in [1,128]")
        if not isinstance(outputs, int) or not 2 <= outputs <= 64:
            raise ValueError("outputs must be an integer in [2,64]")
        if not isinstance(ridge, int) or not 1 <= ridge <= 1_000_000:
            raise ValueError("positive bounded integer ridge required")
        self.width, self.outputs, self.ridge = width, outputs, ridge
        self._gram = ridge * np.eye(width, dtype=np.int64)
        self._rhs = np.zeros((width, outputs), dtype=np.int64)
        self._rows = {}
        self.version = 0

    @property
    def live_count(self):
        return len(self._rows)

    def add(self, identities, rows, labels):
        ids = _identifiers(identities)
        x = _binary_rows(rows, self.width)
        y = np.asarray(labels)
        if (len(ids) != len(x) or len(ids) > 65_536 or y.shape != (len(ids),)
                or y.dtype.kind not in "iu" or np.any(y >= self.outputs)
                or np.any(y < 0)):
            raise ValueError("invalid bounded update shapes or labels")
        if len(self._rows) + len(ids) > MAX_ROWS or any(i in self._rows for i in ids):
            raise ValueError("duplicate sample or row bound exceeded")
        onehot = np.eye(self.outputs, dtype=np.int64)[y.astype(np.int64)]
        self._gram += x.T @ x
        self._rhs += x.T @ onehot
        self._rows.update((i, (row.copy(), int(label))) for i, row, label in zip(ids, x, y))
        self.version += 1

    def remove(self, identities):
        ids = _identifiers(identities)
        if len(ids) > 65_536 or any(i not in self._rows for i in ids):
            raise ValueError("removal must reference current unique samples")
        x = np.asarray([self._rows[i][0] for i in ids], dtype=np.int64)
        y = np.asarray([self._rows[i][1] for i in ids], dtype=np.int64)
        self._gram -= x.T @ x
        self._rhs -= x.T @ np.eye(self.outputs, dtype=np.int64)[y]
        for i in ids:
            del self._rows[i]
        self.version += 1

    def moments(self):
        return self._gram.copy(), self._rhs.copy()

    def witness(self, weights, profile="binary64_exact"):
        if np.shape(weights) != (self.width, self.outputs):
            raise ValueError("candidate shape differs from ridge system")
        q, denominator = transcribe_weights(weights, profile)
        residual = _integer_product(self._gram, q) - self._rhs.astype(object) * denominator
        return ResidualWitness(q, denominator, residual, self.ridge, self.version,
                               not self._rhs.any(), profile)


@dataclass(frozen=True)
class ResidualWitness:
    """Frozen certificate data from IntegerRidgeState.witness.

    The constructor is internal: callers must obtain the Gram lower bound from
    validated state rather than supplying an arbitrary one. This Q24 reference
    caps |weight| at 8 and width at 128; binary affine accumulator <=2^34 fits i64.
    """

    _q: np.ndarray = field(repr=False)
    denominator: int
    _residual: np.ndarray = field(repr=False)
    ridge: int
    version: int
    zero_rhs: bool
    profile: str
    _norms: dict = field(default_factory=dict, repr=False, compare=False)

    def __post_init__(self):
        object.__setattr__(self, "_q", self._q.copy())
        object.__setattr__(self, "_residual", self._residual.copy())
        self._q.flags.writeable = False
        self._residual.flags.writeable = False

    @property
    def numerators(self):
        # A caller may mutate this diagnostic copy, never certificate state.
        return self._q.copy()

    @property
    def residual(self):
        return self._residual.copy()

    def scores(self, rows):
        x = _binary_rows(rows, self._q.shape[0])
        return _integer_product(x, self._q)

    def decide(self, rows):
        x = _binary_rows(rows, self._q.shape[0])
        scores = self.scores(x)
        decisions = []
        for row, values in zip(x, scores):
            best = max(range(len(values)), key=lambda k: int(values[k]))
            if self.zero_rhs:
                decisions.append(Decision(0, best, "zero_rhs_exact_solution"))
                continue
            if best not in self._norms:
                self._norms[best] = [
                    sum((int(a) - int(b)) ** 2 for a, b in
                        zip(self._residual[:, best], self._residual[:, other]))
                    for other in range(len(values))
                ]
            norm_x = int(row.sum())
            accepted = True
            for other, norm_r in enumerate(self._norms[best]):
                if other == best:
                    continue
                gap = int(values[best]) - int(values[other])
                bound_squared = norm_x * norm_r
                if gap == 0:
                    valid = bound_squared == 0 and best < other
                else:
                    valid = gap > 0 and gap * gap * self.ridge * self.ridge > bound_squared
                if not valid:
                    accepted = False
                    break
            decisions.append(Decision(best if accepted else None, best,
                                      "residual_certified" if accepted else "unresolved"))
        return decisions


def q24_rounding_differences(weights):
    """Exact per-coefficient Q24 rounding error as numerator/denominator pairs."""
    q, _ = transcribe_weights(weights, "q24_exact")
    result = []
    for v, rounded in zip(np.asarray(weights).flat, q.flat):
        numerator, denominator = float(v).as_integer_ratio()
        result.append((int(rounded) * denominator - numerator * Q24,
                       denominator * Q24))
    return result
