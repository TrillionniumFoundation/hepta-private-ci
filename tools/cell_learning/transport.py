"""Exact moment transport for explicitly declared linear feature adapters.

This research interface does not authenticate data or semantic compatibility.
Rational moments are deliberately distinct from the Rust V1 Q48 namespace.
"""

from dataclasses import dataclass
from fractions import Fraction
from itertools import chain, islice
import math

import numpy as np

Q = 1 << 24
MAX_ROWS = 65536
G_SCALE, B_SCALE = Q**4, Q**3


def _identity(value):
    if type(value) is not str or not value.strip() or len(value) > 256:
        raise ValueError("bounded nonempty identity required")


def _integer(value, lower, upper):
    if type(value) is not int or not lower <= value <= upper:
        raise ValueError("bounded integer required; bool is not an integer field")


@dataclass(frozen=True)
class FeatureContract:
    encoder: str
    schema: str
    normalization: str
    target_units: str
    objective: str
    action_ids: tuple
    generation: int
    width: int

    def __post_init__(self):
        for value in (self.encoder, self.schema, self.normalization,
                      self.target_units, self.objective):
            _identity(value)
        _integer(self.width, 1, 64)
        _integer(self.generation, 0, (1 << 63) - 1)
        if type(self.action_ids) is not tuple or not 1 <= len(self.action_ids) <= 16:
            raise ValueError("immutable bounded action axis required")
        for action in self.action_ids:
            _identity(action)
        if len(set(self.action_ids)) != len(self.action_ids):
            raise ValueError("duplicate action identity")


@dataclass(frozen=True)
class AffineAdapter:
    source: FeatureContract
    target: FeatureContract
    matrix_q24: tuple
    declaration: str

    def __post_init__(self):
        if type(self.source) is not FeatureContract or type(self.target) is not FeatureContract:
            raise ValueError("typed feature contracts required")
        _identity(self.declaration)
        for key in ("target_units", "objective", "action_ids", "generation"):
            if getattr(self.source, key) != getattr(self.target, key):
                raise ValueError(f"adapter changes {key}")
        t = self.matrix_q24
        if type(t) is not tuple or len(t) != self.source.width + 1:
            raise ValueError("adapter source dimension")
        for row in t:
            if type(row) is not tuple or len(row) != self.target.width + 1:
                raise ValueError("adapter target dimension")
            for value in row:
                _integer(value, -(1 << 63) + 1, (1 << 63) - 1)
        if tuple(row[-1] for row in t) != (0,) * self.source.width + (Q,):
            raise ValueError("adapter must preserve the exact final bias coordinate")


@dataclass(frozen=True, init=False)
class LocalStatistics:
    contract: FeatureContract
    sample_ids: tuple
    gram: tuple
    rhs: tuple
    feature_abs: tuple
    target_norm_squared: Fraction

    def __init__(self, *args, **kwargs):
        raise TypeError("construct statistics from validated rows")

    @classmethod
    def from_rows(cls, contract, rows):
        if cls is not LocalStatistics or type(contract) is not FeatureContract:
            raise ValueError("typed local contract required")
        p, m = contract.width + 1, len(contract.action_ids)
        gram, rhs = [[0] * p for _ in range(p)], [[0] * m for _ in range(p)]
        ids, bounds, y2 = set(), [0] * p, 0
        for sample_id, features, targets in rows:
            _identity(sample_id)
            if sample_id in ids or len(ids) == MAX_ROWS:
                raise ValueError("duplicate sample or row capacity exceeded")
            if len(features) != p - 1 or len(targets) != m:
                raise ValueError("row shape differs from contract")
            x, y = tuple(features) + (Q,), tuple(targets)
            for value in x + y:
                _integer(value, -8 * Q, 8 * Q)
            ids.add(sample_id)
            for i in range(p):
                bounds[i] = max(bounds[i], abs(x[i]))
                for j in range(p):
                    gram[i][j] += x[i] * x[j]
                for j in range(m):
                    rhs[i][j] += x[i] * y[j]
            y2 = max(y2, sum(value * value for value in y))
        if not ids:
            raise ValueError("empty dataset")
        return _statistics(cls, contract, ids, gram, rhs,
                           [Fraction(v, Q) for v in bounds], Fraction(y2, Q * Q))


@dataclass(frozen=True, init=False)
class RationalStatistics(LocalStatistics):
    """Gram numerators use Q96; RHS numerators use Q72, in physical units."""

    namespace = "hepta.cell-learning.rational-moments.v1"

    def __init__(self, *args, **kwargs):
        raise TypeError("use transport or pool; no unverified moment constructor")


def _statistics(cls, contract, ids, gram, rhs, bounds, y2):
    p, m = contract.width + 1, len(contract.action_ids)
    if (len(gram) != p or any(len(r) != p for r in gram)
            or len(rhs) != p or any(len(r) != m for r in rhs)
            or any(type(v) is not int for row in (*gram, *rhs) for v in row)
            or len(ids) != len(set(ids)) or not 1 <= len(ids) <= MAX_ROWS
            or len(bounds) != p or bounds[-1] != 1):
        raise ValueError("invalid exact moment structure")
    scale = Q * Q if cls is LocalStatistics else G_SCALE
    if gram[-1][-1] != len(ids) * scale:
        raise ValueError("bias/count mismatch")
    if any(gram[i][j] != gram[j][i] for i in range(p) for j in range(p)):
        raise ValueError("asymmetric exact Gram")
    result = object.__new__(cls)
    values = (contract, tuple(sorted(ids)), tuple(map(tuple, gram)),
              tuple(map(tuple, rhs)), tuple(bounds), y2)
    for key, value in zip(LocalStatistics.__dataclass_fields__, values):
        object.__setattr__(result, key, value)
    return result


def transport(source, adapter):
    """Transport unregularized moments; no row rounding and no prior is added."""
    if type(source) is not LocalStatistics or type(adapter) is not AffineAdapter:
        raise ValueError("typed local statistics and adapter required")
    if source.contract != adapter.source:
        raise ValueError("source feature contract mismatch")
    t, p, k = adapter.matrix_q24, source.contract.width + 1, adapter.target.width + 1
    gt = [[sum(source.gram[i][j] * t[j][b] for j in range(p))
           for b in range(k)] for i in range(p)]
    gram = [[sum(t[i][a] * gt[i][b] for i in range(p))
             for b in range(k)] for a in range(k)]
    rhs = [[sum(t[i][a] * source.rhs[i][b] for i in range(p))
            for b in range(len(source.contract.action_ids))] for a in range(k)]
    bounds = [sum(source.feature_abs[i] * abs(t[i][a]) / Q for i in range(p))
              for a in range(k)]
    return _statistics(RationalStatistics, adapter.target, source.sample_ids,
                       gram, rhs, bounds, source.target_norm_squared)


def pool(parts):
    """Combine disjoint sources in one canonical space before applying one prior."""
    parts = iter(parts)
    first = next(parts, None)
    if type(first) is not RationalStatistics:
        raise ValueError("nonempty rational statistics required")
    ids, y2 = set(), Fraction(0)
    p, m = first.contract.width + 1, len(first.contract.action_ids)
    gram, rhs, bounds = [[0] * p for _ in range(p)], [[0] * m for _ in range(p)], [0] * p
    for index, s in enumerate(chain((first,), parts)):
        if index >= MAX_ROWS or type(s) is not RationalStatistics:
            raise ValueError("bounded rational statistics required")
        if s.contract != first.contract or not ids.isdisjoint(s.sample_ids):
            raise ValueError("contract mismatch or duplicate sample")
        if len(ids) + len(s.sample_ids) > MAX_ROWS:
            raise ValueError("pooled row capacity exceeded")
        ids.update(s.sample_ids)
        y2 = max(y2, s.target_norm_squared)
        for i in range(p):
            bounds[i] = max(bounds[i], s.feature_abs[i])
            for j in range(p):
                gram[i][j] += s.gram[i][j]
            for j in range(m):
                rhs[i][j] += s.rhs[i][j]
    return _statistics(RationalStatistics, first.contract, ids, gram, rhs, bounds, y2)


def _real_array(value):
    pending = [(value, 0)]
    while pending:
        item, depth = pending.pop()
        if isinstance(item, (bool, np.bool_)):
            raise ValueError("boolean scalar is not a real numeric field")
        if isinstance(item, (list, tuple)):
            if depth >= 2 or len(item) > 65:
                raise ValueError("bounded two-dimensional numeric matrix required")
            pending.extend((child, depth + 1) for child in item)
        elif isinstance(item, np.ndarray) and item.dtype.kind not in "fiu":
            raise ValueError("numeric arrays required; no bool, complex or object dtype")
    array = np.asarray(value)
    if array.dtype.kind not in "fiu" or array.ndim != 2 or any(n > 65 for n in array.shape):
        raise ValueError("real numeric arrays required; no bool, complex or string coercion")
    return np.array(array, dtype=float, copy=True)


def _prior(precision, natural, p, m):
    a, h = _real_array(precision), _real_array(natural)
    if (a.shape != (p, p) or h.shape != (p, m) or not np.all(np.isfinite(a))
            or not np.all(np.isfinite(h)) or not np.array_equal(a, a.T)):
        raise ValueError("finite symmetric prior precision and compatible natural parameter required")
    try:
        np.linalg.cholesky(a)
    except np.linalg.LinAlgError as error:
        raise ValueError("prior precision must be positive definite") from error
    return a, h


def fit(statistics, precision, natural, *, maximum_condition=1e12):
    """Solve (G + Lambda) W = B + h; return immutable coefficients and diagnostics."""
    if type(statistics) is not RationalStatistics:
        raise ValueError("rational moment namespace required")
    if statistics.contract.objective != "squared-error":
        raise ValueError("fit supports only the squared-error objective")
    if type(maximum_condition) not in (int, float) or not math.isfinite(maximum_condition) or maximum_condition < 1:
        raise ValueError("finite condition limit required")
    p, m = statistics.contract.width + 1, len(statistics.contract.action_ids)
    a, h = _prior(precision, natural, p, m)
    g = np.asarray(statistics.gram, dtype=float) / G_SCALE
    b = np.asarray(statistics.rhs, dtype=float) / B_SCALE
    matrix, target = g + a, b + h
    if not np.all(np.isfinite(matrix)) or not np.all(np.isfinite(target)):
        raise ValueError("nonfinite normal equations")
    try:
        condition = float(np.linalg.cond(matrix))
    except np.linalg.LinAlgError as error:
        raise ValueError("condition estimation failed") from error
    if not math.isfinite(condition) or condition > maximum_condition:
        raise ValueError("normal equations exceed condition limit")
    try:
        chol = np.linalg.cholesky(matrix)
        weights = np.linalg.solve(chol.T, np.linalg.solve(chol, target))
    except np.linalg.LinAlgError as error:
        raise ValueError("normal equations are not numerically positive definite") from error
    residual = float(np.linalg.norm(matrix @ weights - target))
    denominator = float(np.linalg.norm(matrix) * np.linalg.norm(weights) + np.linalg.norm(target))
    if not math.isfinite(residual) or not math.isfinite(denominator):
        raise ValueError("nonfinite residual normalization")
    relative = residual / max(denominator, np.finfo(float).tiny)
    if not np.all(np.isfinite(weights)) or not math.isfinite(relative) or relative > 1e-10:
        raise ValueError("normal equation residual exceeds tolerance")
    weights.setflags(write=False)
    return weights, dict(condition=condition, relative_residual=relative,
                         global_prior_applications=1, solver="Cholesky two triangular solves")


def transport_prior(precision, natural, adapter):
    """Pull back a local coefficient prior through W_local = T W_canonical."""
    if type(adapter) is not AffineAdapter:
        raise ValueError("typed adapter required")
    p, k = adapter.source.width + 1, adapter.target.width + 1
    a, h = _prior(precision, natural, p, len(adapter.source.action_ids))
    rows = [list(map(Fraction, row)) for row in adapter.matrix_q24]
    rank = 0
    for column in range(k):
        pivot = next((i for i in range(rank, p) if rows[i][column]), None)
        if pivot is None:
            raise ValueError("rank-deficient adapter induces a singular prior metric")
        rows[rank], rows[pivot] = rows[pivot], rows[rank]
        divisor = rows[rank][column]
        rows[rank] = [v / divisor for v in rows[rank]]
        for i in range(rank + 1, p):
            factor = rows[i][column]
            rows[i] = [v - factor * u for v, u in zip(rows[i], rows[rank])]
        rank += 1
    t = np.asarray(adapter.matrix_q24, dtype=float) / Q
    transformed = t.T @ a @ t
    transformed = (transformed + transformed.T) / 2
    result = _prior(transformed, t.T @ h, k, len(adapter.target.action_ids))
    for value in result:
        value.setflags(write=False)
    return result


def transform_rows_q24(rows, adapter):
    """Raw-row oracle: exact dot, truncation toward zero, then native range check."""
    if type(adapter) is not AffineAdapter:
        raise ValueError("typed adapter required")
    rows = tuple(islice(rows, MAX_ROWS + 1))
    if len(rows) > MAX_ROWS:
        raise ValueError("row capacity exceeded")
    LocalStatistics.from_rows(adapter.source, rows)
    result = []
    for sample_id, features, targets in rows:
        x = tuple(features) + (Q,)
        values = []
        for j in range(adapter.target.width):
            dot = sum(v * adapter.matrix_q24[i][j] for i, v in enumerate(x))
            value = dot // Q if dot >= 0 else -((-dot) // Q)
            _integer(value, -8 * Q, 8 * Q)
            values.append(value)
        result.append((sample_id, tuple(values), tuple(targets)))
    return tuple(result)


def quantization_bound(statistics, weights, *, minimum_precision):
    """Exact-real bound conditional on Lambda >= minimum_precision I.

    Applies to Q24 row truncation, with targets unchanged. Excludes floating
    solver roundoff and requires the caller's actual prior lower bound.
    """
    if type(statistics) is not RationalStatistics:
        raise ValueError("rational moment namespace required")
    if statistics.contract.objective != "squared-error":
        raise ValueError("ridge bounds require the squared-error objective")
    w = _real_array(weights)
    if (w.shape != (statistics.contract.width + 1, len(statistics.contract.action_ids))
            or not np.all(np.isfinite(w)) or type(minimum_precision) not in (int, float)
            or not math.isfinite(minimum_precision) or minimum_precision <= 0):
        raise ValueError("finite weights and positive prior lower bound required")
    n = len(statistics.sample_ids)
    epsilon = math.sqrt(statistics.contract.width) / Q
    mz = math.sqrt(float(sum(v * v for v in statistics.feature_abs)))
    my = math.sqrt(float(statistics.target_norm_squared))
    eg, eb = n * (2 * mz * epsilon + epsilon * epsilon), n * epsilon * my
    ew = (eb + eg * float(np.linalg.norm(w))) / minimum_precision
    if not all(math.isfinite(value) for value in (eg, eb, ew)):
        raise ValueError("nonfinite bound evaluation")
    return dict(gram_frobenius=eg, rhs_frobenius=eb, weight_frobenius=ew,
                per_row_error=epsilon, includes_float_roundoff=False)
