"""Independent rational constraints, not the candidate's rounding algorithm."""

from fractions import Fraction
from math import gcd
from .q_contract import SEMANTIC_CHECK_LIMIT
from .q_io import require


class Checks:
    def __init__(self, checkpoint):
        self.checkpoint, self.count, self.categories = checkpoint, 0, {}

    def __call__(self, condition, code):
        self.checkpoint()
        self.count += 1
        require(self.count <= SEMANTIC_CHECK_LIMIT, "INDEPENDENT_CHECK_COUNT")
        self.categories[code] = self.categories.get(code, 0) + 1
        require(condition is True, "INDEPENDENT:" + code)


def ratio(value, check):
    n, d = value.numerator, value.denominator
    check(type(n) is int and type(d) is int and d > 0 and
          n.bit_length() <= 524352 and d.bit_length() <= 524352, "ratio.domain")
    check(gcd(abs(n), d) == 1, "ratio.canonical")
    return Fraction(n, d)


def flat(cube):
    return tuple(value for matrix in cube for row in matrix for value in row)


def shapes(value, n, y, check):
    check(type(value.belief) is tuple and len(value.belief) == n, "shape.belief")
    for cube, a, b, c in ((value.kernel, n, n, y), (value.critics, y, n, n)):
        check(type(cube) is tuple and len(cube) == a, "shape.cube")
        for matrix in cube:
            check(type(matrix) is tuple and len(matrix) == b, "shape.matrix")
            for row in matrix:
                check(type(row) is tuple and len(row) == c, "shape.row")


def probability_row(original, counts, errors, l1, quantum, check):
    check(len(original) == len(counts) == len(errors), "probability.shape")
    check(sum(original, Fraction(0)) == 1 and sum(counts) == quantum, "probability.mass")
    floors, remainders, raised, actual_errors = [], [], [], []
    for index, (value, count, recorded) in enumerate(zip(original, counts, errors)):
        check(type(value) is Fraction and 0 <= value <= 1 and type(count) is int,
              "probability.coordinate_type")
        floor = (quantum * value.numerator) // value.denominator
        remainder = quantum * value - floor
        check(0 <= count <= quantum and count in (floor, floor + 1), "probability.floor_or_ceil")
        check(value != 0 or count == 0, "probability.no_support_expansion")
        difference = Fraction(count, quantum) - value
        check(abs(difference) < Fraction(1, quantum), "probability.strict_error")
        check(ratio(recorded, check) == difference, "probability.recorded_error")
        floors.append(floor)
        remainders.append(remainder)
        raised.append(count == floor + 1)
        actual_errors.append(difference)
    check(sum(raised) == quantum - sum(floors), "probability.increment_count")
    # Pairwise winners/losers, no recreation of the candidate insertion sort.
    for i, up in enumerate(raised):
        for j, other_up in enumerate(raised):
            if up and not other_up:
                check(remainders[i] > remainders[j] or
                      (remainders[i] == remainders[j] and i < j), "probability.stable_rank")
    error_sum = sum((abs(x) for x in actual_errors), Fraction(0))
    check(ratio(l1, check) == error_sum and error_sum < Fraction(len(original), quantum), "probability.row_l1")
    return tuple(i for i, (v, c) in enumerate(zip(original, counts)) if v > 0 and c == 0)


def endpoint(original, grid, errors, quantum, check):
    n, y = len(original.belief), len(original.kernel[0][0])
    dropped_b = probability_row(original.belief, grid.belief, errors.belief, errors.belief_l1, quantum, check)
    check(dropped_b == errors.dropped_belief, "endpoint.dropped_belief")
    dropped_k = []
    for x in range(n):
        values = tuple(v for row in original.kernel[x] for v in row)
        counts = tuple(v for row in grid.kernel[x] for v in row)
        recorded = tuple(v for row in errors.kernel[x] for v in row)
        lost = probability_row(values, counts, recorded, errors.kernel_row_l1[x], quantum, check)
        dropped_k.extend((x, j // y, j % y) for j in lost)
    check(tuple(dropped_k) == errors.dropped_kernel, "endpoint.dropped_kernel")
    magnitudes = []
    for source, count, recorded in zip(flat(original.critics), flat(grid.critics), flat(errors.critics)):
        check(type(count) is int and -4 * quantum <= count <= 0, "critic.grid_box")
        magnitude = -quantum * source
        # The unique nearest nonnegative integer, choosing the upper one on a tie.
        k = -count
        check(Fraction(2 * k - 1, 2) <= magnitude < Fraction(2 * k + 1, 2), "critic.half_up_interval")
        difference = Fraction(count, quantum) - source
        check(ratio(recorded, check) == difference, "critic.recorded_error")
        check(abs(difference) <= Fraction(1, 2 * quantum), "critic.error_bound")
        magnitudes.append(abs(difference))
    check(ratio(errors.critic_max_abs, check) == max(magnitudes), "critic.maximum_error")


def semantic_check(request, result, check):
    from dyadic_endpoint_v1.contract import QuantizedBridge, EndpointGrid, EndpointErrors, QuantizationBounds
    quantum, step = 1 << request.q, request.parameter_step
    n, y = len(request.base.belief), len(request.outcome_ids)
    check(type(result) is QuantizedBridge and type(result.bounds) is QuantizationBounds, "identity.nominal_result")
    for grid, errors in ((result.base_grid, result.base_errors), (result.end_grid, result.end_errors)):
        check(type(grid) is EndpointGrid and type(errors) is EndpointErrors, "identity.nominal_endpoint")
        shapes(grid, n, y, check)
        shapes(errors, n, y, check)
        check(type(errors.kernel_row_l1) is tuple and len(errors.kernel_row_l1) == n, "shape.row_l1")
    check((result.q, result.r, result.binding) == (request.q, request.r, request.binding), "identity.request")
    check(result.execution_authority == "DENY_ALL" and result.full_host_cost is None and
          result.physical_calibration is None and result.upstream_error_evidence_verified is None,
          "identity.unknown_authority")
    check(result.scope == "PYTHON_JOINTDIRECTION_DYADIC_ENDPOINTS_ONLY", "identity.scope")
    endpoint(request.base, result.base_grid, result.base_errors, quantum, check)
    endpoint(request.end, result.end_grid, result.end_errors, quantum, check)
    b = result.backend
    shapes(b, n, y, check)
    check(b.outcome_ids == request.outcome_ids and b.feasible_radius == step, "backend.identity")
    sets = ((result.base_grid.belief, result.end_grid.belief, b.belief, b.belief_direction),
            (flat(result.base_grid.kernel), flat(result.end_grid.kernel), flat(b.kernel), flat(b.kernel_direction)),
            (flat(result.base_grid.critics), flat(result.end_grid.critics), flat(b.critics), flat(b.critic_direction)))
    for old, new, values, directions in sets:
        check(len(old) == len(new) == len(values) == len(directions), "backend.coordinate_count")
        for a, e, v, dv in zip(old, new, values, directions):
            check(type(v) is Fraction and type(dv) is Fraction, "backend.fraction_type")
            check(max(v.numerator.bit_length(), v.denominator.bit_length(),
                      dv.numerator.bit_length(), dv.denominator.bit_length()) <= 64, "backend.bits64")
            check(v == Fraction(a, quantum) and v + step * dv == Fraction(e, quantum), "backend.endpoint_equation")
    expected = (Fraction(n, quantum), Fraction(n * y, quantum), Fraction(2 * n, quantum) / step,
                Fraction(2 * n * y, quantum) / step, Fraction(1, 2 * quantum), Fraction(1, quantum) / step)
    fields = ("belief_endpoint_l1", "kernel_endpoint_row_l1", "belief_secant_l1",
              "kernel_secant_row_l1", "critic_endpoint_max", "critic_secant_max")
    for field, wanted in zip(fields, expected):
        check(ratio(getattr(result.bounds, field), check) == wanted, "bounds.endpoint_secant")
    check(result.bounds.scope == "RELATIVE_TO_SUPPLIED_ENDPOINTS_AND_THEIR_SECANT_ONLY", "bounds.scope")
