"""The frozen HOLD equations with owned failure counters; no new policy.

Only named checkpoints, receipt ownership and failure reporting are new.
The scalar equations, traversal and successful work counters are unchanged.
"""
from dataclasses import dataclass
from fractions import Fraction as F
import time
import traceback

from research.cell_system_audit_20261223.finite_future_v1.finite_future import (
    BudgetExceeded, HOLD, MAX_BITS, Memory, Model, RESET, WRITE, transition,
)
from research.cell_system_audit_20261223.moment_future_v1.moment_future import (
    MomentBelief, TagMoments, _probability,
)
from research.cell_system_audit_20261223.hold_policy_tail_v1.hold_policy import HoldEvaluation


class _ResourceStop(BudgetExceeded):
    def __init__(self, kind, checkpoint):
        self.kind = kind
        super().__init__(kind + " at " + checkpoint)


class _Meter:
    def __init__(self, cap, phase):
        self.cap, self.phase, self.last_checkpoint = cap, phase, None
        self.stats = dict(work_units=0, scalar_checks=0, peak_checked_scalar_bits=0)

    def charge(self, kind, count=1):
        if count != 1:
            raise ArithmeticError("this version reserves one failing checkpoint only")
        self.stats[kind] += 1
        self.stats["work_units"] += 1
        self.last_checkpoint = self.phase + ":" + kind + ":" + str(self.stats["work_units"])
        if self.stats["work_units"] > self.cap:
            raise _ResourceStop("work_limit", self.last_checkpoint)

    def checked(self, value):
        self.charge("scalar_checks")
        size = max(value.numerator.bit_length(), value.denominator.bit_length())
        self.stats["peak_checked_scalar_bits"] = max(self.stats["peak_checked_scalar_bits"], size)
        if size > MAX_BITS:
            raise _ResourceStop("checked_bits_limit", self.last_checkpoint)
        return value


@dataclass(frozen=True)
class Attempt:
    status: str
    value: object | None
    counters: tuple
    last_checkpoint: str | None
    error_type: str | None
    error_message: str | None
    error_traceback: str | None
    wall_ns: int
    cpu_ns: int


def _attempt(meter, operation):
    started, cpu = time.perf_counter_ns(), time.process_time_ns()
    value, error_type, error_message, detail = None, None, None, None
    try:
        value, status = operation(), "complete"
    except _ResourceStop as error:
        status, error_type, error_message = error.kind, type(error).__name__, str(error)
        detail = traceback.format_exc()
    except Exception as error:
        status, error_type, error_message = "internal_error", type(error).__name__, str(error)
        detail = traceback.format_exc()
    return Attempt(status, value, tuple(sorted(meter.stats.items())), meter.last_checkpoint,
                   error_type, error_message, detail, time.perf_counter_ns()-started,
                   time.process_time_ns()-cpu)


def attempt_hold(model, belief, memory, payload, discount, cost, *, root_mass, max_work):
    meter = _Meter(max_work, "validation")
    return _attempt(meter, lambda: _evaluate(meter, model, belief, memory, payload,
                                            discount, cost, root_mass, max_work))


def _evaluate(meter, model, belief, memory, payload, discount, cost, root_mass, max_work):
    """Return exact costs for each root action followed forever by HOLD.

    Moments include time zero. Observations are deliberately ignored only by
    this legal fixed policy, never by the lower-bound planner. Work/bit limits
    are explicit logical checkpoints, not CPU, wall-clock or total RAM bounds.
    """
    if not isinstance(model, Model) or not isinstance(belief, MomentBelief):
        raise ValueError("declared passive model and validated moment belief")
    if (not isinstance(memory, Memory)
            or model.payload_scale != belief.payload_scale
            or type(payload) is not int or abs(payload) > model.payload_scale
            or max(abs(memory.first), abs(memory.latest)) > model.payload_scale
            or type(max_work) is not int or not 1 <= max_work <= 1000000):
        raise ValueError("known actual memory, common scale and logical budget")
    for value in (discount, cost, root_mass):
        _probability(value)
    if discount == 1:
        raise ValueError("fixed-policy discounted evaluation requires gamma < 1")
    tags = tuple(sorted({edge.source for edge in model.edges}))
    positions = {tag: i for i, tag in enumerate(tags)}
    if any(row.tag not in positions for row in belief.rows):
        raise ValueError("initial tag absent from declared model")
    n = len(tags)
    meter.stats.update(work_units=0, scalar_checks=0, edge_visits=0,
                 coefficient_updates=0, linear_combination_terms=0,
                 elimination_terms=0, pivot_comparisons=0, root_action_terms=0,
                 linear_systems=0, right_hand_sides=0,
                 declared_tags=n, coefficient_matrix_cells=6*n*n,
                 peak_augmented_cells=0, output_moment_scalars=7*n,
                 peak_checked_scalar_bits=0)
    stats, charge, checked = meter.stats, meter.charge, meter.checked
    meter.phase = "input_scalars"

    for value in (discount, cost, root_mass,
                  *(edge.probability for edge in model.edges),
                  *(value for row in belief.rows for value in row.values)):
        checked(value)
    context = (model, belief, memory, payload, discount, cost, root_mass)
    if not root_mass:
        # Validate the public inputs, but allocate no coefficient matrices.
        stats["coefficient_matrix_cells"] = 0
        return HoldEvaluation((F(0),)*3,
                              tuple(TagMoments(t, (F(0),)*7) for t in tags),
                              False, context, tuple(sorted(stats.items())))

    total, holds, write0, write1, write2 = (
        [[F(0) for _ in tags] for _ in tags] for _ in range(5)
    )

    def add(matrix, row, column, value):
        charge("coefficient_updates")
        matrix[row][column] = checked(matrix[row][column] + value)

    meter.phase = "coefficients"
    for edge in model.edges:
        charge("edge_visits")
        source, target = positions[edge.source], positions[edge.target]
        add(total, target, source, edge.probability)
        if edge.event == HOLD:
            add(holds, target, source, edge.probability)
        elif edge.event == WRITE:
            add(write0, target, source, edge.probability)
            add(write1, target, source, checked(edge.probability * edge.payload))
            add(write2, target, source,
                checked(edge.probability * edge.payload * edge.payload))
    meter.phase = "surviving_matrix"
    surviving = [[checked(holds[i][j] + write0[i][j]) for j in range(n)]
                 for i in range(n)]
    meter.phase = "scaled_roots"
    roots = [[F(0) for _ in tags] for _ in range(6)]
    for row in belief.rows:
        for vector, coordinate in zip(roots, (0, 1, 2, 3, 5, 6), strict=True):
            vector[positions[row.tag]] = checked(root_mass * row.values[coordinate])
    w, valid, first, first2, latest, latest2 = roots

    def multiply(matrix, vector):
        result = []
        for row in matrix:
            value = F(0)
            for coefficient, item in zip(row, vector, strict=True):
                charge("linear_combination_terms")
                value = checked(value + checked(coefficient * item))
            result.append(value)
        return result

    def rhs(initial, extra):
        return [checked(a + checked(discount*b))
                for a, b in zip(initial, extra, strict=True)]

    def solve(matrix, columns):
        # Standard bounded Gauss-Jordan elimination, with exact rational data.
        stats["linear_systems"] += 1
        stats["right_hand_sides"] += len(columns)
        width = n + len(columns)
        stats["peak_augmented_cells"] = max(stats["peak_augmented_cells"], n*width)
        augmented = [[checked(F(i == j) - checked(discount*matrix[i][j]))
                      for j in range(n)] + [vector[i] for vector in columns]
                     for i in range(n)]
        for column in range(n):
            pivot = None
            for row in range(column, n):
                charge("pivot_comparisons")
                if augmented[row][column]:
                    pivot = row
                    break
            if pivot is None:
                raise ArithmeticError("declared discounted system unexpectedly singular")
            augmented[column], augmented[pivot] = augmented[pivot], augmented[column]
            divisor = augmented[column][column]
            for j in range(column, width):
                charge("elimination_terms")
                augmented[column][j] = checked(augmented[column][j] / divisor)
            for row in range(n):
                if row == column:
                    continue
                charge("pivot_comparisons")
                factor = augmented[row][column]
                if not factor:
                    continue
                for j in range(column, width):
                    charge("elimination_terms")
                    augmented[row][j] = checked(
                        augmented[row][j] - checked(factor*augmented[column][j]))
        return tuple(tuple(augmented[i][n+j] for i in range(n))
                     for j in range(len(columns)))

    meter.phase = "total_system"
    (zw,) = solve(total, (w,))
    meter.phase = "hold_rhs_and_system"
    zv, zl, zsl = solve(holds, (
        rhs(valid, multiply(write0, zw)),
        rhs(latest, multiply(write1, zw)),
        rhs(latest2, multiply(write2, zw)),
    ))
    meter.phase = "surviving_rhs_and_system"
    invalid = [checked(a-b) for a, b in zip(zw, zv, strict=True)]
    zf, zsf = solve(surviving, (
        rhs(first, multiply(write1, invalid)),
        rhs(first2, multiply(write2, invalid)),
    ))
    occupancy = tuple(TagMoments(tag, (zw[i], zv[i], zf[i], zsf[i],
                                      zv[i], zl[i], zsl[i]))
                      for i, tag in enumerate(tags))
    meter.phase = "mass_conservation"
    mass = checked(sum(zw, F(0)))
    expected_mass = checked(root_mass / checked(1-discount))
    if mass != expected_mass:
        raise ArithmeticError("discounted mass conservation")
    values = []
    for action in (HOLD, WRITE, RESET):
        meter.phase = "root_action_" + str(action)
        after, calls = transition(memory, action, payload)
        value, y, scale2 = F(0), int(after.valid), model.payload_scale**2
        for row in occupancy:
            w0, vf, mf, sf, vl, ml, sl = row.values
            for actual, v, mean, second in ((after.first, vf, mf, sf),
                                           (after.latest, vl, ml, sl)):
                charge("root_action_terms")
                numeric = checked((actual*actual*w0 - 2*actual*mean + second) / scale2)
                value = checked(value + checked((numeric + y*w0 + v - 2*y*v)/10))
        value = checked(value + checked(mass*cost*F(2, 5)))
        # Root action is at time zero; its extra calls are not discounted.
        value = checked(value + checked(root_mass*cost*F(calls-2, 5)))
        values.append(value)
    return HoldEvaluation(tuple(values), occupancy, True, context,
                          tuple(sorted(stats.items())))
