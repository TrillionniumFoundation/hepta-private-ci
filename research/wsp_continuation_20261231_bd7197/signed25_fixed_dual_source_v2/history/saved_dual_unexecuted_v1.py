"""Independent saved-dual weak-bound check. No LP, basis, model, or scorer."""
from decimal import Decimal, localcontext, ROUND_FLOOR, ROUND_CEILING
from fractions import Fraction
import hashlib
import json
import re
import sys
import time

KEY = "wsp-bd719729-signed25-saved-dual-weak-bound-v1"
INPUTS = {
    "problem": (1599149, "cb072d6f7d3ec8b71f45de639617ffae09ee8ff56b0acabcdaa95972e9a66532"),
    "intersection": (48507, "2f0833f79b170d6fa3f2f3ea28d384e1d94b38c068cd8a252b85acde4a8b59e6"),
    "check": (974624, "fb5a3fbf6899ab1a13d953d11b94d09633adb938c3ce36c2d92bda134c30e74a"),
    "lower": (1108181, "453c9456ed98cdbb852bad7e1e007189dec8bae80368e5208fe6ff0f1f059519"),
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
            "new_basis_attempts": 0,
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

    problem, intersection = parsed["problem"], parsed["intersection"]
    saved_check, saved_lower = parsed["check"], parsed["lower"]
    need(problem.get("schema") == "hepta.train30.signed12.absolute-cost-problem.v1",
         "PROBLEM_SCHEMA")
    need(intersection.get("status") == "EXACT_INTERSECTION_PROPOSED"
         and intersection.get("rank") == 25, "INTERSECTION_SCOPE")
    check_schema = "hepta.train30.signed25-highs.independent-check.v1"
    need(saved_check.get("schema") == saved_lower.get("schema") == check_schema,
         "CHECK_SCHEMAS")
    need(saved_check.get("primal_feasible") is False
         and saved_check.get("exact_optimum_verified") is False,
         "PRESERVE_ORIGINAL_PRIMAL_FAILURE")
    need(saved_lower.get("primal_feasible") is True
         and saved_lower.get("counts", {}).get("primal_rows_checked") == 399
         and saved_lower.get("counts", {}).get("true_absolute_guards_checked") == 332,
         "SAVED_FEASIBLE_LOWER_SCOPE")

    rows = problem.get("rows")
    need(type(rows) is list and len(rows) == 399, "ORIGINAL_399_ROWS")
    entries = intersection.get("dual")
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

    raw_support = saved_check.get("nonzero_dual_support")
    need(type(raw_support) is list and len(raw_support) <= 25,
         "SAVED_SUPPORT_LIST")
    support_map = {}
    for item in raw_support:
        need(type(item) is dict, "SAVED_SUPPORT_OBJECT")
        i = item.get("index")
        need(type(i) is int and 0 <= i < 399 and i not in support_map,
             "SAVED_SUPPORT_INDEX")
        need(i in encoded_weights and weights[i] > 0
             and item.get("multiplier") == encoded_weights[i],
             "SAVED_SUPPORT_WEIGHT_EXACT")
        support_map[i] = item
    positives = [i for i in range(399) if weights[i] > 0]
    need(positives == sorted(support_map), "FULL_SUPPORT_EQUIVALENCE")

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
        old_item = support_map[i]
        need(old_item.get("name") == row["name"]
             and old_item.get("origin") == row["origin"],
             "SAVED_SUPPORT_ORIGIN_EXACT")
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
    saved_upper = ar.parse(saved_check.get("unaccepted_dual_expression_value"))
    need(upper == saved_upper, "SAVED_DUAL_EXPRESSION_DISAGREES")
    lower = ar.parse(saved_lower.get("primal_lower_bound"))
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
        "schema": "hepta.train30.signed25.saved-dual-weak-bound.v1",
        "execution_id": KEY,
        "status": "STRICT_NEGATIVE_WEAK_UPPER_BOUND" if upper < 0 else "DUAL_BOUND_ONLY",
        "input_identities": identities,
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
