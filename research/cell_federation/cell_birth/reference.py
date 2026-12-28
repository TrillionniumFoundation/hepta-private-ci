"""Exact finite scalar reference for controlled function-space Cell birth.

This module has no runtime owner, scheduler, native calls or reward authority.
Inputs have at most eight coordinates and 128-bit rational components.
Exact elimination may produce larger intermediate rationals and reports their size.
"""
from dataclasses import dataclass
from fractions import Fraction as F
import re

MAX_DIMENSION = 8
MAX_INPUT_BITS = 128


def rational(value):
    if type(value) not in (int, F):
        raise ValueError("exact_integer_or_fraction_required")
    value = F(value)
    if max(value.numerator.bit_length(), value.denominator.bit_length()) > MAX_INPUT_BITS:
        raise ValueError("input_rational_bit_limit")
    return value


def vector(value, length):
    if type(value) not in (tuple, list) or len(value) != length:
        raise ValueError("vector_shape")
    return tuple(rational(x) for x in value)


def _apply_affine(matrix, offset, state):
    return tuple(b + sum((a*x for a, x in zip(row, state)), F(0))
                 for row, b in zip(matrix, offset))


@dataclass(frozen=True)
class AffineEndpoint:
    matrix: tuple
    offset: tuple
    scales: tuple
    alpha: F

    def __post_init__(self):
        if type(self.scales) not in (tuple, list) or not 1 <= len(self.scales) <= MAX_DIMENSION:
            raise ValueError("endpoint_dimension")
        n = len(self.scales)
        scales, offset, alpha = vector(self.scales, n), vector(self.offset, n), rational(self.alpha)
        if any(p <= 0 for p in scales) or not 0 <= alpha < 1:
            raise ValueError("positive_scales_and_contractive_alpha")
        if type(self.matrix) not in (tuple, list) or len(self.matrix) != n:
            raise ValueError("matrix_shape")
        matrix = tuple(vector(row, n) for row in self.matrix)
        radii = tuple(sum((abs(a)*p for a, p in zip(row, scales)), F(0)) for row in matrix)
        if any(radius > alpha*p for radius, p in zip(radii, scales)):
            raise ValueError("weighted_row_gain")
        if any(abs(b)+radius > p for b, radius, p in zip(offset, radii, scales)):
            raise ValueError("box_not_invariant")
        for name, value in (("matrix", matrix), ("offset", offset), ("scales", scales), ("alpha", alpha)):
            object.__setattr__(self, name, value)

    def state(self, value):
        state = vector(value, len(self.scales))
        if any(abs(x) > p for x, p in zip(state, self.scales)):
            raise ValueError("state_outside_common_box")
        return state

    def evaluate(self, state):
        return _apply_affine(self.matrix, self.offset, self.state(state))


@dataclass(frozen=True)
class ExactSolution:
    state: tuple
    max_elimination_numerator_bits: int
    max_elimination_denominator_bits: int
    pivot_rows: tuple


def _solve_fixed_point(matrix, offset, scales):
    """Solve (I-A)x=b exactly; do not evaluate the map or conceal a residual call."""
    n = len(scales)
    augmented = [[F(int(i == j))-matrix[i][j] for j in range(n)]+[offset[i]]
                 for i in range(n)]
    numerator_bits, denominator_bits, pivots = 0, 0, []

    def record(value):
        nonlocal numerator_bits, denominator_bits
        numerator_bits = max(numerator_bits, value.numerator.bit_length())
        denominator_bits = max(denominator_bits, value.denominator.bit_length())
        return value

    for row in matrix:
        for value in row:
            record(value)
    for row in augmented:
        for value in row:
            record(value)
    for col in range(n):
        pivot = next((i for i in range(col, n) if augmented[i][col] != 0), None)
        if pivot is None:
            raise ArithmeticError("admitted_fixed_point_system_singular")
        pivots.append(pivot)
        augmented[col], augmented[pivot] = augmented[pivot], augmented[col]
        divisor = augmented[col][col]
        augmented[col] = [record(value/divisor) for value in augmented[col]]
        for i in range(n):
            if i == col:
                continue
            factor = augmented[i][col]
            augmented[i] = [record(a-record(factor*b)) for a, b in zip(augmented[i], augmented[col])]
    state = tuple(row[-1] for row in augmented)
    if any(abs(x) > p for x, p in zip(state, scales)):
        raise ArithmeticError("fixed_point_outside_admitted_box")
    return ExactSolution(state, numerator_bits, denominator_bits, tuple(pivots))


@dataclass(frozen=True)
class StageDecision:
    accepted: bool
    pending: object
    drift: F
    reason: str


@dataclass(frozen=True)
class RetirementState:
    constant_anchors: bool
    dependencies_cleared: bool
    stored_anchors: bool

    @property
    def numerically_ready(self):
        return self.constant_anchors and self.dependencies_cleared and self.stored_anchors


@dataclass(frozen=True)
class FunctionalBirth:
    old: AffineEndpoint
    new: AffineEndpoint
    inactive: tuple

    def __post_init__(self):
        if type(self.old) is not AffineEndpoint or type(self.new) is not AffineEndpoint:
            raise ValueError("admitted_endpoint_required")
        if self.old.scales != self.new.scales or self.old.alpha != self.new.alpha:
            raise ValueError("common_state_and_gain_required")
        n = len(self.old.scales)
        if (type(self.inactive) is not tuple or any(type(i) is not int or not 0 <= i < n
                                                   for i in self.inactive)
                or len(set(self.inactive)) != len(self.inactive)):
            raise ValueError("inactive_index_set")
        if any(self.old.offset[i] or any(self.old.matrix[i]) for i in self.inactive):
            raise ValueError("inactive_old_row_must_be_zero_anchor")
        if any(row[j] for row in self.old.matrix for j in self.inactive):
            raise ValueError("old_map_depends_on_inactive_state")

    @property
    def row_separation(self):
        scales = self.old.scales
        return tuple((abs(new_b-old_b)+sum(
            (abs(new_a-old_a)*p for old_a, new_a, p in zip(old_row, new_row, scales)), F(0)))/scales[i]
            for i, (old_row, new_row, old_b, new_b) in enumerate(zip(
                self.old.matrix, self.new.matrix, self.old.offset, self.new.offset)))

    def gates(self, values):
        gates = vector(values, len(self.old.scales))
        if any(not 0 <= x <= 1 for x in gates):
            raise ValueError("gate_outside_unit_interval")
        return gates

    def coefficients(self, gates):
        gates = self.gates(gates)
        matrix = tuple(tuple((1-g)*a+g*b for a, b in zip(old, new))
                       for g, old, new in zip(gates, self.old.matrix, self.new.matrix))
        offset = tuple((1-g)*a+g*b for g, a, b in zip(gates, self.old.offset, self.new.offset))
        return matrix, offset

    def evaluate(self, gates, state):
        matrix, offset = self.coefficients(gates)
        return _apply_affine(matrix, offset, self.old.state(state))

    def fixed_point(self, gates):
        matrix, offset = self.coefficients(gates)
        return _solve_fixed_point(matrix, offset, self.old.scales)

    def drift(self, first, second):
        first, second = self.gates(first), self.gates(second)
        return max(d*abs(a-b) for d, a, b in zip(self.row_separation, first, second))

    def retirement_numeric_state(self, gates, state, cells):
        """Numeric prerequisites only; actual publication and reader quiescence are external."""
        matrix, offset = self.coefficients(gates)
        state = self.old.state(state)
        n = len(self.old.scales)
        if (type(cells) is not tuple or not cells
                or any(type(i) is not int or not 0 <= i < n for i in cells)
                or len(set(cells)) != len(cells)):
            raise ValueError("retirement_index_set")
        return RetirementState(
            all(offset[i] == 0 and not any(matrix[i]) for i in cells),
            all(row[j] == 0 for row in matrix for j in cells),
            all(state[i] == 0 for i in cells))

    def stage(self, active, pending, requested, limit):
        """Pure proposal admission; no mutation, generation increment or ownership claim."""
        active, requested, limit = self.gates(active), self.gates(requested), rational(limit)
        if limit < 0:
            raise ValueError("negative_drift_limit")
        if pending is not None:
            pending = self.gates(pending)
            if self.drift(active, pending) > limit:
                raise ValueError("existing_pending_outside_budget")
        drift = self.drift(active, requested)
        if drift == 0:
            return StageDecision(False, pending, drift, "no_function_change")
        if drift > limit:
            return StageDecision(False, pending, drift, "aggregate_drift_from_active")
        return StageDecision(True, requested, drift, "admitted")


def _protocol_fraction(value):
    if (type(value) is not str or len(value) > 80
            or re.fullmatch(r"-?(?:0|[1-9][0-9]*)(?:/[1-9][0-9]*)?", value) is None):
        raise ValueError("canonical_protocol_fraction")
    parsed = rational(F(value))
    if str(parsed) != value:
        raise ValueError("canonical_protocol_fraction")
    return parsed


def from_protocol(protocol):
    """Read canonical exact numeric inputs; no execution or authorization follows."""
    scales = tuple(_protocol_fraction(p) for p in protocol["scales"])
    alpha = _protocol_fraction(protocol["alpha"])
    endpoints = []
    for prefix in ("old", "new"):
        endpoints.append(AffineEndpoint(
            tuple(tuple(_protocol_fraction(x) for x in row) for row in protocol[prefix+"_A"]),
            tuple(_protocol_fraction(x) for x in protocol[prefix+"_b"]), scales, alpha))
    active = protocol["old_active"]
    if (type(active) is not list
            or any(type(i) is not int or not 0 <= i < len(scales) for i in active)
            or len(set(active)) != len(active)):
        raise ValueError("protocol_old_active")
    inactive = tuple(i for i in range(len(scales)) if i not in active)
    return FunctionalBirth(*endpoints, inactive)
