"""Fixed-basis dual reconstruction and independent weak-bound check; no LP."""
from decimal import Decimal, localcontext, ROUND_FLOOR, ROUND_CEILING
from fractions import Fraction
import hashlib
import json
import re
import sys
import time

KEY = "wsp-bd719729-signed25-fixed-dual-reconstruction-v2"
INPUTS = {
    "problem": (1599149, "cb072d6f7d3ec8b71f45de639617ffae09ee8ff56b0acabcdaa95972e9a66532"),
    "previous": (37806, "b3fde34b9497d2d3861f61064e2f1ad6b284e8059aae581d8b96c65db4b40265"),
    "metadata": (6367, "eacff79e6caa661a604a0447b5d92c0498b6c2dc59f3afbe5983ae2cb26b1a1d"),
}
INPUT_BITS = 32768
DERIVED_BITS = 131072
INTEGER_DIGITS = 40000
DECIMAL_PRECISION = 80
RATIONAL_KEYS = {"numerator", "denominator"}
SIGNED_INTEGER = re.compile(r"(?:0|-[1-9][0-9]*|[1-9][0-9]*)\Z")
POSITIVE_INTEGER = re.compile(r"[1-9][0-9]*\Z")


def need(condition, code):
    if not condition:
        raise ValueError(code)


def unique_object(items):
    result = {}
    for key, value in items:
        need(key not in result, "DUPLICATE_JSON_KEY")
        result[key] = value
    return result


def reject_number(_):
    raise ValueError("NONINTEGER_JSON_NUMBER")


class Arithmetic:
    def __init__(self, deadline, guard):
        self.deadline = deadline
        self.guard = guard
        self.counts = {
            "rational_inputs_decoded": 0,
            "additions": 0,
            "multiplications": 0,
            "divisions": 0,
            "rational_bounds_checked": 0,
            "all_original_rows_decoded": 0,
            "dual_nonnegativity_entries_checked": 0,
            "weighted_rows_accumulated": 0,
            "stationarity_components_checked": 0,
            "budget_coefficient_positions_checked": 0,
            "new_LP_calls": 0,
            "new_basis_searches": 0,
            "fixed_dual_systems_entered": 0,
            "fixed_dual_systems_returned": 0,
            "fixed_dual_elimination_pivots": 0,
            "new_primal_points": 0,
            "new_model_or_score_calls": 0,
            "new_labels": 0,
        }

    def due(self):
        self.guard()
        need(time.monotonic() < self.deadline, "WORK_DEADLINE")

    def bounded(self, value):
        self.due()
        need(type(value) is Fraction, "RATIONAL_TYPE")
        need(abs(value.numerator).bit_length() <= DERIVED_BITS
             and value.denominator.bit_length() <= DERIVED_BITS,
             "DERIVED_RATIONAL_BITS")
        self.counts["rational_bounds_checked"] += 1
        return value

    def parse(self, value):
        self.due()
        need(type(value) is dict and set(value) == RATIONAL_KEYS,
             "RATIONAL_FIELDS")
        ns, ds = value["numerator"], value["denominator"]
        need(type(ns) is str and type(ds) is str
             and len(ns) <= 10000 and len(ds) <= 10000,
             "RATIONAL_DECIMAL_LENGTH")
        need(SIGNED_INTEGER.fullmatch(ns) is not None
             and POSITIVE_INTEGER.fullmatch(ds) is not None,
             "RATIONAL_DECIMAL_SYNTAX")
        n, d = int(ns), int(ds)
        need(abs(n).bit_length() <= INPUT_BITS and d.bit_length() <= INPUT_BITS,
             "INPUT_RATIONAL_BITS")
        out = Fraction(n, d)
        need(out.numerator == n and out.denominator == d,
             "RATIONAL_NOT_CANONICAL")
        self.counts["rational_inputs_decoded"] += 1
        return self.bounded(out)

    def add(self, left, right):
        self.due()
        self.counts["additions"] += 1
        return self.bounded(left + right)

    def mul(self, left, right):
        self.due()
        self.counts["multiplications"] += 1
        return self.bounded(left * right)

    def div(self, left, right):
        self.due()
        need(right != 0, "ZERO_DIVISOR")
        self.counts["divisions"] += 1
        return self.bounded(left / right)


def encode(value):
    return {"numerator": str(value.numerator),
            "denominator": str(value.denominator)}


def decimal_enclosure(value, ar):
    """Two directed Decimal divisions; the rational remains authoritative."""
    out = {}
    for name, rounding in (("lower", ROUND_FLOOR), ("upper", ROUND_CEILING)):
        ar.due()
        with localcontext() as ctx:
            ctx.prec = DECIMAL_PRECISION
            ctx.rounding = rounding
            ctx.Emax = 999999
            ctx.Emin = -999999
            result = Decimal(value.numerator) / Decimal(value.denominator)
            need(result.is_finite(), "DECIMAL_NOT_FINITE")
            out[name] = str(result)
        ar.due()
    out["significant_digits"] = DECIMAL_PRECISION
    out["authority"] = "EXACT_RATIONAL"
    return out


def reconstruct_fixed_dual(problem, metadata, ar, emit):
    """One fixed transposed system; no primal solve, alternative, or search."""
    rows = problem.get("rows")
    basis = metadata.get("basis_order")
    need(type(rows) is list and len(rows) == 399, "FIXED_SYSTEM_ROWS")
    need(type(basis) is list and len(basis) == 25
         and all(type(i) is int and 0 <= i < 399 for i in basis)
         and len(set(basis)) == 25, "FIXED_BASIS_25_UNIQUE_INDICES")
    ar.counts["fixed_dual_systems_entered"] += 1
    emit("FIXED_TRANSPOSE_SYSTEM_ENTERED", {
        "basis_order": basis, "equation": "A_W_transpose*nu=-e_delta",
        "primal_system_solved": False, "basis_search": False})
    matrix = []
    for j in range(25):
        line = []
        for index in basis:
            row = rows[index]
            need(type(row) is dict and type(row.get("coefficients")) is list
                 and len(row["coefficients"]) == 25, "FIXED_SYSTEM_ROW_SHAPE")
            line.append(ar.parse(row["coefficients"][j]))
        line.append(Fraction(-1 if j == 24 else 0))
        matrix.append(line)
    for column in range(25):
        ar.due()
        pivot = next((r for r in range(column, 25)
                      if matrix[r][column] != 0), None)
        need(pivot is not None, "SINGULAR_FIXED_BASIS_NO_ALTERNATIVE")
        if pivot != column:
            matrix[column], matrix[pivot] = matrix[pivot], matrix[column]
        divisor = matrix[column][column]
        for j in range(column, 26):
            matrix[column][j] = ar.div(matrix[column][j], divisor)
        for r in range(25):
            if r == column:
                continue
            factor = matrix[r][column]
            if factor == 0:
                continue
            for j in range(column, 26):
                matrix[r][j] = ar.add(matrix[r][j],
                                     -ar.mul(factor, matrix[column][j]))
        ar.counts["fixed_dual_elimination_pivots"] += 1
        emit("FIXED_TRANSPOSE_PIVOT_COMPLETED", {
            "column": column, "row_swap_from": pivot})
    dual = [[index, encode(ar.bounded(matrix[j][25]))]
            for j, index in enumerate(basis)]
    ar.counts["fixed_dual_systems_returned"] += 1
    emit("FIXED_TRANSPOSE_SYSTEM_RETURNED", {
        "dual": dual, "verification_pending": True,
        "recreated_original_runtime_record": False})
    return dual


def run_fixed(raws, *, deadline, guard, emit):
    """Caller owns resources, create-only output, durable emit, and real exit."""
    need(type(raws) is dict and set(raws) == set(INPUTS), "INPUT_SET")
    need(type(deadline) in (int, float) and callable(guard) and callable(emit),
         "CALLER_INTERFACE")
    sys.set_int_max_str_digits(INTEGER_DIGITS)
    ar = Arithmetic(deadline, guard)
    parsed = {}
    identities = {}
    for name, (size, digest) in INPUTS.items():
        ar.due()
        raw = raws[name]
        need(type(raw) is bytes and len(raw) == size, "INPUT_BYTES_" + name)
        actual = hashlib.sha256(raw).hexdigest()
        need(actual == digest, "INPUT_SHA_" + name)
        parsed[name] = json.loads(raw, object_pairs_hook=unique_object,
                                  parse_float=reject_number,
                                  parse_constant=reject_number)
        need(type(parsed[name]) is dict, "INPUT_JSON_OBJECT_" + name)
        identities[name] = {"bytes": size, "sha256": actual}
    emit("SAVED_INPUT_IDENTITIES", identities)

    problem, previous = parsed["problem"], parsed["previous"]
    metadata = parsed["metadata"]
    need(problem.get("schema") == "hepta.train30.signed12.absolute-cost-problem.v1",
         "PROBLEM_SCHEMA")
    need(metadata.get("schema") ==
         "hepta.train30.signed25.fixed-basis-recovered-metadata.v1"
         and metadata.get("kind") == "NEW_DERIVED_INPUT_NOT_ORIGINAL_CHECK_OR_EXACT"
         and metadata.get("old_run_status") == "INCOMPLETE_SINGLE_BASIS_ATTEMPT"
         and metadata.get("old_primal_feasible") is False,
         "DERIVED_METADATA_AND_OLD_FAILURE_SCOPE")
    need(previous.get("status") == "INCOMPLETE_ITERATION_LIMIT"
         and previous.get("iterations") == 128 and previous.get("dual") == []
         and type(previous.get("point")) is list and len(previous["point"]) == 25,
         "ORIGINAL_SAVED_FEASIBLE_LOWER_SOURCE")

    rows = problem.get("rows")
    need(type(rows) is list and len(rows) == 399, "ORIGINAL_399_ROWS")
    entries = reconstruct_fixed_dual(problem, metadata, ar, emit)
    need(type(entries) is list and 1 <= len(entries) <= 25, "SPARSE_DUAL_SIZE")
    zero, one, four = Fraction(0), Fraction(1), Fraction(4)
    weights = [zero] * 399
    encoded_weights = {}
    for item in entries:
        ar.due()
        need(type(item) is list and len(item) == 2, "SPARSE_DUAL_ENTRY")
        index, raw_weight = item
        need(type(index) is int and 0 <= index < 399
             and index not in encoded_weights, "SPARSE_DUAL_INDEX")
        weights[index] = ar.parse(raw_weight)
        encoded_weights[index] = raw_weight
    for weight in weights:
        ar.due()
        need(weight >= 0, "NEGATIVE_DUAL")
        ar.counts["dual_nonnegativity_entries_checked"] += 1

    positives = [i for i in range(399) if weights[i] > 0]
    recorded = metadata.get("recorded_positive_indices")
    need(type(recorded) is list and all(type(i) is int for i in recorded)
         and positives == recorded, "RECONSTRUCTED_SUPPORT_MATCHES_SAVED_PROJECTION")
    fragments = metadata.get("retained_multiplier_fragments")
    need(type(fragments) is list and len(fragments) == 2,
         "TWO_RETAINED_EXACT_MULTIPLIER_FRAGMENTS")
    seen_fragments = set()
    for fragment in fragments:
        need(type(fragment) is dict, "MULTIPLIER_FRAGMENT_OBJECT")
        i = fragment.get("index")
        need(type(i) is int and 0 <= i < 399 and i not in seen_fragments,
             "MULTIPLIER_FRAGMENT_INDEX")
        seen_fragments.add(i)
        need(weights[i] == ar.parse(fragment.get("multiplier")),
             "RECONSTRUCTED_MULTIPLIER_DISAGREES_WITH_SAVED_FRAGMENT")

    stationarity = [zero] * 25
    stationarity[24] = one
    upper, truth_sum = zero, zero
    support, categories = [], {}
    budget_coefficients, budget_constant = None, None
    for i, row in enumerate(rows):
        ar.due()
        need(type(row) is dict and type(row.get("name")) is str
             and type(row.get("origin")) is dict, "ORIGINAL_ROW_METADATA")
        raw_coeffs = row.get("coefficients")
        need(type(raw_coeffs) is list and len(raw_coeffs) == 25,
             "ORIGINAL_ROW_25_COEFFICIENTS")
        coefficients = [ar.parse(v) for v in raw_coeffs]
        constant = ar.parse(row.get("constant"))
        ar.counts["all_original_rows_decoded"] += 1
        if i < 369:
            need(coefficients[24] == 0, "NONTRUTH_DELTA_COEFFICIENT")
        else:
            need(row["origin"].get("kind") == "UNPROTECTED_TRAIN_TRUTH"
                 and row["origin"].get("model") == "IDEAL"
                 and coefficients[24] == -1
                 and all(v == 0 for v in coefficients[12:24]),
                 "THIRTY_ORIGINAL_TRUTH_ROWS")
        if i == 24:
            budget_coefficients, budget_constant = coefficients, constant
        weight = weights[i]
        if weight == 0:
            continue
        for j in range(25):
            stationarity[j] = ar.add(stationarity[j], ar.mul(weight, coefficients[j]))
        upper = ar.add(upper, ar.mul(weight, constant))
        if i >= 369:
            truth_sum = ar.add(truth_sum, weight)
        kind = row["origin"].get("kind")
        need(type(kind) is str, "SUPPORT_KIND")
        categories[kind] = categories.get(kind, 0) + 1
        support.append({"index": i, "name": row["name"],
                        "origin": row["origin"], "multiplier": encode(weight)})
        ar.counts["weighted_rows_accumulated"] += 1

    emit("DUAL_SUMS_BEFORE_ACCEPTANCE", {
        "stationarity_e_delta_plus_sum_nu_A": [encode(v) for v in stationarity],
        "constant_sum_U": encode(upper), "truth_weight_sum": encode(truth_sum),
        "positive_support": support, "support_categories": categories})
    for component in stationarity:
        ar.due()
        need(component == 0, "DUAL_STATIONARITY")
        ar.counts["stationarity_components_checked"] += 1
    need(truth_sum == 1, "TRUTH_WEIGHT_SUM")
    saved_upper = ar.parse(metadata.get("saved_upper_exact"))
    need(upper == saved_upper, "SAVED_DUAL_EXPRESSION_DISAGREES")
    lower = ar.parse(previous["point"][24])
    need(lower == ar.parse(metadata.get("saved_feasible_lower_exact")),
         "ORIGINAL_LOWER_DISAGREES_WITH_RETAINED_CHECK_PROJECTION")
    need(lower <= upper, "SAVED_FEASIBLE_LOWER_ABOVE_UPPER")

    budget_row = rows[24]
    need(budget_row["name"] == "absolute_original_parent_budget"
         and budget_row["origin"] == {
             "budget": 4, "kind": "ORIGINAL_PARENT_ABSOLUTE_L1_BUDGET",
             "original_domain_index": 12}, "BUDGET_IDENTITY")
    old_cost = ar.parse(problem.get("old_cost"))
    raw_costs = problem.get("costs")
    need(type(raw_costs) is list and len(raw_costs) == 12, "TWELVE_COSTS")
    costs = [ar.parse(v) for v in raw_costs]
    need(old_cost >= 0 and all(v > 0 for v in costs), "PHYSICAL_COST_SIGNS")
    remaining_budget = ar.add(four, -old_cost)
    need(remaining_budget >= 0 and budget_constant == remaining_budget,
         "BUDGET_CONSTANT_IS_TOTAL_MINUS_OLD_COST")
    expected_budget = [zero] * 12 + [-v for v in costs] + [zero]
    for actual, expected in zip(budget_coefficients, expected_budget):
        need(actual == expected, "BUDGET_COEFFICIENT")
        ar.counts["budget_coefficient_positions_checked"] += 1
    budget_weight = weights[24]
    need(budget_weight > 0, "POSITIVE_BUDGET_DEPENDENCE")
    increment = -ar.div(upper, budget_weight)
    necessary_total = ar.add(four, increment)
    necessary_remaining = ar.add(remaining_budget, increment)
    budget = {
        "total_budget_at_saved_problem": encode(four),
        "fixed_old48_cost": encode(old_cost),
        "remaining_budget_at_saved_problem": encode(remaining_budget),
        "row24_constant": encode(budget_constant),
        "row24_t_coefficients_are_negative_original_costs": True,
        "row24_a_and_delta_coefficients_are_zero": True,
        "row24_multiplier": encode(budget_weight),
        "row24_multiplier_decimal": decimal_enclosure(budget_weight, ar),
        "necessary_total_budget_for_all_30_nonnegative_ideal_margins": encode(necessary_total),
        "necessary_total_budget_decimal": decimal_enclosure(necessary_total, ar),
        "necessary_remaining_budget": encode(necessary_remaining),
        "necessary_remaining_budget_decimal": decimal_enclosure(necessary_remaining, ar),
        "necessary_increment_over_saved_total": encode(increment),
        "necessary_increment_decimal": decimal_enclosure(increment, ar),
        "formula": "U(B_total)=U(4)+nu24*(B_total-4)",
        "necessary_condition": "B_total >= 4-U(4)/nu24",
        "all_other_rows_fixed": True,
        "budget_change_performed": False,
        "sufficiency_or_attainability_claimed": False,
    }
    emit("BUDGET_DEPENDENCE_BEFORE_RESULT", budget)
    ar.due()
    return {
        "schema": "hepta.train30.signed25.fixed-dual-weak-bound.v2",
        "execution_id": KEY,
        "status": "STRICT_NEGATIVE_WEAK_UPPER_BOUND" if upper < 0 else "DUAL_BOUND_ONLY",
        "input_identities": identities,
        "basis_order": metadata["basis_order"],
        "fixed_transpose_system_solved_once": True,
        "missing_original_raw_evidence": metadata["original_files_lost_after_tmpfs_reset"],
        "derived_metadata_is_not_original_runtime_record": True,
        "saved_upper_exact_match": True,
        "two_retained_multiplier_fragments_match": True,
        "dual_feasible_verified": True,
        "all399_dual_entries_nonnegative": True,
        "all399_original_rows_decoded": True,
        "stationarity25_exact_zero": True,
        "upper_exact": encode(upper),
        "upper_decimal": decimal_enclosure(upper, ar),
        "upper_strictly_negative": upper < 0,
        "saved_feasible_lower_exact": encode(lower),
        "saved_feasible_lower_decimal": decimal_enclosure(lower, ar),
        "saved_lower_not_above_upper": True,
        "saved_lower_feasibility_inherited_not_recomputed": True,
        "positive_support_count": len(support),
        "positive_support": support,
        "support_categories": categories,
        "truth_weight_sum_exact": encode(truth_sum),
        "truth_support": [s for s in support if s["index"] >= 369],
        "budget_dependency": budget,
        "scope": {
            "all30_nonnegative_IDEAL_margins_excluded_at_budget4": upper < 0,
            "every_supported_truth_individually_excluded": False,
            "support_is_IIS_or_individually_necessary": False,
            "exact_optimum_verified": False,
            "original_primal_failure_overridden": False,
            "original_LP_status": "INCOMPLETE_SINGLE_BASIS_ATTEMPT",
            "new_primal_feasibility_check_performed": False,
            "F32_materialized": False,
            "actual_backend_qualified": False,
            "actual_binary64_classification": None,
            "full_trajectory_NDU_evaluated": False,
        },
        "counts": dict(ar.counts),
    }
