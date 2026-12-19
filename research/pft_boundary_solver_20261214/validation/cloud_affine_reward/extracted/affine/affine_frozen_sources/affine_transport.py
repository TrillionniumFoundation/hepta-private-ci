"""Exact reference algebra for compatible affine feature shards.

This is a research implementation, not a network/owner authorization service.
An invertible map declaration must be independently justified before use.
Only int and Fraction inputs are admitted; no hidden float conversion occurs.
"""
from dataclasses import dataclass
from fractions import Fraction as F

Matrix = tuple[tuple[F, ...], ...]


def matrix(rows) -> Matrix:
    result = []
    for row in rows:
        row = tuple(row)
        if any(type(x) not in (int, F) for x in row):
            raise ValueError("exact integer/rational inputs required")
        result.append(tuple(F(x) for x in row))
    if not result or not result[0] or any(len(row) != len(result[0]) for row in result):
        raise ValueError("nonempty rectangular matrix required")
    return tuple(result)


def transpose(a):
    return tuple(zip(*a))


def identity(n):
    return matrix([[int(i == j) for j in range(n)] for i in range(n)])


def add(a, b):
    if len(a) != len(b) or len(a[0]) != len(b[0]):
        raise ValueError("matrix dimensions differ")
    return tuple(tuple(x + y for x, y in zip(ra, rb)) for ra, rb in zip(a, b))


def scale(a, scalar):
    if type(scalar) not in (int, F):
        raise ValueError("exact scalar required")
    return tuple(tuple(scalar * x for x in row) for row in a)


def multiply(a, b):
    if len(a[0]) != len(b):
        raise ValueError("matrix dimensions differ")
    return tuple(tuple(sum((x * y for x, y in zip(row, col)), F(0))
                       for col in transpose(b)) for row in a)


def inverse(a):
    """Pivoted Gauss-Jordan inverse, used for coordinate maps only."""
    n = len(a)
    if len(a[0]) != n:
        raise ValueError("square coordinate map required")
    work = [list(row + unit) for row, unit in zip(a, identity(n))]
    for k in range(n):
        pivot = next((j for j in range(k, n) if work[j][k]), None)
        if pivot is None:
            raise ValueError("singular coordinate map")
        work[k], work[pivot] = work[pivot], work[k]
        d = work[k][k]
        work[k] = [x / d for x in work[k]]
        for i in range(n):
            if i != k:
                d = work[i][k]
                work[i] = [x - d * y for x, y in zip(work[i], work[k])]
    return tuple(tuple(row[n:]) for row in work)


def check_precision(p):
    """Exact PSD check; zero pivots require a zero remaining column."""
    n = len(p)
    if len(p[0]) != n or p != transpose(p):
        raise ValueError("symmetric precision required")
    work = [list(row) for row in p]
    for k in range(n):
        d = work[k][k]
        if d < 0 or (d == 0 and any(work[j][k] for j in range(k + 1, n))):
            raise ValueError("positive semidefinite precision required")
        if d:
            for i in range(k + 1, n):
                for j in range(i, n):
                    work[i][j] -= work[i][k] * work[j][k] / d
                    work[j][i] = work[i][j]


def solve_spd(h, rhs):
    """Exact LDL^T solve, independent from the comparison oracle."""
    n = len(h)
    if len(h[0]) != n or h != transpose(h) or len(rhs) != n:
        raise ValueError("symmetric system dimensions required")
    l = [list(row) for row in identity(n)]
    diagonal = []
    for j in range(n):
        d = h[j][j] - sum((l[j][k] ** 2 * diagonal[k] for k in range(j)), F(0))
        if d <= 0:
            raise ValueError("strictly positive definite system required")
        diagonal.append(d)
        for i in range(j + 1, n):
            l[i][j] = (h[i][j] - sum((l[i][k] * l[j][k] * diagonal[k]
                                      for k in range(j)), F(0))) / d
    q = len(rhs[0])
    z = [[F(0)] * q for _ in range(n)]
    for i in range(n):
        for a in range(q):
            z[i][a] = rhs[i][a] - sum((l[i][j] * z[j][a] for j in range(i)), F(0))
    solution = [[F(0)] * q for _ in range(n)]
    for i in range(n - 1, -1, -1):
        for a in range(q):
            solution[i][a] = z[i][a] / diagonal[i] - sum(
                (l[j][i] * solution[j][a] for j in range(i + 1, n)), F(0))
    return matrix(solution)


@dataclass(frozen=True)
class Contract:
    parent: str
    canonical_features: str
    target_units: str
    action_ids: tuple[str, ...]
    feature_width: int

    def check(self):
        if (not self.parent or not self.canonical_features or not self.target_units
                or not self.action_ids or len(set(self.action_ids)) != len(self.action_ids)
                or any(not isinstance(a, str) or not a for a in self.action_ids)
                or type(self.feature_width) is not int or not 1 <= self.feature_width <= 64):
            raise ValueError("invalid semantic contract")


@dataclass(frozen=True)
class CanonicalMoments:
    contract: Contract
    sample_ids: frozenset[str]
    gram: Matrix
    rhs: Matrix

    def merge(self, other):
        if self.contract != other.contract:
            raise ValueError("semantic contract mismatch")
        if self.sample_ids & other.sample_ids:
            raise ValueError("duplicate sample")
        return CanonicalMoments(self.contract, self.sample_ids | other.sample_ids,
                                add(self.gram, other.gram), add(self.rhs, other.rhs))


@dataclass(frozen=True)
class AffineShard:
    contract: Contract
    sample_ids: frozenset[str]
    local_from_canonical: Matrix
    gram: Matrix
    rhs: Matrix

    @classmethod
    def from_rows(cls, contract, sample_ids, local_rows, targets, local_from_canonical):
        contract.check()
        x, y, transform = map(matrix, (local_rows, targets, local_from_canonical))
        ids = frozenset(sample_ids)
        d = contract.feature_width + 1
        if (len(ids) != len(sample_ids) or not ids
                or any(not isinstance(s, str) or not s for s in ids)
                or len(x) != len(ids) or len(y) != len(x)
                or len(x[0]) != d or len(y[0]) != len(contract.action_ids)
                or len(transform) != d or len(transform[0]) != d
                or transform[-1] != identity(d)[-1] or any(row[-1] != 1 for row in x)):
            raise ValueError("invalid affine shard")
        inverse(transform)
        return cls(contract, ids, transform,
                   multiply(transpose(x), x), multiply(transpose(x), y))

    def canonical(self):
        a = inverse(self.local_from_canonical)
        return CanonicalMoments(self.contract, self.sample_ids,
                                multiply(multiply(a, self.gram), transpose(a)),
                                multiply(a, self.rhs))


def global_solve(moments, precision, prior):
    precision, prior = matrix(precision), matrix(prior)
    check_precision(precision)
    h = add(moments.gram, precision)
    b = add(moments.rhs, multiply(precision, prior))
    return solve_spd(h, b)


@dataclass(frozen=True)
class LocalEndpoint:
    shard: AffineShard
    prior_share: F
    canonical_precision: Matrix
    canonical_prior: Matrix
    hessian: Matrix
    weights: Matrix


def local_solve(shard, precision, prior, prior_share):
    if type(prior_share) not in (int, F) or not 0 < prior_share <= 1:
        raise ValueError("exact positive prior share required")
    precision, prior = matrix(precision), matrix(prior)
    check_precision(precision)
    transform = shard.local_from_canonical
    p_local = multiply(multiply(transform, precision), transpose(transform))
    w_local_prior = multiply(transpose(inverse(transform)), prior)
    local_regularizer = scale(p_local, prior_share)
    h = add(shard.gram, local_regularizer)
    b = add(shard.rhs, multiply(local_regularizer, w_local_prior))
    return LocalEndpoint(shard, F(prior_share), precision, prior, h, solve_spd(h, b))


def merge_endpoints(endpoints):
    if not endpoints or sum((p.prior_share for p in endpoints), F(0)) != 1:
        raise ValueError("global prior must be counted exactly once")
    contract = endpoints[0].shard.contract
    precision = endpoints[0].canonical_precision
    prior = endpoints[0].canonical_prior
    seen = set()
    h_total, b_total = None, None
    for endpoint in endpoints:
        shard = endpoint.shard
        if (shard.contract != contract or seen.intersection(shard.sample_ids)
                or endpoint.canonical_precision != precision
                or endpoint.canonical_prior != prior):
            raise ValueError("endpoint semantic contract or sample overlap")
        seen.update(shard.sample_ids)
        a = inverse(shard.local_from_canonical)
        h = multiply(multiply(a, endpoint.hessian), transpose(a))
        b = multiply(a, multiply(endpoint.hessian, endpoint.weights))
        h_total = h if h_total is None else add(h_total, h)
        b_total = b if b_total is None else add(b_total, b)
    return solve_spd(h_total, b_total)


def infinity_norm(a):
    return max(sum((abs(x) for x in row), F(0)) for row in a)


def perturbation_budget(h_approx, delta_gram, delta_rhs, exact_weights):
    """A posteriori induced-infinity bound; alignment errors must be known."""
    return infinity_norm(inverse(h_approx)) * (
        infinity_norm(delta_rhs) + infinity_norm(delta_gram) * infinity_norm(exact_weights))
