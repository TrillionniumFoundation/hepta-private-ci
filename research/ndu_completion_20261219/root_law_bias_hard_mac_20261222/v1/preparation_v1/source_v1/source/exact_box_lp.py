"""Source only: deterministic rational Bland simplex for the homogeneous three-guard box LP."""
from fractions import Fraction as F
import time
from exact_cost import DIM, need, record, vector
from direction_certificate import certificate, zero_optimum

PIVOT_CAP, FRACTION_BITS = 20000, 16384
SCALAR_CAP = 700_000_000


class Arithmetic:
    def __init__(self, checkpoint):
        self.checkpoint = checkpoint
        self.attempted = self.returned = self.largest_bits = 0

    def checked(self, value):
        need(type(value) is F, "rational_scalar")
        bits = max(abs(value.numerator).bit_length(), value.denominator.bit_length())
        self.largest_bits = max(self.largest_bits, bits)
        need(bits <= FRACTION_BITS, "fraction_bit_cap")
        return value

    def operation(self, kind, a, b):
        need(self.attempted < SCALAR_CAP, "registered_scalar_cap")
        self.attempted += 1
        if self.attempted % 256 == 1:
            self.checkpoint()
        value = a * b if kind == "mul" else a - b if kind == "sub" else a / b
        value = self.checked(value)
        self.returned += 1
        return value

    def report(self):
        return dict(registered_scalar_attempted=self.attempted,
                    registered_scalar_returned=self.returned,
                    maximum_fraction_bits=self.largest_bits,
                    scope="Registered exact scalar multiply/subtract/divide only; not all CPU.")


def clean(values):
    return {key: value for key, value in values.items() if value != 0}


def subtract_multiple(left, factor, right, work):
    result = {}
    for key in sorted(set(left) | set(right)):
        value = work.operation("sub", left.get(key, F(0)),
                               work.operation("mul", factor, right.get(key, F(0))))
        if value:
            result[key] = value
    return result


def solve(g0, g1, g2, cost, radius, checkpoint, reserve, emit, state):
    """Callbacks must durably reserve before work and preserve failures/owner checks."""
    wall, cpu = time.perf_counter_ns(), time.process_time_ns()
    need(callable(checkpoint) and callable(reserve) and callable(emit)
         and type(state) is dict and not state, "fresh_observed_solver_callbacks")
    gradients = tuple(vector(g) for g in (g0, g1, g2, cost))
    need(type(radius) is F and radius == F(1, 16), "one_frozen_positive_radius")
    checkpoint()
    arithmetic = Arithmetic(checkpoint)
    for row in gradients:
        for value in row:
            arithmetic.checked(value)
    reserve(dict(phase="LP_initialization_and_certificate",registered_scalar_upper=20000))
    normals = (gradients[1], gradients[2], tuple(-v for v in gradients[3]))
    variable_count, row_count = 2 * DIM, 3 + 2 * DIM
    rows, rhs = [], []
    for normal in normals:
        rows.append(clean({j: arithmetic.operation("mul", -radius, normal[j]) for j in range(DIM)}
            | {DIM + j: arithmetic.operation("mul", radius, normal[j]) for j in range(DIM)}))
        rhs.append(F(0))
    for j in range(variable_count):
        rows.append({j: F(1)})
        rhs.append(F(1))
    basic = list(range(variable_count, variable_count + row_count))
    reduced = clean({j: arithmetic.operation("mul", radius, gradients[0][j]) for j in range(DIM)}
        | {DIM + j: arithmetic.operation("mul", -radius, gradients[0][j]) for j in range(DIM)})
    value, pivots = F(0), 0
    state.update(status="initialized",completed_pivots=0,last_pivot=None,
                 basic_variables=list(basic),current_objective=record(value))
    try:
        while True:
            checkpoint()
            eligible = [key for key, coefficient in reduced.items() if coefficient > 0]
            if not eligible:
                break
            need(pivots < PIVOT_CAP, "exact_pivot_cap")
            entering = min(eligible)
            bound = 2 * (row_count + 1) * (variable_count + 1) + variable_count + 1 + row_count
            reservation = dict(phase="LP_pivot",index=pivots,entering=entering,
                               registered_scalar_upper=bound)
            reserve(reservation)
            state.update(status="pivot_reserved",active_reservation=reservation)
            candidates = []
            for index, row in enumerate(rows):
                coefficient = row.get(entering, F(0))
                if coefficient > 0:
                    ratio = arithmetic.operation("div", rhs[index], coefficient)
                    candidates.append((ratio, basic[index], index))
            need(candidates, "boxed_LP_must_not_be_unbounded")
            ratio, leaving, pivot_index = min(candidates)
            divisor = rows[pivot_index][entering]
            replacement = {key: arithmetic.operation("div", coefficient, divisor)
                           for key, coefficient in rows[pivot_index].items() if key != entering}
            replacement[leaving] = arithmetic.operation("div", F(1), divisor)
            replacement = clean(replacement)
            new_rhs = arithmetic.operation("div", rhs[pivot_index], divisor)
            updated_rows, updated_rhs = [], []
            for index, row in enumerate(rows):
                checkpoint()
                if index == pivot_index:
                    updated_rows.append(replacement)
                    updated_rhs.append(new_rhs)
                    continue
                multiplier = row.get(entering, F(0))
                retained = {key: coefficient for key, coefficient in row.items() if key != entering}
                if multiplier:
                    updated_rows.append(subtract_multiple(retained, multiplier, replacement, arithmetic))
                    updated_rhs.append(arithmetic.operation("sub", rhs[index],
                        arithmetic.operation("mul", multiplier, new_rhs)))
                else:
                    updated_rows.append(retained)
                    updated_rhs.append(rhs[index])
            coefficient = reduced[entering]
            new_reduced = subtract_multiple({key: v for key, v in reduced.items() if key != entering},
                                           coefficient, replacement, arithmetic)
            new_value = arithmetic.operation("sub", value,
                arithmetic.operation("mul", -coefficient, new_rhs))
            new_basic = list(basic)
            new_basic[pivot_index] = entering
            need(len(set(new_basic)) == row_count and all(v >= 0 for v in updated_rhs)
                 and new_value >= value and all(not set(row) & set(new_basic) for row in updated_rows),
                 "exact_primal_dictionary_invariants")
            rows, rhs, reduced, basic, value = updated_rows, updated_rhs, new_reduced, new_basic, new_value
            pivots += 1
            event = dict(index=pivots-1,entering=entering,leaving=leaving,
                         step=record(ratio),objective=record(value),arithmetic=arithmetic.report())
            state.update(status="pivot_complete",completed_pivots=pivots,last_pivot=event,
                         basic_variables=list(basic),current_objective=record(value))
            state.pop("active_reservation", None)
            emit(event)
        solution = {key: entry for key, entry in zip(basic, rhs)}
        point = tuple(radius * (solution.get(j, F(0)) - solution.get(DIM+j, F(0))) for j in range(DIM))
        dual = tuple(-reduced.get(variable_count+i, F(0)) for i in range(3))
        proof = certificate(*gradients, radius, (F(0),)*3, point, dual)
        need(value == sum((a*b for a,b in zip(gradients[0],point)), F(0)), "simplex_primal_value")
        zero = zero_optimum(*gradients, radius, dual) if value == 0 else None
        checkpoint()
        state.update(status="complete",complete=True,certificate=proof)
        answer = dict(schema="hepta.hard-mac.exact-weak-box-LP.v1",complete=True,
            profile="weak_quality_pixel_cost",radius=record(radius),margins=[record(F(0))]*3,
            primal=[record(v) for v in point],dual=[record(v) for v in dual],
            certificate=proof,zero_optimum_certificate=zero,pivots=pivots,
            algorithm="primal dictionary; d=r(y-z); y,z in [0,1]; smallest-index Bland entering/leaving",
            arithmetic=arithmetic.report(),model_calls=0,reverse_api_calls=0)
    except BaseException as error:
        state.update(status="failed_incomplete",complete=False,
                     failure=dict(type=type(error).__name__,message=str(error)))
        raise
    finally:
        state.update(arithmetic=arithmetic.report(),wall_ns=time.perf_counter_ns()-wall,
                     cpu_ns=time.process_time_ns()-cpu)

    answer.update(state=dict(state),wall_ns=state["wall_ns"],cpu_ns=state["cpu_ns"])
    return answer
