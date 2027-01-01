"""Fixed, hand-derived cases for the reviewed F32 anchor component.

Source only. Importing this file defines functions; it does not build fixtures or
invoke the reviewed modules. A separate reviewed owner must bind module files,
install resource limits, obtain Root admission, and persist every emitted prefix.
This is not an SDK/native, model, F64-consumer, or container patch experiment.
"""
from fractions import Fraction as Q


def _words(first=0, second=0):
    return (first, second) + (0,) * 10


def _values(first, second=None):
    return (first, Q(0) if second is None else second) + (Q(0),) * 10


def _coefficients(first=0, second=0):
    return (Q(first), Q(second)) + (Q(0),) * 10


def _guard(name, constant, first=0, second=0):
    return ({"name": name, "constant": constant,
             "coefficients": _coefficients(first, second)},)


def _round_case(case_id, value, word=None, tie=None, decoded=None, error=None):
    expected = {"error": error} if error else {"word": word, "nearest_even_tie": tie, "value": decoded,
                                                          "half_value_error": decoded - value}
    return {"id": case_id, "operation": "nearest_even_half_word",
            "arguments": (value,), "expected": expected}


def _path_case(case_id, original, target, guards, old_cost, costs, trials, expected):
    return {"id": case_id, "operation": "bounded_anchor_path",
            "arguments": (original, target, guards, old_cost, costs, trials),
            "expected": expected}


def _returned_path(words, tau, safe, exponent, moving, records, round_calls):
    changed = any(record["changed_half_words"] != 0 for record in records[-1:])
    return {"status": "FORMAL_GUARDS_PASSED_CHANGED_WORDS" if changed else "ORIGINAL_WORDS_NO_EDIT",
            "selected_half_words": words, "selected_tau": tau,
            "safe_tau": safe, "first_guaranteed_original_dyadic_exponent": exponent,
            "moving_half_values": moving, "nearest_even_calls": round_calls,
            "decoded_checks": 2 + len(records), "records": tuple(records)}


def _record(tau, words, changed, passed, failures, budget_failed, slack, cost, fallback=False):
    return {"nominal_tau": tau, "half_words": words, "changed_half_words": changed,
            "passed": passed, "failing_guard_names": failures,
            "budget_failed": budget_failed, "minimum_guard_slack": slack,
            "weighted_cost": cost, "budget_slack": Q(4) - cost,
            "explicit_original_fallback": fallback}


def fixed_cases():
    """Construct exactly the predeclared 18 inputs and analytical expectations."""
    zero, one, s = Q(0), Q(1), Q(1, 1 << 23)
    maximum = Q(((1 << 24) - 1) << 104)
    base, following, second, last = 0x3f800000, 0x3f800001, 0x3f800002, 0x7f7fffff
    zcost = (zero,) * 12
    tautology = _guard("zero", zero)
    target = one + 7 * s / 4
    ceiling = _guard("ceiling", 2 * target, -1)
    original = _words(base)
    target_values = _values(target)
    first_bad = _record(one, _words(second), 1, False, ("ceiling",), False, -s / 2, zero)
    half_good = _record(Q(1, 2), _words(following), 1, True, (), False, 3 * s / 2, zero)
    fallback = _record(zero, original, 0, True, (), False, 7 * s / 2, zero, True)
    zero_slack_guard = _guard("zero_slack", Q(-2), -1, 2)
    zero_slack_bad = _record(one, _words(following, base), 1, False,
                             ("zero_slack",), False, -2 * s, zero)
    zero_slack_good = _record(Q(1, 2), _words(base, base), 0, True, (), False, zero, zero)
    old_cost = Q(4) - 2 * target
    budget_bad = _record(one, _words(second), 1, False, (), True, zero, Q(4) + s / 2)
    budget_good = _record(Q(1, 2), _words(following), 1, True, (), False, zero, Q(4) - 3 * s / 2)
    max_unchanged = _record(one, _words(last), 0, True, (), False, zero, zero)
    return (
        _round_case("R01", zero, 0x00000000, False, zero),
        _round_case("R02", Q(1, 1 << 150), 0x00000000, True, zero),
        _round_case("R03", Q(3, 1 << 151), 0x00000001, False, Q(1, 1 << 149)),
        _round_case("R04", one + s / 2, base, True, one),
        _round_case("R05", one + 3 * s / 2, second, True, one + 2 * s),
        _round_case("R06", maximum, last, False, maximum),
        _round_case("R07", maximum - (1 << 103), last - 1, True, maximum - (1 << 104)),
        _round_case("R08", maximum + 1, error="BOUNDED_NONNEGATIVE_HALF_VALUE"),
        {"id": "D01", "operation": "nonnegative_f32_value", "arguments": (0x80000000,),
         "expected": {"error": "FINITE_NONNEGATIVE_F32_WORD"}},
        {"id": "D02", "operation": "nonnegative_f32_value", "arguments": (0x7fc00000,),
         "expected": {"error": "FINITE_NONNEGATIVE_F32_WORD"}},
        _path_case("A01", original, target_values, ceiling, zero, zcost, 3,
                   _returned_path(_words(following), Q(1, 2), Q(1, 7), 3, 1,
                                  (first_bad, half_good), 24)),
        _path_case("A02", original, target_values, ceiling, zero, zcost, 2,
                   _returned_path(original, zero, Q(1, 7), 3, 1, (first_bad, fallback), 12)),
        _path_case("A03", original, target_values, ceiling, zero, zcost, 1,
                   _returned_path(original, zero, Q(1, 7), 3, 1, (fallback,), 0)),
        _path_case("A04", _words(base, base), _values(one + 3 * s / 4, one + 3 * s / 8),
                   zero_slack_guard, zero, zcost, 3,
                   _returned_path(_words(base, base), Q(1, 2), Q(1, 3), 2, 2,
                                  (zero_slack_bad, zero_slack_good), 24)),
        _path_case("A05", original, target_values, tautology, old_cost, _coefficients(1), 3,
                   _returned_path(_words(following), Q(1, 2), Q(1, 7), 3, 1,
                                  (budget_bad, budget_good), 24)),
        _path_case("A06", _words(last), _values(maximum), tautology, zero, zcost, 2,
                   _returned_path(_words(last), one, one, 0, 0, (max_unchanged,), 12)),
        _path_case("A07", original, _values(zero), _guard("nonpositive", zero, -1),
                   zero, zcost, 2, {"error": "ORIGINAL_ANCHOR_MUST_PASS"}),
        _path_case("A08", _words(), _values(one), _guard("nonpositive", zero, -1),
                   zero, zcost, 2, {"error": "CONTINUOUS_TARGET_MUST_PASS"}),
    )


def _equal(actual, expected, label):
    if type(actual) is not type(expected) or actual != expected:
        raise AssertionError("FIXED_EXPECTATION_MISMATCH:" + label)


def _known_values():
    s = Q(1, 1 << 23)
    maximum = Q(((1 << 24) - 1) << 104)
    return {0x00000000: Q(0), 0x00000001: Q(1, 1 << 149),
            0x3f800000: Q(1), 0x3f800001: Q(1) + s,
            0x3f800002: Q(1) + 2 * s, 0x7f7ffffe: maximum - (1 << 104),
            0x7f7fffff: maximum}


def _check_return(case, result):
    if type(result) is not dict:
        raise AssertionError("RESULT_MUST_BE_DICT")
    expected = case["expected"]
    if case["operation"] == "nearest_even_half_word":
        for key, value in expected.items():
            _equal(result[key], value, case["id"] + ":" + key)
        count = result["binary_search_comparisons"]
        if type(count) is not int or not 1 <= count <= 31:
            raise AssertionError("RN32_COMPARISON_BOUND")
        return
    if case["operation"] != "bounded_anchor_path":
        raise AssertionError("NO_EXPECTED_DECODE_RETURN_CASE")
    _equal(result["schema"], "hepta.quantized-anchor-path.result.v1", "schema")
    for key in ("status", "selected_half_words", "selected_tau", "nearest_even_calls", "decoded_checks"):
        _equal(result[key], expected[key], case["id"] + ":" + key)
    _equal(result["guard_rows_per_check"], 1, "one_guard")
    for key in ("safe_tau", "first_guaranteed_original_dyadic_exponent", "moving_half_values"):
        _equal(result["anchor_plateau"][key], expected[key], case["id"] + ":plateau:" + key)
    _equal(result["anchor_plateau"]["strict_midpoint_interior"], True, "interior")
    _equal(result["original_check"]["passed"], True, "original_pass")
    _equal(result["continuous_target_check"]["passed"], True, "target_pass")
    for key in ("realized_affine_membership_claimed", "actual_F64_consumer_checked",
                "quality_improvement_claimed", "production_adoption_admitted"):
        _equal(result[key], False, key)
    for key in ("model_calls", "gradient_steps", "candidate_materializations"):
        _equal(result[key], 0, key)
    _equal(type(result["records"]), tuple, "records_tuple_type")
    _equal(len(result["records"]), len(expected["records"]), "record_count")
    known = _known_values()
    for index, (actual_record, expected_record) in enumerate(zip(result["records"], expected["records"])):
        _equal(actual_record["index"], index, "record_index")
        for key, value in expected_record.items():
            _equal(actual_record[key], value, case["id"] + ":record:" + str(index) + ":" + key)
        decoded = tuple(known[word] for word in expected_record["half_words"])
        _equal(actual_record["decoded_half_values"], decoded, "literal_known_decodes")
    comparisons = result["binary_search_comparisons"]
    if type(comparisons) is not int or not 0 <= comparisons <= 31 * result["nearest_even_calls"]:
        raise AssertionError("PATH_RN32_COMPARISON_BOUND")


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
    raise TypeError("FIXTURE_WIRE_TYPE")


def execute_fixed_cases(affine_module, anchor_module, emit):
    """Future-only component entry. The external owner must bind both modules.

    emit must create/persist each JSON-safe record before returning. This
    function owns no file/clock/OS/SDK; it is not an execution admission.
    """
    if not callable(emit):
        raise TypeError("DURABLE_EMIT_CALLBACK_REQUIRED")
    cases = fixed_cases()
    if len(cases) != 18 or tuple(case["id"] for case in cases) != (
            "R01", "R02", "R03", "R04", "R05", "R06", "R07", "R08",
            "D01", "D02", "A01", "A02", "A03", "A04", "A05", "A06", "A07", "A08"):
        raise AssertionError("FIXED_CASE_ORDER")
    functions = {"nearest_even_half_word": affine_module.nearest_even_half_word,
                 "nonnegative_f32_value": affine_module.nonnegative_f32_value,
                 "bounded_anchor_path": anchor_module.bounded_anchor_path}
    counts = {"cases_started": 0, "cases_completed": 0, "returned": 0,
              "expected_rejections": 0, "case_records_persisted": 0}
    for case in cases:
        counts["cases_started"] += 1
        result, error, unexpected = None, None, None
        try:
            result = functions[case["operation"]](*case["arguments"])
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
                if result is not None:
                    raise AssertionError("REJECTION_RETURNED_VALUE")
                counts["expected_rejections"] += 1
            else:
                _equal(error, None, case["id"] + ":no_error")
                _check_return(case, result)
                counts["returned"] += 1
            counts["cases_completed"] += 1
        except Exception as exc:
            emit(to_wire({"id": case["id"], "status": "FIXTURE_CHECK_FAILED",
                          "arguments": case["arguments"], "expected": case["expected"],
                          "actual_result": result, "actual_error": error,
                          "check_error": type(exc).__name__ + ":" + str(exc), "counts": counts.copy()}))
            raise
        emit(to_wire({"id": case["id"], "status": "EXPECTED_REJECTION" if error is not None else "CHECKED_RETURN",
                      "arguments": case["arguments"], "expected": case["expected"],
                      "actual_result": result, "actual_error": error, "counts": counts.copy()}))
        counts["case_records_persisted"] += 1
    if counts != {"cases_started": 18, "cases_completed": 18, "returned": 13,
                  "expected_rejections": 5, "case_records_persisted": 18}:
        raise AssertionError("FIXED_FINAL_COUNTS")
    return counts
