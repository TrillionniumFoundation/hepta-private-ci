"""Exact, bounded fixed-design 23-coordinate online Schur research kernel.

Numerical state only: keys and contracts are equality guards, not authorization.
No model, target generator, publisher, owner, network or persistence is called.
The data moments exclude the fixed prior. Every public state update is immutable.
"""
from dataclasses import dataclass, field
from fractions import Fraction as Q
import math
import struct
from typing import Dict, Iterable, Optional, Tuple

DIM = 23
GAIN = (6, 7)
FREE = tuple(i for i in range(DIM) if i not in GAIN)
FLOOR = Q.from_float(1e-8)
Vec = Tuple[Q, ...]
Mat = Tuple[Vec, ...]


class ContractError(ValueError):
    pass


class RankFailure(ContractError):
    pass


class ArithmeticLimit(ContractError):
    pass


@dataclass
class Meter:
    """Per-call arithmetic ledger; caller may inspect it even after failure."""
    max_operations: int = 8000000
    max_fraction_bits: int = 16384
    counts: Dict[str, int] = field(default_factory=dict)
    operations: int = 0
    largest_numerator_bits: int = 0
    largest_denominator_bits: int = 0

    def __post_init__(self) -> None:
        if type(self.max_operations) is not int or not 1 <= self.max_operations <= 8000000:
            raise ContractError("operation budget may only be tightened")
        if type(self.max_fraction_bits) is not int or not 1 <= self.max_fraction_bits <= 16384:
            raise ContractError("fraction budget may only be tightened")
        if self.counts or self.operations or self.largest_numerator_bits or self.largest_denominator_bits:
            raise ContractError("use a fresh ledger")

    def event(self, name: str, amount: int = 1) -> None:
        self.counts[name] = self.counts.get(name, 0) + amount

    def check(self, x: Q) -> Q:
        n = abs(x.numerator).bit_length()
        d = x.denominator.bit_length()
        self.largest_numerator_bits = max(self.largest_numerator_bits, n)
        self.largest_denominator_bits = max(self.largest_denominator_bits, d)
        if max(n, d) > self.max_fraction_bits:
            raise ArithmeticLimit("exact fraction bit limit")
        return x

    def charge(self, name: str) -> None:
        self.operations += 1
        self.event(name)
        if self.operations > self.max_operations:
            raise ArithmeticLimit("arithmetic operation limit")


def _a(x: Q, y: Q, m: Meter) -> Q:
    m.charge("add")
    return m.check(x + y)


def _s(x: Q, y: Q, m: Meter) -> Q:
    m.charge("subtract")
    return m.check(x - y)


def _m(x: Q, y: Q, m: Meter) -> Q:
    m.charge("multiply")
    return m.check(x * y)


def _d(x: Q, y: Q, m: Meter) -> Q:
    if not y:
        raise RankFailure("zero exact divisor")
    m.charge("divide")
    return m.check(x / y)


def _power(exponent: int) -> Q:
    if type(exponent) is not int or abs(exponent) > 8192:
        raise ContractError("power-of-two exponent out of contract")
    return Q(1 << exponent) if exponent >= 0 else Q(1, 1 << -exponent)


def _exact(x) -> Q:
    if type(x) is int:
        return Q(x)
    if type(x) is Q:
        return x
    raise ContractError("require int or Fraction, not an implicit float")


def _dot(x: Vec, y: Vec, m: Meter) -> Q:
    if len(x) != len(y):
        raise ContractError("dot shape")
    r = Q(0)
    for a, b in zip(x, y):
        r = _a(r, _m(a, b, m), m)
    return r


def _transpose(a: Mat) -> Mat:
    return tuple(tuple(row[j] for row in a) for j in range(len(a[0]))) if a else ()


def _mv(a: Mat, x: Vec, m: Meter) -> Vec:
    return tuple(_dot(row, x, m) for row in a)


def _mm(a: Mat, b: Mat, m: Meter) -> Mat:
    bt = _transpose(b)
    return tuple(tuple(_dot(row, col, m) for col in bt) for row in a)


def _matrix_add(a: Mat, b: Mat, m: Meter, subtract: bool = False) -> Mat:
    if len(a) != len(b) or any(len(x) != len(y) for x, y in zip(a, b)):
        raise ContractError("matrix shape")
    op = _s if subtract else _a
    return tuple(tuple(op(x, y, m) for x, y in zip(r, s)) for r, s in zip(a, b))


def _vector_add(a: Vec, b: Vec, m: Meter, subtract: bool = False) -> Vec:
    if len(a) != len(b):
        raise ContractError("vector shape")
    op = _s if subtract else _a
    return tuple(op(x, y, m) for x, y in zip(a, b))


def _outer(x: Vec, y: Vec, m: Meter) -> Mat:
    return tuple(tuple(_m(a, b, m) for b in y) for a in x)


def _scale_matrix(a: Mat, k: Q, m: Meter) -> Mat:
    return tuple(tuple(_m(x, k, m) for x in row) for row in a)


def _symmetric(a: Mat) -> None:
    n = len(a)
    if any(len(row) != n for row in a):
        raise ContractError("square matrix required")
    if any(a[i][j] != a[j][i] for i in range(n) for j in range(i)):
        raise ContractError("exact symmetry failure")


def _ldl(a: Mat, m: Meter) -> Tuple[Mat, Vec]:
    _symmetric(a)
    n = len(a)
    m.event("ldl_factorizations")
    m.event("ldl_dimension_sum", n)
    l = [[Q(int(i == j)) for j in range(n)] for i in range(n)]
    d = [Q(0)] * n
    for j in range(n):
        pivot = a[j][j]
        for k in range(j):
            pivot = _s(pivot, _m(_m(l[j][k], l[j][k], m), d[k], m), m)
        if pivot <= 0:
            raise RankFailure("nonpositive exact LDL pivot at %d" % j)
        d[j] = pivot
        m.event("positive_pivots")
        for i in range(j + 1, n):
            r = a[i][j]
            for k in range(j):
                r = _s(r, _m(_m(l[i][k], l[j][k], m), d[k], m), m)
            l[i][j] = _d(r, pivot, m)
    return tuple(tuple(row) for row in l), tuple(d)


def _solve(ld: Tuple[Mat, Vec], rhs: Vec, m: Meter) -> Vec:
    l, d = ld
    n = len(d)
    if len(rhs) != n:
        raise ContractError("RHS shape")
    m.event("linear_rhs")
    z = list(rhs)
    for i in range(n):
        for j in range(i):
            z[i] = _s(z[i], _m(l[i][j], z[j], m), m)
    z = [_d(z[i], d[i], m) for i in range(n)]
    for i in range(n - 1, -1, -1):
        for j in range(i + 1, n):
            z[i] = _s(z[i], _m(l[j][i], z[j], m), m)
    return tuple(z)


@dataclass(frozen=True)
class Problem:
    """Numerical equality contract; these labels are not native owner grants."""
    profile: str
    target: str
    anchor_binding: str
    anchor: Vec
    regularization: Q
    floors: Vec = (FLOOR, FLOOR)

    def __post_init__(self) -> None:
        if any(type(s) is not str or not s or len(s) > 256
               for s in (self.profile, self.target, self.anchor_binding)):
            raise ContractError("explicit bounded problem labels required")
        if type(self.anchor) is not tuple or len(self.anchor) != DIM:
            raise ContractError("anchor shape")
        if type(self.floors) is not tuple or len(self.floors) != 2:
            raise ContractError("floor shape")
        for x in self.anchor + self.floors + (self.regularization,):
            _exact(x)
            if max(abs(x.numerator).bit_length(), x.denominator.bit_length()) > 4096:
                raise ArithmeticLimit("problem input bit limit")
        if self.regularization < 0 or self.floors != (FLOOR, FLOOR):
            raise ContractError("negative prior or changed original gain floor")


@dataclass(frozen=True)
class Frame:
    """V_j = physical_x_j * 2**d_j; Y = physical_y * 2**dy."""
    d: Tuple[int, ...]
    dy: int

    def __post_init__(self) -> None:
        if type(self.d) is not tuple or len(self.d) != DIM:
            raise ContractError("coordinate dimension")
        if any(type(k) is not int or abs(k) > 4096 for k in self.d + (self.dy,)):
            raise ContractError("coordinate exponent bound")

    def floor_w(self, problem: Problem, m: Meter) -> Vec:
        return tuple(_m(problem.floors[k], _power(self.dy - self.d[j]), m)
                     for k, j in enumerate(GAIN))

    def theta(self, w: Vec, m: Meter) -> Vec:
        return tuple(_m(x, _power(self.d[j] - self.dy), m)
                     for j, x in enumerate(w))

    def w(self, theta: Vec, m: Meter) -> Vec:
        return tuple(_m(x, _power(self.dy - self.d[j]), m)
                     for j, x in enumerate(theta))


@dataclass(frozen=True)
class Observation:
    """Immutable physical binary64 row. key never becomes a model feature."""
    key: str
    binary64_row: bytes
    weight: Q

    def __post_init__(self) -> None:
        if type(self.key) is not str or not self.key or len(self.key) > 256:
            raise ContractError("member key")
        if type(self.binary64_row) is not bytes or len(self.binary64_row) != 24 * 8:
            raise ContractError("row is exactly 24 little-endian binary64 values")
        if not all(math.isfinite(x) for x in struct.unpack("<24d", self.binary64_row)):
            raise ContractError("nonfinite observation")
        _exact(self.weight)
        if self.weight < 0:
            raise ContractError("negative observation weight")
        if max(abs(self.weight.numerator).bit_length(),
               self.weight.denominator.bit_length()) > 4096:
            raise ArithmeticLimit("weight input bit limit")

    def scaled(self, frame: Frame, m: Meter) -> Tuple[Vec, Q]:
        raw = struct.unpack("<24d", self.binary64_row)
        v = tuple(_m(Q.from_float(raw[j]), _power(frame.d[j]), m)
                  for j in range(DIM))
        y = _m(Q.from_float(raw[DIM]), _power(frame.dy), m)
        m.event("scaled_observations")
        return v, y


@dataclass(frozen=True)
class Moments:
    k: Mat
    q: Vec
    c: Q


def _zero_moments() -> Moments:
    return Moments(tuple((Q(0),) * DIM for _ in range(DIM)), (Q(0),) * DIM, Q(0))


def _moments_add(a: Moments, b: Moments, m: Meter, subtract: bool = False) -> Moments:
    op = _s if subtract else _a
    return Moments(_matrix_add(a.k, b.k, m, subtract),
                   _vector_add(a.q, b.q, m, subtract), op(a.c, b.c, m))


def _row_moments(v: Vec, y: Q, weight: Q, m: Meter) -> Moments:
    """No prior here, including for a zero-weight retained observation."""
    k = [[Q(0)] * DIM for _ in range(DIM)]
    for i in range(DIM):
        for j in range(i, DIM):
            x = _m(weight, _m(v[i], v[j], m), m)
            k[i][j] = k[j][i] = x
    q = tuple(_m(weight, _m(x, y, m), m) for x in v)
    c = _m(weight, _m(y, y, m), m)
    m.event("data_row_moments")
    return Moments(tuple(tuple(row) for row in k), q, c)


def _prior(problem: Problem, frame: Frame, m: Meter) -> Moments:
    """2**(2dy) times lambda ||physical_theta - fixed_anchor||**2."""
    k = [[Q(0)] * DIM for _ in range(DIM)]
    q = []
    for j in range(DIM):
        k[j][j] = _m(problem.regularization, _power(2 * frame.d[j]), m)
        q.append(_m(_m(problem.regularization, problem.anchor[j], m),
                    _power(frame.d[j] + frame.dy), m))
    c = _m(_m(problem.regularization, _dot(problem.anchor, problem.anchor, m), m),
           _power(2 * frame.dy), m)
    m.event("prior_materializations")
    return Moments(tuple(tuple(row) for row in k), tuple(q), c)


def _members(rows: Iterable[Observation]) -> Tuple[Observation, ...]:
    rows = tuple(rows)
    if len(rows) > 4096 or any(type(row) is not Observation for row in rows):
        raise ContractError("member limit or type")
    keys = [row.key for row in rows]
    if len(set(keys)) != len(keys):
        raise ContractError("duplicate member key; no silent replay or overlap")
    return tuple(sorted(rows, key=lambda row: row.key))


_TOKEN = object()


@dataclass(frozen=True, init=False)
class MomentShard:
    """Produced from rows, never from six reduced numbers; no prior included."""
    problem: Problem
    frame: Frame
    rows: Tuple[Observation, ...]
    data: Moments

    def __init__(self, token, problem, frame, rows, data):
        if token is not _TOKEN:
            raise ContractError("use MomentShard.from_rows")
        object.__setattr__(self, "problem", problem)
        object.__setattr__(self, "frame", frame)
        object.__setattr__(self, "rows", rows)
        object.__setattr__(self, "data", data)

    @classmethod
    def from_rows(cls, problem: Problem, frame: Frame,
                  rows: Iterable[Observation], m: Meter):
        ordered = _members(rows)
        data = _zero_moments()
        for row in ordered:
            v, y = row.scaled(frame, m)
            data = _moments_add(data, _row_moments(v, y, row.weight, m), m)
        m.event("shards_from_rows")
        return cls(_TOKEN, problem, frame, ordered, data)

    def rebase(self, frame: Frame, m: Meter):
        data = _rebase_moments(self.data, self.frame, frame, m)
        return MomentShard(_TOKEN, self.problem, frame, self.rows, data)


def _rebase_moments(a: Moments, old: Frame, new: Frame, m: Meter) -> Moments:
    t = tuple(_power(new.d[j] - old.d[j]) for j in range(DIM))
    s = _power(new.dy - old.dy)
    k = tuple(tuple(_m(_m(a.k[i][j], t[i], m), t[j], m)
                    for j in range(DIM)) for i in range(DIM))
    q = tuple(_m(_m(a.q[j], t[j], m), s, m) for j in range(DIM))
    c = _m(_m(a.c, s, m), s, m)
    m.event("moment_coordinate_rebases")
    return Moments(k, q, c)


@dataclass(frozen=True)
class Reduced:
    p: Mat
    v: Vec
    r: Mat
    s: Mat
    t: Vec
    c: Q


def _check_reduced(r: Reduced, m: Meter) -> None:
    if len(r.p) != 21 or len(r.v) != 21 or len(r.r) != 21:
        raise ContractError("free block shape")
    if any(len(row) != 2 for row in r.r) or len(r.s) != 2 or len(r.t) != 2:
        raise ContractError("gain block shape")
    _symmetric(r.p)
    _symmetric(r.s)
    determinant = _s(_m(r.s[0][0], r.s[1][1], m),
                     _m(r.s[0][1], r.s[1][0], m), m)
    if r.s[0][0] <= 0 or determinant <= 0:
        raise RankFailure("Schur block not strictly positive definite")
    if r.c < 0:
        raise ContractError("negative reduced constant for a squared-loss state")
    for row in r.p + r.r + r.s:
        for x in row:
            m.check(x)
    for x in r.v + r.t + (r.c,):
        m.check(x)


def _reduce(total: Moments, m: Meter) -> Reduced:
    a = tuple(tuple(total.k[i][j] for j in FREE) for i in FREE)
    b = tuple(tuple(total.k[i][j] for j in GAIN) for i in FREE)
    d = tuple(tuple(total.k[i][j] for j in GAIN) for i in GAIN)
    pf = tuple(total.q[i] for i in FREE)
    qg = tuple(total.q[i] for i in GAIN)
    ld = _ldl(a, m)
    # P is required by subsequent online updates: these 21 RHS are not hidden.
    columns = tuple(_solve(ld, tuple(Q(int(i == j)) for i in range(21)), m)
                    for j in range(21))
    p = _transpose(columns)
    v = _solve(ld, pf, m)
    r = _transpose(tuple(_solve(ld, column, m) for column in _transpose(b)))
    s = _matrix_add(d, _mm(_transpose(b), r, m), m, subtract=True)
    t = _vector_add(qg, _mv(_transpose(b), v, m), m, subtract=True)
    c = _s(total.c, _dot(pf, v, m), m)
    result = Reduced(p, v, r, s, t, c)
    _check_reduced(result, m)
    m.event("full_reductions")
    return result


def _rank_change(old: Reduced, vrow: Vec, y: Q, signed_weight: Q, m: Meter) -> Reduced:
    if not signed_weight:
        m.event("zero_weight_numeric_noops")
        return old
    x = tuple(vrow[i] for i in FREE)
    z = tuple(vrow[i] for i in GAIN)
    h = _mv(old.p, x, m)
    a = _a(Q(1), _m(signed_weight, _dot(x, h, m), m), m)
    if a <= 0:
        raise RankFailure("rank change violates free-block SPD denominator")
    k = _d(signed_weight, a, m)
    residual = _s(y, _dot(x, old.v, m), m)
    u = _vector_add(z, _mv(_transpose(old.r), x, m), m, subtract=True)
    p = _matrix_add(old.p, _scale_matrix(_outer(h, h, m), k, m), m, subtract=True)
    v = tuple(_a(old.v[i], _m(_m(k, h[i], m), residual, m), m)
              for i in range(21))
    r = _matrix_add(old.r, _scale_matrix(_outer(h, u, m), k, m), m)
    s = _matrix_add(old.s, _scale_matrix(_outer(u, u, m), k, m), m)
    t = tuple(_a(old.t[i], _m(_m(k, u[i], m), residual, m), m) for i in range(2))
    c = _a(old.c, _m(_m(k, residual, m), residual, m), m)
    result = Reduced(p, v, r, s, t, c)
    _check_reduced(result, m)
    m.event("positive_rank_updates" if signed_weight > 0 else "rank_downdates")
    return result


@dataclass(frozen=True, init=False)
class OnlineSchur:
    problem: Problem
    frame: Frame
    rows: Tuple[Observation, ...]
    data: Moments
    total: Moments
    reduced: Reduced

    def __init__(self, token, problem, frame, rows, data, total, reduced):
        if token is not _TOKEN:
            raise ContractError("use OnlineSchur.from_shards")
        for name, value in (("problem", problem), ("frame", frame), ("rows", rows),
                            ("data", data), ("total", total), ("reduced", reduced)):
            object.__setattr__(self, name, value)

    @classmethod
    def from_shards(cls, problem: Problem, frame: Frame,
                    shards: Iterable[MomentShard], m: Meter):
        shards = tuple(shards)
        if len(shards) > 64:
            raise ContractError("shard count bound")
        data = _zero_moments()
        rows = []
        for shard in shards:
            if type(shard) is not MomentShard or shard.problem != problem or shard.frame != frame:
                raise ContractError("shard contract or coordinate mismatch")
            rows.extend(shard.rows)
            data = _moments_add(data, shard.data, m)
        ordered = _members(rows)
        total = _moments_add(data, _prior(problem, frame, m), m)
        reduced = _reduce(total, m)
        m.event("states_from_shards")
        return cls(_TOKEN, problem, frame, ordered, data, total, reduced)

    def append(self, row: Observation, m: Meter):
        ordered = _members(self.rows + (row,))
        v, y = row.scaled(self.frame, m)
        delta = _row_moments(v, y, row.weight, m)
        reduced = _rank_change(self.reduced, v, y, row.weight, m)
        data = _moments_add(self.data, delta, m)
        total = _moments_add(self.total, delta, m)
        m.event("append_commits")
        return OnlineSchur(_TOKEN, self.problem, self.frame, ordered, data, total, reduced)

    def remove(self, key: str, expected: Observation, m: Meter):
        found = tuple(row for row in self.rows if row.key == key)
        if len(found) != 1 or found[0] != expected or expected.key != key:
            raise ContractError("remove requires the exact retained member and weight")
        row = found[0]
        v, y = row.scaled(self.frame, m)
        delta = _row_moments(v, y, row.weight, m)
        reduced = _rank_change(self.reduced, v, y, -row.weight, m)
        data = _moments_add(self.data, delta, m, subtract=True)
        total = _moments_add(self.total, delta, m, subtract=True)
        ordered = tuple(old for old in self.rows if old.key != key)
        m.event("remove_commits")
        return OnlineSchur(_TOKEN, self.problem, self.frame, ordered, data, total, reduced)

    def merge(self, shard: MomentShard, m: Meter):
        if type(shard) is not MomentShard or shard.problem != self.problem or shard.frame != self.frame:
            raise ContractError("merge requires identical problem and explicit common coordinates")
        ordered = _members(self.rows + shard.rows)
        data = _moments_add(self.data, shard.data, m)
        total = _moments_add(self.total, shard.data, m)
        # Never add local S/t/C. This path deliberately pays for one full reduction.
        reduced = _reduce(total, m)
        m.event("raw_moment_merge_commits")
        return OnlineSchur(_TOKEN, self.problem, self.frame, ordered, data, total, reduced)


    def append_batch(self, rows: Iterable[Observation], m: Meter):
        new = tuple(rows)
        if len(new) > 32:
            raise ContractError("batch contains more than 32 members")
        ordered = _members(self.rows + new)
        delta = _zero_moments()
        active = []
        for row in new:
            values, y = row.scaled(self.frame, m)
            delta = _moments_add(delta, _row_moments(values, y, row.weight, m), m)
            if row.weight > 0:
                active.append((values, y, row.weight))
        if not active:
            reduced = self.reduced
            m.event("zero_weight_batches")
        else:
            bsize = len(active)
            x = tuple(tuple(item[0][j] for item in active) for j in FREE)
            z = tuple(tuple(item[0][j] for item in active) for j in GAIN)
            y = tuple(item[1] for item in active)
            px = _mm(self.reduced.p, x, m)
            h0 = _mm(_transpose(x), px, m)
            h = tuple(tuple(_a(h0[i][j], _d(Q(1), active[i][2], m), m)
                            if i == j else h0[i][j] for j in range(bsize))
                      for i in range(bsize))
            ld = _ldl(h, m)
            residual = _vector_add(y, _mv(_transpose(x), self.reduced.v, m), m, True)
            u = _matrix_add(z, _mm(_transpose(self.reduced.r), x, m), m, True)
            # Exactly f+c+1 RHS: inverse action, never sqrt(weights).
            h_px_t = _transpose(tuple(_solve(ld, row, m) for row in px))
            h_u_t = _transpose(tuple(_solve(ld, row, m) for row in u))
            h_residual = _solve(ld, residual, m)
            p = _matrix_add(self.reduced.p, _mm(px, h_px_t, m), m, True)
            v = _vector_add(self.reduced.v, _mv(px, h_residual, m), m)
            r = _matrix_add(self.reduced.r, _mm(px, h_u_t, m), m)
            s = _matrix_add(self.reduced.s, _mm(u, h_u_t, m), m)
            t = _vector_add(self.reduced.t, _mv(u, h_residual, m), m)
            c = _a(self.reduced.c, _dot(residual, h_residual, m), m)
            reduced = Reduced(p, v, r, s, t, c)
            _check_reduced(reduced, m)
            m.event("weighted_woodbury_batches")
            m.event("positive_batch_rows", bsize)
        data = _moments_add(self.data, delta, m)
        total = _moments_add(self.total, delta, m)
        m.event("batch_commits")
        return OnlineSchur(_TOKEN, self.problem, self.frame, ordered, data, total, reduced)

    def rebase(self, new: Frame, m: Meter):
        old = self.frame
        tf = tuple(_power(new.d[j] - old.d[j]) for j in FREE)
        tg = tuple(_power(new.d[j] - old.d[j]) for j in GAIN)
        scale = _power(new.dy - old.dy)
        r0 = self.reduced
        p = tuple(tuple(_d(_d(r0.p[i][j], tf[i], m), tf[j], m)
                        for j in range(21)) for i in range(21))
        v = tuple(_d(_m(r0.v[i], scale, m), tf[i], m) for i in range(21))
        r = tuple(tuple(_d(_m(r0.r[i][j], tg[j], m), tf[i], m)
                        for j in range(2)) for i in range(21))
        s = tuple(tuple(_m(_m(r0.s[i][j], tg[i], m), tg[j], m)
                        for j in range(2)) for i in range(2))
        t = tuple(_m(_m(r0.t[i], tg[i], m), scale, m) for i in range(2))
        c = _m(_m(r0.c, scale, m), scale, m)
        reduced = Reduced(p, v, r, s, t, c)
        _check_reduced(reduced, m)
        data = _rebase_moments(self.data, old, new, m)
        total = _rebase_moments(self.total, old, new, m)
        m.event("state_coordinate_rebase_commits")
        return OnlineSchur(_TOKEN, self.problem, new, self.rows, data, total, reduced)

    def audit_rebuild(self, m: Meter) -> None:
        """Expensive explicit checkpoint: row rebuild + prior once + full reduction."""
        shard = MomentShard.from_rows(self.problem, self.frame, self.rows, m)
        fresh = OnlineSchur.from_shards(self.problem, self.frame, (shard,), m)
        if fresh.data != self.data or fresh.total != self.total or fresh.reduced != self.reduced:
            raise ContractError("full exact rebuild differs from online state")
        m.event("full_rebuild_audits_passed")

    def faces(self, m: Meter):
        return _faces(self, m)


@dataclass(frozen=True)
class ExactFace:
    mask: int
    w: Vec
    theta: Vec
    rho: Vec
    data_sse: Q
    prior_penalty: Q
    objective: Q
    primal_feasible: bool
    dual_feasible: bool
    complementary: bool
    kkt: bool
    dual_lower: Optional[Q]


@dataclass(frozen=True)
class RoundedFace:
    finite: bool
    feasible: bool
    coefficients_le: Optional[bytes]
    data_sse: Optional[Q]
    prior_penalty: Optional[Q]
    objective: Optional[Q]
    failure: Optional[str]


@dataclass(frozen=True)
class FaceRecord:
    exact: ExactFace
    rounded: RoundedFace


@dataclass(frozen=True)
class FitResult:
    records: Tuple[FaceRecord, ...]
    selected_mask: Optional[int]
    complete: bool
    status: str
    failure: Optional[str]
    failed_mask: Optional[int]
    partial_exact: Optional[ExactFace] = None

    def selected(self) -> RoundedFace:
        if not self.complete or self.status != "ok" or self.selected_mask is None:
            raise ContractError("no qualified numerical candidate")
        record = next(r for r in self.records if r.exact.mask == self.selected_mask)
        return record.rounded


def _loss(moment: Moments, w: Vec, m: Meter) -> Q:
    return _a(_s(moment.c, _m(Q(2), _dot(moment.q, w, m), m), m),
              _dot(w, _mv(moment.k, w, m), m), m)


def _physical_losses(state: OnlineSchur, w: Vec, m: Meter) -> Tuple[Q, Q, Q]:
    scale = _power(2 * state.frame.dy)
    data = _d(_loss(state.data, w, m), scale, m)
    objective = _d(_loss(state.total, w, m), scale, m)
    prior = _s(objective, data, m)
    if data < 0 or prior < 0:
        raise ContractError("negative exact squared-loss component")
    return data, prior, objective


def _one_face(state: OnlineSchur, mask: int, m: Meter) -> ExactFace:
    r = state.reduced
    a, b, d = r.s[0][0], r.s[0][1], r.s[1][1]
    u, v = r.t
    floor = state.frame.floor_w(state.problem, m)
    if mask == 0:
        det = _s(_m(a, d, m), _m(b, b, m), m)
        if det <= 0:
            raise RankFailure("nonpositive small-face determinant")
        g = (_d(_s(_m(d, u, m), _m(b, v, m), m), det, m),
             _d(_s(_m(a, v, m), _m(b, u, m), m), det, m))
    elif mask == 1:
        g = (floor[0], _d(_s(v, _m(b, floor[0], m), m), d, m))
    elif mask == 2:
        g = (_d(_s(u, _m(b, floor[1], m), m), a, m), floor[1])
    elif mask == 3:
        g = floor
    else:
        raise ContractError("unknown active face")
    beta = _vector_add(r.v, _mv(r.r, g, m), m, True)
    w_list = [Q(0)] * DIM
    for i, j in enumerate(FREE):
        w_list[j] = beta[i]
    for i, j in enumerate(GAIN):
        w_list[j] = g[i]
    w = tuple(w_list)
    theta = state.frame.theta(w, m)
    rho = _vector_add(state.total.q, _mv(state.total.k, w, m), m, True)
    if any(rho[j] != 0 for j in FREE):
        raise ContractError("face conditional free stationarity failed")
    if any(rho[j] != 0 for i, j in enumerate(GAIN) if not mask & (1 << i)):
        raise ContractError("face inactive gain stationarity failed")
    primal = all(g[i] >= floor[i] for i in range(2))
    dual = all(rho[j] <= 0 for j in GAIN)
    complementary = all(_m(_s(g[i], floor[i], m), rho[j], m) == 0
                        for i, j in enumerate(GAIN))
    data, prior, objective = _physical_losses(state, w, m)
    lower = None
    if dual:
        scaled = _s(state.total.c, _dot(w, _mv(state.total.k, w, m), m), m)
        scaled = _s(scaled, _m(Q(2), _dot(floor, tuple(rho[j] for j in GAIN), m), m), m)
        lower = _d(scaled, _power(2 * state.frame.dy), m)
        if primal and lower > objective:
            raise ContractError("weak duality failed")
        if primal and complementary and lower != objective:
            raise ContractError("exact KKT gap failed")
    m.event("exact_faces")
    return ExactFace(mask, w, theta, rho, data, prior, objective,
                     primal, dual, complementary, primal and dual and complementary, lower)


def _round_face(state: OnlineSchur, face: ExactFace, m: Meter) -> RoundedFace:
    try:
        values = [float(x) for x in face.theta]
        # Original SSE rule: the two active gains get the original floor bits.
        for i, j in enumerate(GAIN):
            if face.mask & (1 << i):
                values[j] = float(state.problem.floors[i])
        if not all(math.isfinite(x) for x in values):
            return RoundedFace(False, False, None, None, None, None, "nonfinite conversion")
        raw = struct.pack("<23d", *values)
        theta = tuple(Q.from_float(x) for x in values)
        feasible = all(theta[j] >= state.problem.floors[i] for i, j in enumerate(GAIN))
        w = state.frame.w(theta, m)
        data, prior, objective = _physical_losses(state, w, m)
        m.event("binary64_faces")
        return RoundedFace(True, feasible, raw, data, prior, objective, None)
    except (OverflowError, struct.error) as exc:
        return RoundedFace(False, False, None, None, None, None, type(exc).__name__)


def _faces(state: OnlineSchur, m: Meter) -> FitResult:
    records = []
    for mask in range(4):
        face = None
        try:
            face = _one_face(state, mask, m)
            rounded = _round_face(state, face, m)
            records.append(FaceRecord(face, rounded))
        except (ContractError, ArithmeticLimit) as exc:
            return FitResult(tuple(records), None, False, "face_failed",
                             type(exc).__name__ + ": " + str(exc), mask, face)
    if not any(r.exact.kkt for r in records):
        return FitResult(tuple(records), None, True, "missing_exact_kkt", None, None)
    legal = [r for r in records if r.rounded.finite and r.rounded.feasible]
    if not legal:
        return FitResult(tuple(records), None, True, "no_legal_binary64_candidate", None, None)
    selected = min(legal, key=lambda r: (r.rounded.objective, r.exact.mask))
    # Cross-face weak duality is independent of which face is selected.
    for record in records:
        if record.exact.dual_lower is not None:
            for candidate in legal:
                if record.exact.dual_lower > candidate.rounded.objective:
                    return FitResult(tuple(records), None, True, "cross_face_duality_failed", None, None)
    m.event("four_face_selections")
    return FitResult(tuple(records), selected.exact.mask, True, "ok", None, None)
