"""DRAFT: one rounded exact-gradient GD128 endpoint on the frozen S48 target.

No I/O, model, NumPy, randomness, matrix reconstruction, direct projection,
or quality evaluation. Original authentication/owner are still separate
review gates. This is not traditional float64 GEMM training.
"""
from fractions import Fraction as F
import hashlib
import struct
import inner_primal as RN

ROWS, COLS, SUPPORT_SIZE, STEPS = 657, 147, 48, 128
MAX_BITS, MAX_OPS = 16384, 5000000
TAU, U, HALF_ETA = F(1, 1 << 52), F(1, 1 << 53), F(1, 1 << 1075)
SUPPORT = (5, 12, 24, 35, 36, 37, 38, 71, 76, 91, 115, 147, 168, 180,
           196, 219, 238, 261, 280, 290, 291, 311, 338, 352, 358, 369,
           386, 439, 449, 454, 459, 466, 487, 507, 509, 517, 527, 542,
           567, 577, 587, 588, 591, 596, 614, 625, 637, 643)


class ArithmeticLimit(RuntimeError):
    pass


class Arithmetic:
    """Count rational primitives; Fraction/gcd/RN internals remain owner CPU."""
    def __init__(self, work, budget, bit_cap=MAX_BITS, operation_cap=MAX_OPS):
        if type(work) is not dict or work or not callable(budget):
            raise ValueError("empty work and budget required")
        if (type(bit_cap) is not int or not 1 <= bit_cap <= MAX_BITS
                or type(operation_cap) is not int or not 1 <= operation_cap <= MAX_OPS):
            raise ValueError("fixed caps may only be lowered by public controls")
        self.work, self.budget = work, budget
        self.bit_cap, self.operation_cap = bit_cap, operation_cap
        work.update(primitive_attempts=0, primitives_completed=0,
                    primitive_cap_refusals=0, maximum_retained_bits=0,
                    input_values_checked=0)

    def checked(self, value):
        if type(value) not in (int, F):
            raise TypeError("exact int/Fraction only, not float/bool")
        value = F(value)
        bits = max(abs(value.numerator).bit_length(), value.denominator.bit_length())
        if bits > self.bit_cap:
            self.work["rejected_retained_bits"] = bits
            raise ArithmeticLimit("rational retained-bit cap")
        self.work["maximum_retained_bits"] = max(bits, self.work["maximum_retained_bits"])
        return value

    def input(self, value):
        self.work["input_values_checked"] += 1
        if self.work["input_values_checked"] % 128 == 0:
            self.budget()
        return self.checked(value)

    def op(self, operation, left, right):
        self.work["primitive_attempts"] += 1
        if self.work["primitive_attempts"] > self.operation_cap:
            self.work["primitive_cap_refusals"] += 1
            raise ArithmeticLimit("rational primitive cap")
        if self.work["primitive_attempts"] % 128 == 1:
            self.budget()
        left, right = self.checked(left), self.checked(right)
        if operation == "add":
            out = left + right
        elif operation == "sub":
            out = left - right
        elif operation == "mul":
            out = left * right
        elif operation == "div":
            out = left / right
        else:
            raise ValueError("operation")
        out = self.checked(out)
        self.work["primitives_completed"] += 1
        return out

    def add(self, a, b): return self.op("add", a, b)
    def sub(self, a, b): return self.op("sub", a, b)
    def mul(self, a, b): return self.op("mul", a, b)
    def div(self, a, b): return self.op("div", a, b)

    def total(self, values):
        out = F(0)
        for v in values:
            out = self.add(out, v)
        return out

    def dot(self, a, b):
        if len(a) != len(b):
            raise ValueError("dot shape")
        return self.total(self.mul(x, y) for x, y in zip(a, b))


def positive_rate(selected, op, audit):
    """One downward finite-binary64 reciprocal Frobenius-square; no search."""
    audit.update(status="STARTED", reciprocal_RN_attempts=0,
                 reciprocal_RN_completed=0, decrement_count=0)
    frobenius2 = op.total(op.mul(x, x) for row in selected for x in row)
    audit["frobenius_squared"] = frobenius2
    if frobenius2 <= 0:
        raise ValueError("positive selected Frobenius norm required")
    reciprocal = op.div(F(1), frobenius2)
    audit["exact_reciprocal"] = reciprocal
    audit["reciprocal_RN_attempts"] = 1
    word = RN.round_binary64(reciprocal, negative_zero=False)
    audit["reciprocal_RN_completed"] = 1
    audit["nearest_word"] = word
    rate = RN.rational_word(word)
    if rate > reciprocal:
        if word == 0 or word >> 63:
            raise ArithmeticError("positive predecessor domain")
        word -= 1
        audit["decrement_count"] = 1
        rate = RN.rational_word(word)
    if not F(0) < rate <= reciprocal:
        raise ArithmeticLimit("no admitted positive finite downward rate")
    audit.update(status="RETURNED", rate_word=word, exact_rate=rate,
                 bound_product=op.mul(rate, frobenius2))
    if audit["bound_product"] > 1:
        raise ArithmeticError("fixed rate upper bound")
    return rate


def residual(selected, delta, targets, op, output):
    for row, target in zip(selected, targets):
        output.append(op.sub(op.dot(row, delta), target))


def domain(delta, B0, R02, op):
    squared = op.dot(delta, delta)
    maximum = max(map(abs, delta))
    return {"norm_squared": squared, "maximum_absolute_coordinate": maximum,
            "within_B0_coordinate_box": maximum <= B0,
            "within_B0_l2_ball": squared <= op.mul(B0, B0),
            "within_original_l2_ball": squared <= R02}


def rounded_gd(matrix, inner, outer, parent, point, support, *, budget,
               audit, bit_cap=MAX_BITS, operation_cap=MAX_OPS):
    """Exactly128 Jacobi full-batch steps and one final-Q representation.

    COMPLETE is not acceptance. All original values/vectors remain unchanged.
    The eventual adapter must perform the complete frozen whole-file admission.
    """
    if type(audit) is not dict or audit:
        raise ValueError("empty caller-owned audit")
    audit.update(status="STARTED", phase="INPUTS", arithmetic={},
                 iterations_completed=0, gradient_components_completed=0,
                 iterate_RN_attempts=0, iterate_RN_completed=0,
                 final_RN_attempts=0, final_RN_completed=0,
                 rows_completed=0, trajectory=[], raw_slacks=[],
                 represented_slacks=[], cumulative_rounding_L1=F(0))
    try:
        op = Arithmetic(audit["arithmetic"], budget, bit_cap, operation_cap)
        n, d = len(matrix), len(parent)
        if not (1 <= n <= ROWS and 1 <= d <= COLS):
            raise ValueError("bounded dimensions")
        if (len(inner) != n or len(outer) != n or len(point) != d
                or any(len(row) != d for row in matrix)):
            raise ValueError("full dimensions")
        if (type(support) not in (tuple, list) or not 1 <= len(support) <= SUPPORT_SIZE
                or any(type(i) is not int or not 0 <= i < n for i in support)
                or list(support) != sorted(set(support))):
            raise ValueError("ordered unique fixed support")
        A = tuple(tuple(op.input(x) for x in row) for row in matrix)
        bi, bo = tuple(map(op.input, inner)), tuple(map(op.input, outer))
        q0, p = tuple(map(op.input, parent)), tuple(map(op.input, point))
        if any(lo > hi for lo, hi in zip(bo, bi)):
            raise ValueError("same inner/outer direction")
        selected = tuple(A[i] for i in support)
        columns = tuple(tuple(row[j] for row in selected) for j in range(d))
        B0 = op.div(op.total(abs(q) for q in q0), F(2))
        R02 = op.div(op.dot(q0, q0), F(4))
        rounding = tuple(op.add(op.mul(U, op.add(abs(q), B0)), HALF_ETA) for q in q0)
        audit.update(phase="TARGETS", B0=B0, original_radius_squared=R02,
                     support=tuple(support), coordinate_rounding_bounds=rounding,
                     row_scales=[], row_rounding_guards=[], targets=[], rate={})
        for i, row in zip(support, selected):
            scale = op.total(map(abs, row))
            guard = op.dot(tuple(map(abs, row)), rounding)
            target = op.add(op.add(bi[i], guard), op.mul(TAU, scale))
            audit["row_scales"].append(scale)
            audit["row_rounding_guards"].append(guard)
            audit["targets"].append(target)
        targets = tuple(audit["targets"])
        audit["phase"] = "RATE"
        step = positive_rate(selected, op, audit["rate"])
        delta = p
        for iteration in range(STEPS):
            audit.update(phase="RESIDUAL", iteration_index=iteration,
                         current_delta=delta, last_residual=[], last_gradient=[],
                         unrounded_updates=[], next_words=[], next_delta=[],
                         iteration_rounding_L1=F(0))
            budget()
            residual(selected, delta, targets, op, audit["last_residual"])
            objective = op.div(op.dot(audit["last_residual"], audit["last_residual"]), F(2))
            audit["objective_before_update"] = objective
            audit["phase"] = "GRADIENT"
            # Every component uses the same old delta/residual: no in-place
            # coordinate or Gauss-Seidel update and no derivative approximation.
            for column in columns:
                audit["last_gradient"].append(op.dot(column, audit["last_residual"]))
                audit["gradient_components_completed"] += 1
            audit["phase"] = "ITERATE_REPRESENTATION"
            for old, gradient in zip(delta, audit["last_gradient"]):
                value = op.sub(old, op.mul(step, gradient))
                audit["unrounded_updates"].append(value)
                audit["iterate_RN_attempts"] += 1
                word = RN.round_binary64(value, negative_zero=False)
                updated = op.checked(RN.rational_word(word))
                audit["iterate_RN_completed"] += 1
                audit["next_words"].append(word)
                audit["next_delta"].append(updated)
                error = abs(op.sub(updated, value))
                audit["iteration_rounding_L1"] = op.add(audit["iteration_rounding_L1"], error)
                budget()
            delta = tuple(audit["next_delta"])
            audit["cumulative_rounding_L1"] = op.add(
                audit["cumulative_rounding_L1"], audit["iteration_rounding_L1"])
            audit["trajectory"].append({
                "iteration": iteration + 1, "delta_words": tuple(audit["next_words"]),
                "objective_before": objective,
                "update_rounding_L1": audit["iteration_rounding_L1"]})
            audit["iterations_completed"] += 1
            budget()
        audit.update(phase="FINAL_RESIDUAL", current_delta=delta, final_residual=[])
        residual(selected, delta, targets, op, audit["final_residual"])
        final_objective = op.div(op.dot(audit["final_residual"], audit["final_residual"]), F(2))
        audit.update(phase="FINAL_Q_REPRESENTATION", final_words=[], represented_delta=[])
        for q, change in zip(q0, delta):
            value = op.add(q, change)
            audit["final_RN_attempts"] += 1
            word = RN.round_binary64(value, negative_zero=False)
            represented = op.sub(RN.rational_word(word), q)
            audit["final_words"].append(word)
            audit["represented_delta"].append(represented)
            audit["final_RN_completed"] += 1
            budget()
        represented = tuple(audit["represented_delta"])
        raw_domain = domain(delta, B0, R02, op)
        represented_domain = domain(represented, B0, R02, op)
        audit["phase"] = "ALL_ROWS"
        for row, bound in zip(A, bi):
            audit["raw_slacks"].append(op.sub(op.dot(row, delta), bound))
            audit["represented_slacks"].append(op.sub(op.dot(row, represented), bound))
            audit["rows_completed"] += 1
            budget()
        negative_raw = tuple(i for i, x in enumerate(audit["raw_slacks"]) if x < 0)
        negative_words = tuple(i for i, x in enumerate(audit["represented_slacks"]) if x < 0)
        words = struct.pack("<" + "Q" * d, *audit["final_words"])
        accepted_cell = not negative_words and represented_domain["within_B0_coordinate_box"]
        accepted_comparator = accepted_cell and represented_domain["within_B0_l2_ball"]
        result = {
            "schema": "hepta-matched-s48-rounded-exact-gradient-gd128-v1",
            "status": "COMPLETE", "candidate_endpoint_index": 128,
            "method": "rounded exact-gradient GD, not traditional float64 GEMM",
            "same_exact_residual_objective": True,
            "finite_iteration_closest_point_guarantee": False,
            "intermediate_domain_guarantee": False,
            "iterations": audit["iterations_completed"],
            "rate_word": audit["rate"]["rate_word"], "exact_rate": step,
            "final_objective": final_objective,
            "raw_endpoint": {**raw_domain, "negative_rows": negative_raw,
                             "minimum_slack": min(audit["raw_slacks"])},
            "represented_endpoint": {**represented_domain, "negative_rows": negative_words,
                                     "minimum_slack": min(audit["represented_slacks"])},
            "accepted_recorded_inner_cell": accepted_cell,
            "accepted_matched_B0_comparator_domain": accepted_comparator,
            "accepted_original_R0": not negative_words and represented_domain["within_original_l2_ball"],
            "cumulative_iterate_rounding_L1": audit["cumulative_rounding_L1"],
            "original_nullspace_component_exactly_preserved_claim": False,
            "represented_Q": words, "represented_Q_sha256": hashlib.sha256(words).hexdigest(),
            "new_iterate_words": audit["iterate_RN_completed"], "new_final_words": d,
            "one_rate_from_A_only": True, "step_searches": 0, "best_iterate_selection": False,
            "direct_projection_reexecuted": False, "full_checkpoint_builds": 0,
            "model_parameter_applications": 0, "model_forward_or_DP_calls": 0,
            "new_quality_claim": False, "production_adoption": False,
            "source_numeric_enclosure_conditions_requalified": False,
        }
        budget()
        audit.update(status="RETURNED", phase="RETURNED")
        return result
    except BaseException as exc:
        audit.update(status="FAILED_PREFIX", error_type=type(exc).__name__)
        raise


def original_gd(matrix, inner, outer, parent, point, multipliers, *, budget, audit):
    """Original gate; still requires the separately frozen five-object decoder."""
    if len(matrix) != ROWS or len(parent) != COLS or len(multipliers) != ROWS:
        raise ValueError("original 657 x147 dimensions")
    if any(type(x) not in (int, F) or x < 0 for x in multipliers):
        raise ValueError("old nonnegative multipliers only")
    if tuple(i for i, x in enumerate(multipliers) if x > 0) != SUPPORT:
        raise ValueError("exact original 48 positive indices")
    return rounded_gd(matrix, inner, outer, parent, point, SUPPORT,
                      budget=budget, audit=audit)
