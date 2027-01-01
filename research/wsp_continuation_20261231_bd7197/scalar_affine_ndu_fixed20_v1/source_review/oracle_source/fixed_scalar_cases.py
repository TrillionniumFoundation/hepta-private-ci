"""Hand-fixed scalar-affine NDU component oracles; unexecuted source.

No module import, fixture construction or target invocation happens automatically.
A separately reviewed owner must bind the original modules/environment/limits and
persist each record. No authenticated actual payoff law is supplied by this file.
"""
from fractions import Fraction as Q


def _law(m1=None, v0=None, c=None, v1=None, beta=None, delta=None):
    return {"m0": Q(0), "m1": Q(0) if m1 is None else m1,
            "v0": Q(0) if v0 is None else v0, "c": Q(0) if c is None else c,
            "v1": Q(1) if v1 is None else v1, "beta": Q(1) if beta is None else beta,
            "delta": Q(1) if delta is None else delta}


def _success(case_id, law, low, high, word, value, candidates, bracket, tie, reason, mean, scale):
    return {"id": case_id, "operation": "maximize_scalar_f32",
            "arguments": (law, low, high),
            "expected": {"word": word, "value": value, "candidate_words": candidates,
                         "first_nonpositive_derivative_word": bracket, "objective_tie": tie,
                         "reason": reason, "exact_objective": {"mean": mean, "scale": scale,
                                                             "beta": law["beta"], "delta": law["delta"]}}}


def fixed_cases():
    s, m = Q(1, 1 << 23), Q(1, 1 << 149)
    maximum = Q(((1 << 24) - 1) << 104)
    last, base = 0x7f7fffff, 0x3f800000
    zmid = Q(1) + 3 * s / 2
    submid, lastmid = m / 2, maximum - (1 << 103)
    z_asym = Q(1) + s / 3
    lo_43, hi_43 = 0x3faaaaaa, 0x3faaaaab
    z_43_high = Q(4, 3) + s / 3
    linear = "LINEAR_OBJECTIVE_ENDPOINT_OR_LOW_WORD_TIE"
    interior = "FIRST_NONPOSITIVE_DERIVATIVE_NEIGHBORS"
    return (
        _success("S01", _law(Q(1), v0=Q(1), v1=Q(0)), 0, last,
                 last, maximum, (last,), None, False, linear, maximum, Q(2)),
        _success("S02", _law(Q(-1), v0=Q(1), v1=Q(0)), 0, last,
                 0, Q(0), (0,), None, False, linear, Q(0), Q(2)),
        _success("S03", _law(v0=Q(1), v1=Q(0)), base + 1, base + 2,
                 base + 1, Q(1) + s, (base + 1,), None, True, linear, Q(0), Q(2)),
        _success("S04", _law(Q(3, 5)), 0, last,
                 0x3f400000, Q(3, 4), (0x3f3fffff, 0x3f400000), 0x3f400000,
                 False, interior, Q(9, 20), Q(25, 16)),
        _success("S05", _law(Q(4, 5)), 0, last,
                 hi_43, z_43_high, (lo_43, hi_43), hi_43, False, interior,
                 Q(4, 5) * z_43_high, Q(1) + z_43_high * z_43_high),
        _success("S06", _law(Q(-3, 5), v0=Q(1), c=Q(-1)), 0, last,
                 0x3e800000, Q(1, 4), (0x3e7fffff, 0x3e800000), 0x3e800000,
                 False, interior, Q(-3, 20), Q(25, 16)),
        _success("S07", _law(v0=zmid*zmid, c=-zmid), base + 1, base + 2,
                 base + 1, Q(1) + s, (base + 1, base + 2), base + 2,
                 True, interior, Q(0), Q(1) + s*s/4),
        _success("S08", _law(v0=submid*submid, c=-submid), 0, 1,
                 0, Q(0), (0, 1), 1, True, interior, Q(0), Q(1) + m*m/4),
        _success("S09", _law(v0=lastmid*lastmid, c=-lastmid), last - 1, last,
                 last - 1, maximum - (1 << 104), (last - 1, last), last,
                 True, interior, Q(0), Q(1) + (1 << 206)),
        _success("S10", _law(), 0, 1, 0, Q(0), (0,), None, False,
                 "NONINCREASING_FROM_LEFT_ENDPOINT", Q(0), Q(1)),
        _success("S11", _law(v0=(maximum+1)*(maximum+1), c=-(maximum+1)), 0, last,
                 last, maximum, (last,), None, False,
                 "NONDECREASING_THROUGH_RIGHT_ENDPOINT", Q(0), Q(2)),
        _success("S12", _law(), last, last, last, maximum, (last,), None, False,
                 "SINGLETON_INTERVAL", Q(0), Q(1) + maximum*maximum),
        _success("S13", _law(v0=z_asym*z_asym, c=-z_asym), base, base + 1,
                 base, Q(1), (base, base + 1), base + 1, False, interior,
                 Q(0), Q(1) + s*s/9),
        _success("S14", _law(Q(12, 5), beta=Q(2), delta=Q(4)), 0, last,
                 0x3fc00000, Q(3, 2), (0x3fbfffff, 0x3fc00000), 0x3fc00000,
                 False, interior, Q(18, 5), Q(25, 16)),
        {"id": "E01", "operation": "maximize_scalar_f32",
         "arguments": (_law(v0=Q(1), c=Q(2)), 0, 1),
         "expected": {"error": "POSITIVE_SEMIDEFINITE_AFFINE_COVARIANCE"}},
        {"id": "E02", "operation": "maximize_scalar_f32",
         "arguments": (_law(beta=Q(0)), 0, 1),
         "expected": {"error": "POSITIVE_NDU_PARAMETERS"}},
        {"id": "E03", "operation": "maximize_scalar_f32",
         "arguments": (_law(), 2, 1),
         "expected": {"error": "NONEMPTY_NONNEGATIVE_FINITE_WORD_INTERVAL"}},
        {"id": "R01", "operation": "radical_difference_sign",
         "arguments": (Q(1), Q(1), Q(1)), "expected": {"sign": 1}},
        {"id": "R02", "operation": "radical_difference_sign",
         "arguments": (Q(1), Q(1), Q(9)), "expected": {"sign": -1}},
        {"id": "R03", "operation": "radical_difference_sign",
         "arguments": (Q(1), Q(1), Q(4)), "expected": {"sign": 0}},
    )


def _equal(actual, expected, label):
    if type(actual) is not type(expected):
        raise AssertionError("ORACLE_TYPE:" + label)
    if type(expected) is dict:
        if set(actual) != set(expected):
            raise AssertionError("ORACLE_FIELDS:" + label)
        for key in expected:
            _equal(actual[key], expected[key], label + ":" + key)
    elif type(expected) is tuple:
        if len(actual) != len(expected):
            raise AssertionError("ORACLE_LENGTH:" + label)
        for index, (a, b) in enumerate(zip(actual, expected)):
            _equal(a, b, label + ":" + str(index))
    elif actual != expected:
        raise AssertionError("ORACLE_VALUE:" + label)


def _check_result(case, result):
    if case["operation"] == "radical_difference_sign":
        _equal(result, case["expected"]["sign"], case["id"] + ":sign")
        return
    if type(result) is not dict:
        raise AssertionError("SCALAR_RESULT_DICT")
    expected = case["expected"]
    for key, value in expected.items():
        _equal(result[key], value, case["id"] + ":" + key)
    _equal(result["schema"], "hepta.scalar-affine-ndu.f32-result.v1", "schema")
    _equal(result["status"], "EXACT_SCALAR_WORD_OPTIMUM_CONDITIONAL_ON_CALLER_LAW", "status")
    _equal(result["tie_rule"], "LOWEST_WORD", "tie_rule")
    for key in ("complete_payoff_law_authenticated", "protected_word_interval_authenticated",
                "whole_network_optimality_claimed"):
        _equal(result[key], False, key)
    for key in ("weight_bytes_written", "model_calls", "gradient_calls"):
        _equal(result[key], 0, key)
    counts = result["counts"]
    keys = {"derivative_sign_calls", "bisection_comparisons", "objective_difference_calls", "F32_decodes"}
    if type(counts) is not dict or set(counts) != keys:
        raise AssertionError("SCALAR_COUNT_FIELDS")
    if not all(type(value) is int and value >= 0 for value in counts.values()):
        raise AssertionError("NONNEGATIVE_INTEGER_COUNTS")
    b = counts["bisection_comparisons"]
    if b > 31:
        raise AssertionError("BISECTION_BOUND")
    reason = expected["reason"]
    if reason in ("LINEAR_OBJECTIVE_ENDPOINT_OR_LOW_WORD_TIE", "SINGLETON_INTERVAL"):
        desired = (0, 0, 0, 1)
    elif reason == "NONINCREASING_FROM_LEFT_ENDPOINT":
        desired = (1, 0, 0, 2)
    elif reason == "NONDECREASING_THROUGH_RIGHT_ENDPOINT":
        desired = (2, 0, 0, 3)
    elif reason == "FIRST_NONPOSITIVE_DERIVATIVE_NEIGHBORS":
        desired = (b + 2, b, 1, b + 5)
    else:
        raise AssertionError("FIXED_REASON")
    actual = tuple(counts[key] for key in ("derivative_sign_calls", "bisection_comparisons",
                                         "objective_difference_calls", "F32_decodes"))
    _equal(actual, desired, "source_count_relationship")


def to_wire(value):
    if type(value) is Q:
        return {"numerator_hex": ("-" if value.numerator < 0 else "") + format(abs(value.numerator), "x"),
                "denominator_hex": format(value.denominator, "x")}
    if type(value) is dict:
        if not all(type(key) is str for key in value):
            raise TypeError("STRING_WIRE_KEYS")
        return {key: to_wire(item) for key, item in value.items()}
    if type(value) in (tuple, list):
        return [to_wire(item) for item in value]
    if value is None or type(value) in (str, int, bool):
        return value
    raise TypeError("ORACLE_WIRE_TYPE")


def execute_fixed_cases(scalar_module, emit):
    """Future-only pure component entry; the caller must supply bound original module."""
    if not callable(emit):
        raise TypeError("DURABLE_EMIT_REQUIRED")
    cases = fixed_cases()
    expected_ids = tuple("S" + str(i).zfill(2) for i in range(1, 15)) + (
        "E01", "E02", "E03", "R01", "R02", "R03")
    if len(cases) != 20 or tuple(case["id"] for case in cases) != expected_ids:
        raise AssertionError("FIXED_CASE_ORDER")
    calls = {"maximize_scalar_f32": scalar_module.maximize_scalar_f32,
             "radical_difference_sign": scalar_module.radical_difference_sign}
    counts = {"cases_started": 0, "cases_completed": 0, "returned": 0,
              "expected_rejections": 0, "case_records_persisted": 0}
    for case in cases:
        counts["cases_started"] += 1
        result, error, unexpected = None, None, None
        try:
            result = calls[case["operation"]](*case["arguments"])
        except ValueError as exc:
            error = str(exc)
        except Exception as exc:
            unexpected = exc
            error = type(exc).__name__ + ":" + str(exc)
        try:
            if unexpected is not None:
                raise unexpected
            if "error" in case["expected"]:
                _equal(error, case["expected"]["error"], case["id"] + ":rejection")
                _equal(result, None, "rejection_has_no_return")
                counts["expected_rejections"] += 1
            else:
                _equal(error, None, "no_unexpected_rejection")
                _check_result(case, result)
                counts["returned"] += 1
            counts["cases_completed"] += 1
        except Exception as exc:
            emit(to_wire({"id": case["id"], "status": "ORACLE_CHECK_FAILED",
                          "arguments": case["arguments"], "expected": case["expected"],
                          "actual_result": result, "actual_error": error,
                          "check_error": type(exc).__name__ + ":" + str(exc), "counts": counts.copy()}))
            raise
        emit(to_wire({"id": case["id"], "status": "EXPECTED_REJECTION" if error is not None else "CHECKED_RETURN",
                      "arguments": case["arguments"], "expected": case["expected"],
                      "actual_result": result, "actual_error": error, "counts": counts.copy()}))
        counts["case_records_persisted"] += 1
    if counts != {"cases_started": 20, "cases_completed": 20, "returned": 17,
                  "expected_rejections": 3, "case_records_persisted": 20}:
        raise AssertionError("FINAL_FIXED_COUNTS")
    return counts
