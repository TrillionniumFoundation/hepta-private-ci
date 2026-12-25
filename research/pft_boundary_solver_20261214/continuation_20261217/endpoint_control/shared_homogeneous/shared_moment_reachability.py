"""Exact shared-endpoint reachability from paired-row sufficient statistics.

Research reference for real, time-varying, unconstrained L2 matrix controls:
Hdot=A(t)H, F(0)=I, F(T)X=Y, T>0. Input rows must be genuinely paired in the
SAME coordinates. Neither a contract string nor a PSD declaration authenticates
data or sample identities. No native ingress, affine reference, or ref is changed.
"""
from dataclasses import dataclass
from fractions import Fraction

Matrix = tuple[tuple[Fraction, ...], ...]


class MomentAssumptionError(ValueError):
    """Statistics violate a necessary property of the paired-real-row model."""


def _fraction(value):
    if type(value) is int:
        return Fraction(value)
    if isinstance(value, Fraction):
        return value
    raise ValueError("coefficients must be int or Fraction; floats/bools rejected")


def _matrix(value, rows=None, cols=None):
    if not isinstance(value, (tuple, list)):
        raise ValueError("matrix must be a list or tuple of rows")
    if any(not isinstance(row, (tuple, list)) for row in value):
        raise ValueError("matrix rows must be lists or tuples")
    out = tuple(tuple(_fraction(word) for word in row) for row in value)
    if rows is not None and len(out) != rows:
        raise ValueError("wrong matrix row count")
    width = cols if cols is not None else (len(out[0]) if out else 0)
    if any(len(row) != width for row in out):
        raise ValueError("ragged matrix or wrong width")
    return out


def _zeros(rows, cols):
    return tuple(tuple(Fraction(0) for _ in range(cols)) for _ in range(rows))


def _identity(d):
    return tuple(tuple(Fraction(i == j) for j in range(d)) for i in range(d))


def _transpose(a):
    if not a:
        return ()
    return tuple(tuple(a[i][j] for i in range(len(a)))
                 for j in range(len(a[0])))


def _multiply(a, b):
    if not a:
        return ()
    if len(a[0]) != len(b):
        raise ArithmeticError("internal matrix shape mismatch")
    if not b:
        raise ArithmeticError("empty inner dimension needs an explicit shape")
    bt = _transpose(b)
    return tuple(tuple(sum((u * v for u, v in zip(row, col)), Fraction(0))
                       for col in bt) for row in a)


def _inner(a, b):
    if len(a) != len(b) or any(len(x) != len(y) for x, y in zip(a, b)):
        raise ArithmeticError("internal inner-product shape mismatch")
    return sum((u * v for x, y in zip(a, b) for u, v in zip(x, y)),
               Fraction(0))


def _pivot_columns(a):
    """RREF pivot columns, with exact rational arithmetic."""
    if not a:
        return ()
    work = [list(row) for row in a]
    height, width = len(work), len(work[0])
    pivot_row, pivots = 0, []
    for column in range(width):
        chosen = next((i for i in range(pivot_row, height)
                       if work[i][column]), None)
        if chosen is None:
            continue
        work[pivot_row], work[chosen] = work[chosen], work[pivot_row]
        divisor = work[pivot_row][column]
        work[pivot_row] = [value / divisor for value in work[pivot_row]]
        for i in range(height):
            if i != pivot_row and work[i][column]:
                factor = work[i][column]
                work[i] = [x - factor * y
                           for x, y in zip(work[i], work[pivot_row])]
        pivots.append(column)
        pivot_row += 1
        if pivot_row == height:
            break
    return tuple(pivots)


def _inverse(a):
    n = len(a)
    if n == 0 or any(len(row) != n for row in a):
        raise ArithmeticError("inverse requires a nonempty square matrix")
    work = [list(row) + list(unit)
            for row, unit in zip(a, _identity(n))]
    for column in range(n):
        chosen = next((i for i in range(column, n) if work[i][column]), None)
        if chosen is None:
            raise ArithmeticError("singular matrix in exact inverse")
        work[column], work[chosen] = work[chosen], work[column]
        divisor = work[column][column]
        work[column] = [value / divisor for value in work[column]]
        for i in range(n):
            if i != column and work[i][column]:
                factor = work[i][column]
                work[i] = [x - factor * y
                           for x, y in zip(work[i], work[column])]
    return tuple(tuple(row[n:]) for row in work)


def _determinant(a):
    n = len(a)
    work, determinant = [list(row) for row in a], Fraction(1)
    for column in range(n):
        chosen = next((i for i in range(column, n) if work[i][column]), None)
        if chosen is None:
            return Fraction(0)
        if chosen != column:
            work[column], work[chosen] = work[chosen], work[column]
            determinant = -determinant
        pivot = work[column][column]
        determinant *= pivot
        for i in range(column + 1, n):
            factor = work[i][column] / pivot
            for j in range(column + 1, n):
                work[i][j] -= factor * work[column][j]
            work[i][column] = Fraction(0)
    return determinant


def _positive_definite(a):
    """Exact Schur pivots, on the reduced nonsingular symmetric Gram."""
    work = [list(row) for row in a]
    for k in range(len(work)):
        pivot = work[k][k]
        if pivot <= 0:
            return False
        for i in range(k + 1, len(work)):
            for j in range(i, len(work)):
                value = work[i][j] - work[i][k] * work[k][j] / pivot
                work[i][j], work[j][i] = value, value
    return True


def _columns(a, indices):
    return tuple(tuple(row[j] for j in indices) for row in a)


def _pseudoinverse_and_basis(s):
    """C+^T (C+ S C+^T)^-1 C+, where C spans range(S)."""
    d, indices = len(s), _pivot_columns(s)
    if not indices:
        return _zeros(d, d), _zeros(d, 0), 0
    c = _columns(s, indices)
    ct = _transpose(c)
    cplus = _multiply(_inverse(_multiply(ct, c)), ct)
    reduced = _multiply(_multiply(cplus, s), _transpose(cplus))
    if not _positive_definite(reduced):
        raise MomentAssumptionError("Gram is not positive semidefinite")
    pinv = _multiply(_multiply(_transpose(cplus), _inverse(reduced)), cplus)
    sp, ps = _multiply(s, pinv), _multiply(pinv, s)
    if (_multiply(sp, s) != s or _multiply(ps, pinv) != pinv
            or _transpose(sp) != sp or _transpose(ps) != ps):
        raise ArithmeticError("Moore-Penrose identities failed")
    return pinv, c, len(indices)


def _extend_columns(c, d):
    columns = [tuple(row[j] for row in c) for j in range(len(c[0]))]
    for axis in range(d):
        if len(columns) == d:
            break
        candidate = tuple(Fraction(i == axis) for i in range(d))
        trial = columns + [candidate]
        matrix = tuple(tuple(col[i] for col in trial) for i in range(d))
        if len(_pivot_columns(matrix)) == len(trial):
            columns.append(candidate)
    if len(columns) != d:
        raise ArithmeticError("could not complete a basis")
    return tuple(tuple(col[i] for col in columns) for i in range(d))


@dataclass(frozen=True)
class SharedMoments:
    """Immutable statistics with an opaque same-coordinate contract tag.

    Supported workflow: moments_from_rows and merge. Direct construction does
    not establish that the values come from authentic paired rows.
    """
    dimension: int
    sample_count: int
    coordinate_contract: str
    gram: Matrix
    cross: Matrix
    target_energy: Fraction

    def __post_init__(self):
        if type(self.dimension) is not int or self.dimension < 1:
            raise ValueError("dimension must be a positive integer")
        if type(self.sample_count) is not int or self.sample_count < 0:
            raise ValueError("sample count must be a nonnegative integer")
        if (not isinstance(self.coordinate_contract, str)
                or not self.coordinate_contract.strip()):
            raise ValueError("a nonempty coordinate contract is required")
        d = self.dimension
        s, b = _matrix(self.gram, d, d), _matrix(self.cross, d, d)
        e = _fraction(self.target_energy)
        if s != _transpose(s):
            raise ValueError("Gram must be symmetric")
        if e < 0:
            raise ValueError("target energy cannot be negative")
        if self.sample_count == 0 and (s != _zeros(d, d) or b != _zeros(d, d) or e):
            raise ValueError("empty statistics must be zero")
        object.__setattr__(self, "gram", s)
        object.__setattr__(self, "cross", b)
        object.__setattr__(self, "target_energy", e)

    def merge(self, other):
        if not isinstance(other, SharedMoments):
            raise ValueError("merge requires SharedMoments")
        if (self.dimension != other.dimension
                or self.coordinate_contract != other.coordinate_contract):
            raise ValueError("coordinate contract or dimension mismatch")
        add = lambda a, b: tuple(tuple(x + y for x, y in zip(ar, br))
                                 for ar, br in zip(a, b))
        return SharedMoments(
            self.dimension, self.sample_count + other.sample_count,
            self.coordinate_contract, add(self.gram, other.gram),
            add(self.cross, other.cross), self.target_energy + other.target_energy)


def empty_moments(dimension, *, coordinate_contract):
    """Neutral merge element; empty data impose no endpoint constraints."""
    if type(dimension) is not int or dimension < 1:
        raise ValueError("dimension must be a positive integer")
    return SharedMoments(dimension, 0, coordinate_contract,
                         _zeros(dimension, dimension), _zeros(dimension, dimension),
                         Fraction(0))


def moments_from_rows(initial_rows, terminal_rows, *, coordinate_contract):
    """Build S=sum xx^T, B=sum yx^T, e=sum ||y||^2 from aligned row pairs."""
    x = _matrix(initial_rows)
    if not x or not x[0]:
        raise ValueError("use empty_moments for an empty data set")
    d = len(x[0])
    y = _matrix(terminal_rows, len(x), d)
    s = tuple(tuple(sum((row[i] * row[j] for row in x), Fraction(0))
                    for j in range(d)) for i in range(d))
    b = tuple(tuple(sum((yr[i] * xr[j] for xr, yr in zip(x, y)), Fraction(0))
                    for j in range(d)) for i in range(d))
    e = sum((value * value for row in y for value in row), Fraction(0))
    return SharedMoments(d, len(x), coordinate_contract, s, b, e)


@dataclass(frozen=True)
class ReachabilityDecision:
    status: str
    reason: str
    rank_gram: int
    rank_cross: int
    residual_squared: Fraction
    gram_pseudoinverse: Matrix
    least_squares_map: Matrix
    endpoint_map: Matrix | None
    candidate_determinant: Fraction | None
    endpoint_map_unique: bool
    orientation_adjusted_on_complement: bool

    def as_dict(self):
        encode = lambda matrix: None if matrix is None else [
            [str(value) for value in row] for row in matrix]
        return {
            "schema": "hepta.shared-linear-endpoint-reachability.reference.v1",
            "status": self.status, "reason": self.reason,
            "rank_gram": self.rank_gram, "rank_cross": self.rank_cross,
            "residual_squared": str(self.residual_squared),
            "gram_pseudoinverse": encode(self.gram_pseudoinverse),
            "least_squares_map": encode(self.least_squares_map),
            "endpoint_map": encode(self.endpoint_map),
            "candidate_determinant": (None if self.candidate_determinant is None
                                      else str(self.candidate_determinant)),
            "endpoint_map_unique": self.endpoint_map_unique,
            "orientation_adjusted_on_complement": self.orientation_adjusted_on_complement,
            "scope": {
                "input_interpretation": "genuine aligned paired rows in one coordinate contract",
                "control_class": "real time-varying L2 matrix controls, any fixed T>0",
                "integer_or_amplitude_constrained_control": False,
                "source_authentication_established": False,
                "sample_identity_or_overlap_verified": False,
                "historical_weights_recovered": False,
                "native_ingress_changed": False,
                "general_minimum_energy_computed": False,
                "exact_rational_arithmetic": True,
            },
        }


def diagnose_reachability(statistics):
    """Return a conditional exact verdict and an endpoint-map witness.

    Invalid moment assumptions raise MomentAssumptionError, not a mathematical
    non-reachability verdict. The witness is not a control path or LLM weights.
    """
    if not isinstance(statistics, SharedMoments):
        raise ValueError("diagnosis requires SharedMoments")
    d = statistics.dimension
    s, b, e = statistics.gram, statistics.cross, statistics.target_energy
    pinv, basis, rank_s = _pseudoinverse_and_basis(s)
    if rank_s > statistics.sample_count:
        raise MomentAssumptionError("Gram rank exceeds paired-row count")
    f0 = _multiply(b, pinv)
    if _multiply(f0, s) != b:
        raise MomentAssumptionError("cross moment does not annihilate Gram kernel")
    residual = e - _inner(f0, b)
    if residual < 0:
        raise MomentAssumptionError("negative least-squares residual from moments")
    rank_b = len(_pivot_columns(b))
    if rank_b > rank_s:
        raise MomentAssumptionError("cross rank exceeds Gram rank")

    def decision(status, reason, endpoint=None, determinant=None, adjusted=False):
        return ReachabilityDecision(
            status=status, reason=reason, rank_gram=rank_s, rank_cross=rank_b,
            residual_squared=residual, gram_pseudoinverse=pinv, least_squares_map=f0,
            endpoint_map=endpoint, candidate_determinant=determinant,
            endpoint_map_unique=(status == "reachable" and rank_s == d),
            orientation_adjusted_on_complement=adjusted)

    if residual:
        return decision("not_reachable", "linear_relations_incompatible")
    if rank_b < rank_s:
        return decision("not_reachable", "rank_collapse")
    if rank_s == d:
        determinant = _determinant(f0)
        if determinant < 0:
            return decision("not_reachable", "orientation_reversal",
                            determinant=determinant)
        if determinant == 0:
            raise ArithmeticError("full-rank exact map became singular")
        endpoint, adjusted = f0, False
    else:
        input_basis = _extend_columns(basis, d)
        images = _multiply(f0, basis) if rank_s else _zeros(d, 0)
        output_basis = _extend_columns(images, d)
        inverse_input = _inverse(input_basis)
        endpoint = _multiply(output_basis, inverse_input)
        determinant = _determinant(endpoint)
        adjusted = determinant < 0
        if adjusted:
            output_basis = tuple(tuple(-value if j == rank_s else value
                                       for j, value in enumerate(row))
                                 for row in output_basis)
            endpoint = _multiply(output_basis, inverse_input)
            determinant = _determinant(endpoint)
        if determinant <= 0:
            raise ArithmeticError("positive-orientation extension failed")

    fs = _multiply(endpoint, s)
    endpoint_residual = _inner(fs, endpoint) - 2 * _inner(endpoint, b) + e
    if fs != b or endpoint_residual != 0:
        raise ArithmeticError("endpoint witness does not satisfy exact moments")
    return decision("reachable", "positive_orientation_extension", endpoint,
                    determinant, adjusted)
