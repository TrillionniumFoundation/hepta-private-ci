"""Saved-HX exact polynomial lift and reset error propagation; no financial oracle.

Reset query inputs must be outputs of the frozen core on this field's solution.
This module does not solve shooting or establish arbitrary query provenance.
"""
from fractions import Fraction as F
import hashlib
import json
import math
from pathlib import Path
from types import MappingProxyType

FIELD_SHA = "46ec4550742de460dd28689e6c20b4f00cb79047e107956005bd9dfc71d195f6"
RESULT_SHA = "199ede83c488c61c2aa275ccb005c03a8b916ff29471d466008618c93e27a492"
CORE_SHA = "2e6a16d3f010b821b8bdeb5af568edcdc0bf2d7af7ce64d519b67daac24201f6"
FIELD_BYTES, RESULT_BYTES, CORE_BYTES = 6858811, 137855, 11009
FIELD_COMMIT = "93bbb130433dc0a2579e82bfa99a7682cee342ec"
FIELD_RUN = "hcsn-ideal-hx-field-20261230-v1"
CORE_COMMIT = "4881eeaceb3f0e005b526cd348b41f744e76892a"
REVIEW_COMMIT = "0228cd6c93ed20e04e308b8fbbef1cf8eaf877e2"
BASE = (.08, .02, .23, .6, .27, .01, 1., 6.39, 61.68)
X0, RESET_A, REFRACTORY = F(1, 2), F(17, 20), F(1, 5)
VALUE_TAIL, DERIVATIVE_TAIL = F(1, 140**5), F(3, 140**5)
QUERY_SCOPE = "finite [0,16], exact rational query, fixed field and D/q/epsilon"


def exact(value):
    if type(value) is F:
        return F(value.numerator, value.denominator)
    if type(value) is int or type(value) is str:
        try:
            return F(value)
        except (ValueError, ZeroDivisionError) as error:
            raise ValueError("Finite exact rational required") from error
    raise ValueError("Exact rational required; no float/bool/complex")


def real64(value):
    if type(value) is not float or not math.isfinite(value):
        raise ValueError("Native finite binary64 value required")
    return float(value)


def frozen_bytes(value, size, digest):
    if type(value) is not bytes or len(value) != size:
        raise ValueError("Exact immutable fixed bytes required")
    if hashlib.sha256(value).hexdigest() != digest:
        raise ValueError("Frozen source or artifact identity mismatch")
    return value


def power_two(value):
    return value > 0 and value & (value-1) == 0

def binary64_environment():
    import ctypes
    import sys
    if (sys.float_info.radix, sys.float_info.mant_dig, sys.float_info.rounds) != (2, 53, 1):
        raise RuntimeError("Declared binary64 environment required")
    libc = ctypes.CDLL(None)
    libc.fegetround.argtypes = ()
    libc.fegetround.restype = ctypes.c_int
    if libc.fegetround() != 0:
        raise RuntimeError("Actual round-to-nearest environment required")


def interval(values):
    if type(values) not in (tuple, list) or len(values) != 2:
        raise ValueError("Two exact endpoints required")
    lo, hi = map(exact, values)
    if lo > hi:
        raise ValueError("Reversed interval")
    return lo, hi


def original_patch_error(row):
    """Recheck only saved rational evidence; no new field evaluations."""
    left, right = exact(row["left"]), exact(row["right"])
    width = right-left
    p = tuple(F.from_float(real64(v)) for v in row["taylor_coefficients"])
    q = tuple(F.from_float(real64(v)) for v in row["q_coefficients"])
    if len(p) != 21 or len(q) != 19 or len(row["left_jet"]) != 21:
        raise ValueError("Fixed polynomial degrees changed")
    coefficient_error = sum((max(abs(p[j]-lo*width**j),
                                    abs(p[j]-hi*width**j))
        for j, limits in enumerate(row["left_jet"])
        for lo, hi in (interval(limits),)), F(0))
    lo, hi = interval(row["next_derivative"])
    remainder = max(abs(lo), abs(hi))*width**21
    beta = coefficient_error+remainder
    nodes, node_errors = [], []
    for node in (row["left_node"], row["right_node"]):
        value = F.from_float(real64(node["value"]))
        lo, hi = interval(node["inclusion"])
        error = max(abs(value-lo), abs(value-hi))
        if exact(node["error"]) != error:
            raise ValueError("Saved endpoint error identity changed")
        nodes.append(value)
        node_errors.append(error)
    exact_q = tuple(-sum(p[j+2:], F(0)) for j in range(19))
    q_error = sum((abs(x-y) for x, y in zip(q, exact_q)), F(0))
    norm = sum(map(abs, nodes), F(0))+sum(map(abs, q), F(0))
    unit = F(1, 2**53)
    floating = 64*unit/(1-64*unit)*(1+norm)+F(1, 2**900)
    terms = {"coefficient_error": coefficient_error, "taylor_remainder": remainder,
             "beta": beta, "node_error": max(node_errors), "q_rounding": q_error,
             "coefficient_norm": norm, "floating_error": floating,
             "total": 2*beta+max(node_errors)+q_error/4+floating}
    if set(row["error_terms"]) != set(terms) or any(
            exact(row["error_terms"][key]) != value for key, value in terms.items()):
        raise ValueError("Saved uniform error identity changed")
    if (beta > F(1, 10**13) or norm > 2**32 or max(node_errors) > F(1, 10**14)
            or terms["total"] > F(1, 10**12)):
        raise ValueError("Original uniform field gate failed")
    return tuple(nodes), q, MappingProxyType(terms)


class FixedField:
    """Own the exact saved real polynomials; no mutable caller aliases."""
    __slots__ = ("pieces", "field_error", "real_polynomial_error",
                 "patch_errors", "identity", "counts", "substeps")

    def __setattr__(self, name, value):
        raise AttributeError("Fixed field is immutable")

    def __delattr__(self, name):
        raise AttributeError("Fixed field is immutable")

    def __init__(self, field_bytes, qualification_bytes, core_bytes):
        binary64_environment()
        field_bytes = frozen_bytes(field_bytes, FIELD_BYTES, FIELD_SHA)
        qualification_bytes = frozen_bytes(qualification_bytes, RESULT_BYTES, RESULT_SHA)
        frozen_bytes(core_bytes, CORE_BYTES, CORE_SHA)
        data, qualification = json.loads(field_bytes), json.loads(qualification_bytes)
        if (data.get("schema") != "hcsn.ideal_hx_uniform_field.v1"
                or data.get("status") != "accepted"
                or data.get("degree") != 20
                or data.get("admission", {}).get("accepted") is not True
                or exact(data.get("saturation_location", "-1")) != 16
                or exact(data.get("tolerance", "-1")) != F(1, 10**12)
                or tuple(map(exact, data["base_ratios"])) != tuple(map(F.from_float, BASE))):
            raise ValueError("Frozen fixed-BASE field premise changed")
        checks = qualification.get("checks", [])
        if (qualification.get("schema") != "hcsn.ideal_hx_uniform_field.qualification.v1"
                or qualification.get("execution_id") != FIELD_RUN
                or qualification.get("source_commit") != FIELD_COMMIT
                or qualification.get("status") != "accepted"
                or qualification.get("accepted") is not True
                or len(checks) != 12 or not all(c.get("passed") is True for c in checks)):
            raise ValueError("Whole-domain original qualification is missing")
        cover = next(c["details"] for c in checks
                     if c["name"] == "complete_continuous_cover_and_uniform_error")
        if (cover["leaves"], cover["attempts"], cover["failed_coarser_attempts"]) != (157, 313, 156):
            raise ValueError("Original whole-domain count changed")
        patches, attempts = data["patches"], data["attempts"]
        if (len(patches), len(attempts)) != (157, 313):
            raise ValueError("Original complete field and failures required")
        if sum(row["status"] == "subdivide" for row in attempts) != 156:
            raise ValueError("Original rejected coarse cells not retained")
        pieces, errors, real_errors = [], [], []
        previous, previous_value, substeps = F(0), None, 0
        for row in patches:
            left, right = exact(row["left"]), exact(row["right"])
            width = right-left
            if (row["status"] != "accepted" or left != previous or not left < right <= 16
                    or width < F(1, 256) or not power_two(width.numerator)
                    or not power_two(width.denominator) or (left/width).denominator != 1
                    or exact(row["left_node"]["x"]) != left
                    or exact(row["right_node"]["x"]) != right):
                raise ValueError("Exact dyadic full-domain coverage failed")
            nodes, q, error = original_patch_error(row)
            if previous_value is not None and nodes[0] != previous_value:
                raise ValueError("Stored polynomial is not exactly continuous")
            coefficients = [nodes[0], nodes[1]-nodes[0]]+[F(0)]*19
            for j, value in enumerate(q):
                coefficients[j+1] += value
                coefficients[j+2] -= value
            if coefficients[0] != nodes[0] or sum(coefficients, F(0)) != nodes[1]:
                raise ArithmeticError("Exact endpoint lift failed")
            pieces.append(MappingProxyType({"left": left, "right": right,
                                           "coefficients": tuple(coefficients)}))
            errors.append(error["total"])
            real_errors.append(error["total"]-error["floating_error"])
            count = 1
            while width/count > F(1, 8):
                count *= 2
            substeps += count
            previous, previous_value = right, nodes[1]
        delta = max(errors)
        if (previous != 16 or substeps > 384
                or delta != exact(data["maximum_error"])
                or delta != exact(cover["maximum_error"])
                or not 0 < delta < F(2, 10**13)):
            raise ValueError("Complete-domain accepted maximum not reproduced")
        for name, value in {
                "pieces": tuple(pieces), "field_error": delta,
                "real_polynomial_error": max(real_errors), "patch_errors": tuple(errors),
                "identity": MappingProxyType({"field_sha256": FIELD_SHA,
                    "qualification_sha256": RESULT_SHA, "core_sha256": CORE_SHA,
                    "field_source_commit": FIELD_COMMIT, "core_source_commit": CORE_COMMIT,
                    "saved_arithmetic_review_commit": REVIEW_COMMIT}),
                "counts": MappingProxyType({"patches": 157, "saved_error_terms_checked": 1256,
                    "lifted_real_coefficients": 3297, "financial_oracle_calls": 0,
                    "shooting_calls": 0, "reference_calls": 0}),
                "substeps": substeps}.items():
            object.__setattr__(self, name, value)


def load_fixed_field(field_path, qualification_path, core_path):
    """Read each fixed artifact once; validation returns an immutable owned lift."""
    return FixedField(Path(field_path).read_bytes(), Path(qualification_path).read_bytes(),
                      Path(core_path).read_bytes())

def add(left, right):
    return left[0]+right[0], left[1]+right[1]


def neg(value):
    return -value[1], -value[0]


def mul(left, right):
    products = tuple(x*y for x in left for y in right)
    return min(products), max(products)


def divide(left, right):
    if right[0] <= 0:
        raise ArithmeticError("Strictly positive denominator enclosure required")
    return mul(left, (1/right[1], 1/right[0]))


def intersection(left, right):
    result = max(left[0], right[0]), min(left[1], right[1])
    if result[0] > result[1]:
        raise ArithmeticError("Proved probability/derivative interval is inconsistent")
    return result


def point_error(center, enclosure):
    return max(abs(center-enclosure[0]), abs(center-enclosure[1]))


def query_snapshot(row, location, field):
    """Type-safe owned snapshot; caller must bind it to this frozen core solve."""
    if type(row) is not dict or type(field) is not FixedField:
        raise ValueError("Original query dict and fixed field required")
    if exact(row["x"]) != location or row["scope"] != QUERY_SCOPE:
        raise ValueError("Exact rational query location or scope mismatch")
    value, derivative = real64(row["value"]), real64(row["derivative"])
    owned = {key: exact(row[key]) for key in (
        "real_value", "real_derivative", "numeric_value_error",
        "numeric_derivative_error", "ideal_value_error", "ideal_derivative_error")}
    if (min(owned["numeric_value_error"], owned["numeric_derivative_error"]) < 0
            or owned["ideal_value_error"] != owned["numeric_value_error"]+F(3, 10)*field.field_error
            or owned["ideal_derivative_error"] != owned["numeric_derivative_error"]+F(53, 100)*field.field_error
            or owned["numeric_value_error"] < abs(F.from_float(value)-owned["real_value"])
            or owned["numeric_derivative_error"] < abs(F.from_float(derivative)-owned["real_derivative"])):
        raise ValueError("Frozen query error identities changed")
    owned.update(x=location, value=value, derivative=derivative, scope=QUERY_SCOPE)
    return MappingProxyType(owned)


def independent_discount():
    """One binary64 exp; exact positive Taylor enclosure at rational h=1/5."""
    binary64_environment()
    h = REFRACTORY
    term = total = F(1)
    for j in range(1, 33):
        term *= h/j
        total += term
    upper = total+term*h/33/(1-h/34)
    enclosure = 1/upper, 1/total
    stored_h = float(h)
    actual = math.exp(-stored_h)
    if type(actual) is not float or not math.isfinite(actual):
        raise ArithmeticError("Nonfinite independent discount result")
    actual_error = point_error(F.from_float(actual), enclosure)
    return {"exact_h": h, "binary64_h": stored_h, "binary64_h_hex": stored_h.hex(),
            "input_conversion_error": abs(F.from_float(stored_h)-h),
            "exp_positive_interval": (total, upper), "discount_interval": enclosure,
            "binary64_discount": actual, "binary64_discount_hex": actual.hex(),
            "actual_discount_error_upper": actual_error,
            "raw_probability_gate": F(0) <= F.from_float(actual) <= F(50, 61),
            "exact_probability_gate": F(0) < enclosure[0] <= enclosure[1] <= F(50, 61),
            "error_gate": actual_error <= F(1, 10**15),
            "positive_taylor_terms": 33, "binary64_exp_calls": 1}


def propagated_reset(A, DA, B, DB, R):
    one = (F(1), F(1))
    delta = add(one, neg(mul(R, B)))
    if delta[0] < F(11, 61):
        raise ArithmeticError("Declared common positive reset denominator failed")
    squared = mul(delta, delta)
    return {"value": divide(A, delta), "x0": divide(DA, delta),
            "a": divide(mul(mul(R, A), DB), squared),
            "h": neg(divide(mul(mul(R, A), B), squared)),
            "denominator": delta}


def binary64_reset(initial, reset, discount):
    """Expose each actual operation separately from exact rational formulas."""
    A, DA = initial["value"], initial["derivative"]
    B, DB, r = reset["value"], reset["derivative"], discount["binary64_discount"]
    rB = r*B
    delta = 1.-rB
    squared = delta*delta
    rA = r*A
    a_numerator = rA*DB
    h_numerator = rA*B
    if delta <= 0 or squared <= 0:
        raise ArithmeticError("Actual reset denominator failed")
    output = {"value": A/delta, "x0": DA/delta,
              "a": a_numerator/squared, "h": -h_numerator/squared}
    trace = {"r_times_B": rB, "one_minus_rB": delta, "denominator_squared": squared,
             "r_times_A": rA, "a_numerator": a_numerator, "h_numerator": h_numerator,
             **output}
    if any(not math.isfinite(v) for v in trace.values()):
        raise ArithmeticError("Nonfinite actual reset operation")
    A, DA, B, DB, r = map(F.from_float, (A, DA, B, DB, r))
    den = 1-r*B
    exact_output = {"value": A/den, "x0": DA/den,
                    "a": r*A*DB/den**2, "h": -r*A*B/den**2}
    return {"actual": output, "operation_trace": trace,
            "operation_hex": {key: value.hex() for key, value in trace.items()},
            "exact_formula_at_same_stored_inputs": exact_output,
            "arithmetic_error": {key: abs(F.from_float(output[key])-exact_output[key])
                                 for key in output}}


def reset_enclosure(field, initial_query, reset_query):
    """Conditional finite/half-line reset bounds; does not run or authenticate a solve.

    The two original query dictionaries must come from the same frozen core
    solution on field.pieces with field.field_error, at exact 1/2 and 17/20.
    A future qualifier must record that call graph. Shape/hash checks alone
    cannot prove the origin of arbitrary caller-supplied numbers.
    """
    binary64_environment()
    initial = query_snapshot(initial_query, X0, field)
    reset = query_snapshot(reset_query, RESET_A, field)
    result = {"status": "rejected", "accepted": False,
              "scope": "fixed-field q=1 reset Laplace value and x0/a/h derivatives",
              "query_provenance_is_external_precondition": True,
              "query_source_contract": QUERY_SCOPE,
              "field_identity": dict(field.identity),
              "initial_query": dict(initial), "reset_query": dict(reset),
              "financial_calls": 0, "shooting_calls": 0, "query_calls": 0,
              "discount_exp_calls": 0, "checks": []}
    checks = result["checks"]
    raw = all(0. <= row["value"] <= 1. for row in (initial, reset))
    checks.append({"name": "original_query_values_in_probability_domain", "passed": raw})
    numeric = all(row[key] <= F(1, 10**13) for row in (initial, reset)
                  for key in ("numeric_value_error", "numeric_derivative_error"))
    checks.append({"name": "finite_core_numeric_gates", "passed": numeric})
    if not raw:
        result["reason"] = "Raw query values failed; no clipping or reset evaluation"
        return result
    probability, derivatives = [], []
    for row in (initial, reset):
        value, derivative = F.from_float(row["value"]), F.from_float(row["derivative"])
        ev, ed = row["ideal_value_error"], row["ideal_derivative_error"]
        probability.append(intersection((value-ev, value+ev), (F(0), F(1))))
        derivatives.append(intersection((derivative-ed, derivative+ed), (F(-3), F(0))))
    discount = independent_discount()
    result["discount_exp_calls"] = 1
    result["discount"] = discount
    r_ok = all(discount[key] for key in ("raw_probability_gate", "exact_probability_gate", "error_gate"))
    checks.append({"name": "independent_rational_discount", "passed": r_ok})
    if not r_ok:
        result["reason"] = "Independent discount gate failed; no reset arithmetic"
        return result
    arithmetic = binary64_reset(initial, reset, discount)
    result["binary64"] = arithmetic
    arithmetic_ok = all(v <= F(1, 10**12) for v in arithmetic["arithmetic_error"].values())
    checks.append({"name": "separate_binary64_arithmetic", "passed": arithmetic_ok})
    A, B = probability
    DA, DB = derivatives
    R = discount["discount_interval"]
    finite = propagated_reset(A, DA, B, DB, R)
    half_A = A[0], min(F(1), A[1]+VALUE_TAIL)
    half_B = B[0], min(F(1), B[1]+VALUE_TAIL)
    half_DA = DA[0]-DERIVATIVE_TAIL, DA[1]+DERIVATIVE_TAIL
    half_DB = DB[0]-DERIVATIVE_TAIL, DB[1]+DERIVATIVE_TAIL
    half = propagated_reset(half_A, half_DA, half_B, half_DB, R)
    result["input_enclosures"] = {
        "finite": {"A": A, "DA": DA, "B": B, "DB": DB},
        "half_line": {"A": half_A, "DA": half_DA, "B": half_B, "DB": half_DB},
        "value_tail_upper": VALUE_TAIL, "state_derivative_tail_upper": DERIVATIVE_TAIL}
    for name, enclosure in (("finite_domain", finite), ("half_line", half)):
        errors = {}
        for key in ("value", "x0", "a", "h"):
            point = arithmetic["exact_formula_at_same_stored_inputs"][key]
            propagated = point_error(point, enclosure[key])
            rounding = arithmetic["arithmetic_error"][key]
            errors[key] = {"propagated_input_error_upper": propagated,
                           "actual_arithmetic_error": rounding,
                           "total_error_upper": propagated+rounding,
                           "direct_center_error_upper": point_error(
                               F.from_float(arithmetic["actual"][key]), enclosure[key])}
        result[name] = {"true_enclosure": enclosure, "errors": errors}
        passed = (errors["value"]["total_error_upper"] <= F(1, 10**9)
                  and all(errors[key]["total_error_upper"] <= F(1, 10**8)
                          for key in ("x0", "a", "h")))
        checks.append({"name": name+"_value_and_three_gradient_gates", "passed": passed})
    result["accepted"] = all(row["passed"] for row in checks)
    result["status"] = "accepted" if result["accepted"] else "rejected"
    return result
