"""Source-only strict-margin LP; no implicit invocation, model, files or network.
Dictionary/pivot kernel follows frozen exact_box_lp.py SHA256
90444b25c8a001bd57e550bd818a201576779b5ef431fdef1fc6c8bb8d4a36d3.
This new objective, four rows, normalization and certificate have not been executed.
"""
from fractions import Fraction as F
import time
from margin_certificate import DIM, ProofArithmetic, certificate, need, record, rows, zero_row_certificate

PIVOT_CAP, FRACTION_BITS = 20000, 16384
SCALAR_CAP = 700_000_000


class Arithmetic:
    def __init__(self, checkpoint):
        self.checkpoint = checkpoint
        self.attempted = self.returned = self.largest_bits = self.checked_values = 0

    def checked(self, value):
        self.checked_values += 1
        need(type(value) is F, "rational_scalar")
        bits = max(abs(value.numerator).bit_length(), value.denominator.bit_length())
        self.largest_bits = max(self.largest_bits, bits)
        need(bits <= FRACTION_BITS, "fraction_bit_cap")
        return value

    def operation(self, kind, a, b):
        need(kind in ("mul", "sub", "div"), "registered_operation_kind")
        need(self.attempted < SCALAR_CAP, "registered_scalar_cap")
        self.attempted += 1
        if self.attempted % 256 == 1:
            self.checkpoint()
        value = a * b if kind == "mul" else a - b if kind == "sub" else a / b
        value = self.checked(value)
        self.returned += 1
        return value

    def report(self):
        return {"registered_scalar_attempted": self.attempted,
                "registered_scalar_returned": self.returned,
                "maximum_fraction_bits": self.largest_bits, "checked_values": self.checked_values,
                "scope": "Normalization/pivot/terminal mul/sub/div only; checked_values separate; not proof work or all CPU."}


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


def solve(g0, g1, g2, cost, checkpoint, reserve, emit, state):
    """Owner supplies durable reservation, deadline/caps, append-only events, fresh state.
    Any exception propagates as incomplete/unresolved; it is never a zero-margin proof.
    """
    wall, cpu = time.perf_counter_ns(), time.process_time_ns()
    need(callable(checkpoint) and callable(reserve) and callable(emit)
         and type(state) is dict and not state, "fresh_observed_solver_callbacks")
    arithmetic = Arithmetic(checkpoint)
    proof_work = ProofArithmetic()
    try:
        checkpoint()
        original = rows(g0, g1, g2, cost)
        for row in original:
            for value in row:
                arithmetic.checked(value)
        reservation = {"phase": "strict_margin_initialization_and_certificate",
                       "registered_scalar_upper": 20000, "proof_fraction_checks_upper": 20000}
        reserve(reservation)
        state.update(status="initialization_reserved", active_reservation=reservation)
        norms = []
        for row in original:
            norm = F(0)
            for value in row:
                norm = arithmetic.operation("sub", norm, arithmetic.checked(-arithmetic.checked(abs(value))))
            norms.append(norm)
        if any(norm == 0 for norm in norms):
            proof = zero_row_certificate(original, proof_work)
            checkpoint()
            state.update(status="complete", complete=True, certificate=proof,
                         completed_pivots=0)
            state.pop("active_reservation", None)
            answer = {"schema": "hepta.hard-mac.strict-reference-margin.v1",
                      "complete": True, "status": proof["status"], "certificate": proof,
                      "pivots": 0, "maxmin_LP_solved": False,
                      "model_calls": 0, "reverse_api_calls": 0}
        else:
            normal = tuple(tuple(arithmetic.operation("div", x, norm) for x in row)
                           for row, norm in zip(original, norms, strict=True))
            answer = dictionary(normal, original, checkpoint, reserve, emit, state, arithmetic, proof_work)
    except BaseException as error:
        state.update(status="unresolved_incomplete", complete=False,
                     failure={"type": type(error).__name__, "message": str(error)})
        raise
    finally:
        state.update(arithmetic=arithmetic.report(), certificate_fraction_checks=proof_work.report(), wall_ns=time.perf_counter_ns()-wall,
                     cpu_ns=time.process_time_ns()-cpu)
    answer.update(state=dict(state), arithmetic=arithmetic.report(),
                  wall_ns=state["wall_ns"], cpu_ns=state["cpu_ns"])
    return answer


def dictionary(normal, original, checkpoint, reserve, emit, state, arithmetic, proof_work):
    variable_count, row_count = 2 * DIM + 1, 4 + 2 * DIM
    kappa_variable = 2 * DIM
    tableau, rhs = [], []
    for normal_row in normal:
        tableau.append(clean({j: arithmetic.checked(-normal_row[j]) for j in range(DIM)}
            | {DIM+j: normal_row[j] for j in range(DIM)} | {kappa_variable: F(1)}))
        rhs.append(F(0))
    for j in range(2 * DIM):
        tableau.append({j: F(1)})
        rhs.append(F(1))
    basic = list(range(variable_count, variable_count + row_count))
    reduced = {kappa_variable: F(1)}
    value, pivots = F(0), 0
    state.update(status="initialized", completed_pivots=0, last_pivot=None,
                 basic_variables=list(basic), current_objective=record(value))
    state.pop("active_reservation", None)
    while True:
        checkpoint()
        eligible = [key for key, coefficient in reduced.items() if coefficient > 0]
        if not eligible:
            break
        need(pivots < PIVOT_CAP, "exact_pivot_cap")
        entering = min(eligible)
        bound = 2 * (row_count + 1) * (variable_count + 1) + variable_count + 1 + row_count
        reservation = {"phase": "strict_margin_pivot", "index": pivots, "entering": entering,
                       "registered_scalar_upper": bound}
        reserve(reservation)
        state.update(status="pivot_reserved", active_reservation=reservation)
        candidates = []
        for index, row in enumerate(tableau):
            coefficient = row.get(entering, F(0))
            if coefficient > 0:
                ratio = arithmetic.operation("div", rhs[index], coefficient)
                candidates.append((ratio, basic[index], index))
        need(candidates, "normalized_margin_LP_must_be_bounded")
        ratio, leaving, pivot_index = min(candidates)
        divisor = tableau[pivot_index][entering]
        replacement = {key: arithmetic.operation("div", coefficient, divisor)
                       for key, coefficient in tableau[pivot_index].items() if key != entering}
        replacement[leaving] = arithmetic.operation("div", F(1), divisor)
        replacement = clean(replacement)
        new_rhs = arithmetic.operation("div", rhs[pivot_index], divisor)
        updated_rows, updated_rhs = [], []
        for index, row in enumerate(tableau):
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
            arithmetic.operation("mul", arithmetic.checked(-coefficient), new_rhs))
        new_basic = list(basic)
        new_basic[pivot_index] = entering
        need(len(set(new_basic)) == row_count and all(v >= 0 for v in updated_rhs)
             and new_value >= value and all(not set(row) & set(new_basic) for row in updated_rows)
             and not set(new_reduced) & set(new_basic),
             "exact_primal_dictionary_invariants")
        tableau, rhs, reduced, basic, value = updated_rows, updated_rhs, new_reduced, new_basic, new_value
        pivots += 1
        event = {"index": pivots-1, "entering": entering, "leaving": leaving,
                 "step": record(ratio), "objective": record(value), "arithmetic": arithmetic.report()}
        state.update(status="pivot_complete", completed_pivots=pivots, last_pivot=event,
                     basic_variables=list(basic), current_objective=record(value))
        state.pop("active_reservation", None)
        emit(event)
    solution = dict(zip(basic, rhs, strict=True))
    point = tuple(arithmetic.operation("sub", solution.get(j, F(0)), solution.get(DIM+j, F(0)))
                  for j in range(DIM))
    need(solution.get(kappa_variable, F(0)) == value, "simplex_kappa_value")
    raw_weights = tuple(arithmetic.checked(-reduced.get(variable_count+i, F(0))) for i in range(4))
    total = F(0)
    for weight in raw_weights:
        total = arithmetic.operation("sub", total, arithmetic.checked(-weight))
    need(all(x >= 0 for x in raw_weights) and total >= 1, "raw_dual_sum_at_least_one")
    weights = tuple(arithmetic.operation("div", x, total) for x in raw_weights)
    if value > 0:
        need(total == 1, "positive_kappa_dual_complementarity")
    proof = certificate(original, point, value, weights, proof_work)
    checkpoint()
    state.update(status="complete", complete=True, certificate=proof)
    return {"schema": "hepta.hard-mac.strict-reference-margin.v1", "complete": True,
            "status": proof["status"], "certificate": proof, "pivots": pivots,
            "maxmin_LP_solved": True, "raw_dual_weights": [record(x) for x in raw_weights],
            "raw_dual_sum": record(total),
            "algorithm": "Exact Bland dictionary; u=y-z, 0<=y,z<=1, kappa>=0; four normalized rows",
            "model_calls": 0, "reverse_api_calls": 0}
