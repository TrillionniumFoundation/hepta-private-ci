"""Exact reference for a fixed affine circuit and one combined edit ray.

No model training, owner admission, artifact write, HIA execution, or runtime
cost measurement occurs here. The caller supplies a complete cost upper bound
in the same units as the fixed quadratic objective. Numeric contract inputs
must be built-in int or fractions.Fraction; float and bool are rejected.
Coordinate order is row-major A followed by b.
"""

from dataclasses import dataclass
from fractions import Fraction
from typing import Sequence

Rational = int | Fraction
Vector = tuple[Fraction, ...]
Matrix = tuple[Vector, ...]
ZERO = Fraction(0)
ONE = Fraction(1)


class ContractError(ValueError):
    """An exact-number, shape, feasibility, or objective contract is invalid."""


def _number(value: Rational, name: str) -> Fraction:
    if type(value) not in (int, Fraction):
        raise ContractError(f"{name} must be int or Fraction, excluding bool")
    return Fraction(value)


def _items(value: Sequence, name: str) -> tuple:
    if not isinstance(value, (tuple, list)):
        raise ContractError(f"{name} must be a tuple or list")
    return tuple(value)


def _vector(value: Sequence[Rational], name: str, width: int | None = None) -> Vector:
    items = _items(value, name)
    if not items or (width is not None and len(items) != width):
        raise ContractError(f"{name} has invalid length")
    return tuple(_number(item, f"{name}[{index}]") for index, item in enumerate(items))


def _matrix(value: Sequence[Sequence[Rational]], name: str, square: bool) -> Matrix:
    rows = _items(value, name)
    if not rows:
        raise ContractError(f"{name} must have at least one row")
    parsed = tuple(_vector(row, f"{name}[{index}]") for index, row in enumerate(rows))
    width = len(parsed[0])
    if any(len(row) != width for row in parsed) or (square and width != len(parsed)):
        raise ContractError(f"{name} has invalid dimensions")
    return parsed


def _dot(left: Vector, right: Vector) -> Fraction:
    if len(left) != len(right):
        raise ContractError("dot-product dimensions differ")
    return sum((x * y for x, y in zip(left, right)), ZERO)


def _weighted_absolute(base: Vector, direction: Vector, weights: Vector, alpha: Fraction) -> Fraction:
    return sum((weight * abs(x + alpha * step) for x, step, weight in zip(base, direction, weights)), ZERO)


def absolute_ray_limit(
    base: Sequence[Rational],
    direction: Sequence[Rational],
    weights: Sequence[Rational],
    limit: Rational,
) -> Fraction:
    """Exact largest feasible alpha in [0,1] for sum_j v_j|x_j+alpha*d_j|.

    Weights must be positive, limit nonnegative, and alpha=0 feasible. The
    convex sublevel set is an interval containing zero. An ordered slope sweep
    visits each zero crossing once after sorting. The arithmetic-operation
    bound is O(m log m); rational bit complexity also depends on input sizes.
    """
    x = _vector(base, "base")
    d = _vector(direction, "direction", len(x))
    v = _vector(weights, "weights", len(x))
    bound = _number(limit, "limit")
    if any(weight <= ZERO for weight in v) or bound < ZERO:
        raise ContractError("weights must be positive and limit nonnegative")
    left_value = _weighted_absolute(x, d, v, ZERO)
    if left_value > bound:
        raise ContractError("absolute-value baseline is infeasible")
    # At an origin crossing use the right derivative. Every strictly interior
    # crossing raises the slope by 2*v*|d|, including coincident crossings.
    slope = ZERO
    events = [(ONE, ZERO)]
    for value, step, weight in zip(x, d, v):
        slope += weight * (step if value > ZERO else -step if value < ZERO else abs(step))
        if step != ZERO:
            crossing = -value / step
            if ZERO < crossing < ONE:
                events.append((crossing, 2 * weight * abs(step)))
    left = ZERO
    for right, jump in sorted(events):
        right_value = left_value + slope * (right - left)
        if right_value > bound:
            if left_value > bound or slope <= ZERO:
                raise ContractError("internal convex-segment invariant failed")
            return left + (bound - left_value) / slope
        left, left_value = right, right_value
        slope += jump
    return ONE


@dataclass(frozen=True)
class AffineCircuit:
    """A feasible affine map on K={z: |z_i| <= radius*v_i}."""
    A: Matrix
    b: Vector
    v: Vector
    q: Fraction
    radius: Fraction

    def __post_init__(self) -> None:
        matrix = _matrix(self.A, "A", square=True)
        width = len(matrix)
        bias = _vector(self.b, "b", width)
        weights = _vector(self.v, "v", width)
        q = _number(self.q, "q")
        radius = _number(self.radius, "radius")
        if any(weight <= ZERO for weight in weights):
            raise ContractError("v must be strictly positive")
        if not ZERO <= q < ONE or radius <= ZERO:
            raise ContractError("q must lie in [0,1) and radius must be positive")
        for index, row in enumerate(matrix):
            row_norm = sum((abs(value) * weight for value, weight in zip(row, weights)), ZERO)
            if row_norm > q * weights[index]:
                raise ContractError(f"row {index} violates contraction")
            if radius * row_norm + abs(bias[index]) > radius * weights[index]:
                raise ContractError(f"row {index} violates the common invariant domain")
        object.__setattr__(self, "A", matrix)
        object.__setattr__(self, "b", bias)
        object.__setattr__(self, "v", weights)
        object.__setattr__(self, "q", q)
        object.__setattr__(self, "radius", radius)

    @property
    def width(self) -> int:
        return len(self.b)

    @property
    def theta(self) -> Vector:
        return tuple(value for row in self.A for value in row) + self.b

    def apply(self, state: Sequence[Rational]) -> Vector:
        z = _vector(state, "state", self.width)
        return tuple(_dot(row, z) + bias for row, bias in zip(self.A, self.b))


@dataclass(frozen=True)
class AffineEdit:
    """An arbitrary direction; its unit endpoint need not be feasible."""
    D: Matrix
    e: Vector

    def __post_init__(self) -> None:
        matrix = _matrix(self.D, "D", square=True)
        bias = _vector(self.e, "e", len(matrix))
        object.__setattr__(self, "D", matrix)
        object.__setattr__(self, "e", bias)

    @property
    def width(self) -> int:
        return len(self.e)

    @property
    def theta(self) -> Vector:
        return tuple(value for row in self.D for value in row) + self.e


def combine_edits(circuit: AffineCircuit, edits: Sequence[AffineEdit]) -> AffineEdit:
    """Combine directions in one common coordinate system before clipping."""
    if not isinstance(circuit, AffineCircuit):
        raise ContractError("circuit type is invalid")
    items = _items(edits, "edits")
    if any(not isinstance(edit, AffineEdit) or edit.width != circuit.width for edit in items):
        raise ContractError("an edit has a different circuit dimension")
    n = circuit.width
    matrix = tuple(
        tuple(sum((edit.D[row][column] for edit in items), ZERO) for column in range(n))
        for row in range(n)
    )
    bias = tuple(sum((edit.e[row] for edit in items), ZERO) for row in range(n))
    return AffineEdit(matrix, bias)


def feasible_ray_limit(circuit: AffineCircuit, edit: AffineEdit) -> Fraction:
    """Intersect the two exact row constraints for every circuit row."""
    if not isinstance(circuit, AffineCircuit) or not isinstance(edit, AffineEdit):
        raise ContractError("circuit or edit type is invalid")
    if edit.width != circuit.width:
        raise ContractError("circuit and edit dimensions differ")
    result = ONE
    for index, (row, direction) in enumerate(zip(circuit.A, edit.D)):
        contraction = absolute_ray_limit(row, direction, circuit.v, circuit.q * circuit.v[index])
        domain = absolute_ray_limit(
            row + (circuit.b[index],),
            direction + (edit.e[index],),
            tuple(circuit.radius * weight for weight in circuit.v) + (ONE,),
            circuit.radius * circuit.v[index],
        )
        result = min(result, contraction, domain)
    return result


def step_circuit(circuit: AffineCircuit, edit: AffineEdit, alpha: Rational) -> AffineCircuit:
    """Construct and revalidate the actual rational endpoint."""
    if not isinstance(circuit, AffineCircuit) or not isinstance(edit, AffineEdit):
        raise ContractError("circuit or edit type is invalid")
    step = _number(alpha, "alpha")
    if not ZERO <= step <= ONE or edit.width != circuit.width:
        raise ContractError("step or edit dimension is invalid")
    matrix = tuple(
        tuple(value + step * delta for value, delta in zip(row, direction))
        for row, direction in zip(circuit.A, edit.D)
    )
    bias = tuple(value + step * delta for value, delta in zip(circuit.b, edit.e))
    return AffineCircuit(matrix, bias, circuit.v, circuit.q, circuit.radius)


@dataclass(frozen=True)
class WeightedAnchoredQuadratic:
    """One fixed aligned objective, including normalization and anchor units."""
    X: Matrix
    y: Vector
    weights: Vector
    normalization: Fraction
    regularization: Fraction
    anchor: Vector

    def __post_init__(self) -> None:
        matrix = _matrix(self.X, "X", square=False)
        targets = _vector(self.y, "y", len(matrix))
        weights = _vector(self.weights, "weights", len(matrix))
        normalization = _number(self.normalization, "normalization")
        regularization = _number(self.regularization, "regularization")
        anchor = _vector(self.anchor, "anchor", len(matrix[0]))
        if any(weight < ZERO for weight in weights) or sum(weights, ZERO) <= ZERO:
            raise ContractError("weights must be nonnegative with positive total")
        if normalization <= ZERO or regularization < ZERO:
            raise ContractError("normalization must be positive and regularization nonnegative")
        object.__setattr__(self, "X", matrix)
        object.__setattr__(self, "y", targets)
        object.__setattr__(self, "weights", weights)
        object.__setattr__(self, "normalization", normalization)
        object.__setattr__(self, "regularization", regularization)
        object.__setattr__(self, "anchor", anchor)

    @property
    def width(self) -> int:
        return len(self.anchor)

    def value(self, theta: Sequence[Rational]) -> Fraction:
        point = _vector(theta, "theta", self.width)
        data = sum(
            (weight * (_dot(row, point) - target) ** 2 for row, target, weight in zip(self.X, self.y, self.weights)),
            ZERO,
        ) / (2 * self.normalization)
        prior = self.regularization * sum(
            ((value - anchor) ** 2 for value, anchor in zip(point, self.anchor)), ZERO
        ) / 2
        return data + prior

    def ray_terms(self, theta: Sequence[Rational], direction: Sequence[Rational]) -> tuple[Fraction, Fraction]:
        point = _vector(theta, "theta", self.width)
        step = _vector(direction, "direction", self.width)
        residuals = tuple(_dot(row, point) - target for row, target in zip(self.X, self.y))
        changes = tuple(_dot(row, step) for row in self.X)
        gain_slope = -sum(
            (weight * residual * change for weight, residual, change in zip(self.weights, residuals, changes)),
            ZERO,
        ) / self.normalization
        gain_slope -= self.regularization * sum(
            ((value - anchor) * delta for value, anchor, delta in zip(point, self.anchor, step)), ZERO
        )
        curvature = sum(
            (weight * change * change for weight, change in zip(self.weights, changes)), ZERO
        ) / self.normalization
        curvature += self.regularization * _dot(step, step)
        if curvature < ZERO or (curvature == ZERO and gain_slope != ZERO):
            raise ContractError("fixed least-squares curvature invariant failed")
        return gain_slope, curvature


@dataclass(frozen=True)
class JointRayResult:
    """Mathematical decision only; never a host permission or owner receipt."""
    direction: AffineEdit
    candidate: AffineCircuit
    alpha_max: Fraction
    alpha: Fraction
    gain_slope: Fraction
    curvature: Fraction
    gross_gain: Fraction
    cost_upper: Fraction
    net_lower_bound: Fraction
    candidate_admissible: bool


def evaluate_joint_ray(
    circuit: AffineCircuit,
    edits: Sequence[AffineEdit],
    objective: WeightedAnchoredQuadratic,
    cost_upper: Rational,
) -> JointRayResult:
    """Optimize one combined ray and apply a strict same-unit cost gate.

    All joint-search, evaluation, and rejected-work costs belong in the supplied
    cost_upper. This function cannot establish that accounting claim. The exact
    supplied cost remains in zero-step and rejected results. No direction
    selection or all-matrix optimization occurs.
    """
    cost = _number(cost_upper, "cost_upper")
    if cost < ZERO or not isinstance(objective, WeightedAnchoredQuadratic):
        raise ContractError("cost must be nonnegative and objective must be fixed")
    direction = combine_edits(circuit, edits)
    if objective.width != len(circuit.theta):
        raise ContractError("objective and row-major A,b coordinates differ")
    maximum = feasible_ray_limit(circuit, direction)
    gain_slope, curvature = objective.ray_terms(circuit.theta, direction.theta)
    if gain_slope <= ZERO:
        alpha = ZERO
    else:
        if curvature == ZERO:
            raise ContractError("positive gain slope cannot have zero fixed-LS curvature")
        alpha = min(maximum, gain_slope / curvature)
    candidate = step_circuit(circuit, direction, alpha)
    gross = alpha * gain_slope - alpha * alpha * curvature / 2
    return JointRayResult(
        direction, candidate, maximum, alpha, gain_slope, curvature,
        gross, cost, gross - cost, gross > cost,
    )


def weighted_max_norm(vector: Sequence[Rational], weights: Sequence[Rational]) -> Fraction:
    values = _vector(vector, "vector")
    v = _vector(weights, "weights", len(values))
    if any(weight <= ZERO for weight in v):
        raise ContractError("norm weights must be strictly positive")
    return max(abs(value) / weight for value, weight in zip(values, v))


def fixed_point(circuit: AffineCircuit) -> Vector:
    """Solve (I-A)z=b exactly by Gaussian elimination."""
    if not isinstance(circuit, AffineCircuit):
        raise ContractError("circuit type is invalid")
    n = circuit.width
    rows = [
        [Fraction(int(row == column)) - circuit.A[row][column] for column in range(n)]
        + [circuit.b[row]]
        for row in range(n)
    ]
    for column in range(n):
        pivot = next((index for index in range(column, n) if rows[index][column] != ZERO), None)
        if pivot is None:
            raise ContractError("contractive fixed-point system is singular")
        rows[column], rows[pivot] = rows[pivot], rows[column]
        scale = rows[column][column]
        rows[column] = [value / scale for value in rows[column]]
        for row in range(n):
            if row != column:
                factor = rows[row][column]
                rows[row] = [value - factor * pivot_value for value, pivot_value in zip(rows[row], rows[column])]
    result = tuple(row[-1] for row in rows)
    if circuit.apply(result) != result or weighted_max_norm(result, circuit.v) > circuit.radius:
        raise ContractError("fixed-point residual or invariant-domain check failed")
    return result


def fixed_point_drift_bound(circuit: AffineCircuit, edit: AffineEdit, alpha: Rational) -> Fraction:
    """Bound exact rational/real fixed-point drift for a feasible endpoint."""
    step = _number(alpha, "alpha")
    step_circuit(circuit, edit, step)
    baseline = fixed_point(circuit)
    change = tuple(_dot(row, baseline) + bias for row, bias in zip(edit.D, edit.e))
    return step * weighted_max_norm(change, circuit.v) / (ONE - circuit.q)
