"""Frozen twenty-two cases; original analyze called once per case, no re-entry."""
import hashlib
import json
import types

FIXTURE_SHA256 = "3edcf92fff0a021ca7d95c8236210272d9c52fff0b43a81316f46783e8b8bbb3"
COMPONENT_SHA256 = "616352e3078e506c4400cf29b515b10ba905413338c59eb24df796dc1e0830f2"
_EXECUTION_STARTED = False

def require(ok, message):
    if not ok:
        raise ValueError(message)

def unique_object(pairs):
    out = {}
    for key, value in pairs:
        require(key not in out, "DUPLICATE_JSON_KEY")
        out[key] = value
    return out

def strict_equal(left, right):
    if type(left) is not type(right):
        return False
    if type(left) is dict:
        return set(left) == set(right) and all(strict_equal(left[k], right[k]) for k in left)
    if type(left) is list:
        return len(left) == len(right) and all(strict_equal(a, b) for a, b in zip(left, right))
    return left == right

def execute_fixed_cases(component, fixture_bytes, emit):
    global _EXECUTION_STARTED
    require(_EXECUTION_STARTED is False, "NO_REENTRY")
    _EXECUTION_STARTED = True
    require(type(component) is types.ModuleType and callable(emit), "OWNER_INTERFACE")
    require(type(fixture_bytes) is bytes and len(fixture_bytes) <= 32768, "FIXTURE_BYTES")
    require(hashlib.sha256(fixture_bytes).hexdigest() == FIXTURE_SHA256, "FIXTURE_SHA")
    doc = json.loads(fixture_bytes.decode("utf-8"), object_pairs_hook=unique_object)
    require(doc["schema"] == "hepta.ndu-common-box.hand-cases.v1"
            and doc["status"] == "UNEXECUTED_HAND_EXPECTATIONS"
            and doc["planned_reference_calls"] == 22
            and doc["planned_returns"] == 16
            and doc["planned_ValueError_rejections"] == 6
            and doc["actual_test_execution"] == 0
            and doc["expected_outputs_computed_by_reference"] is False,
            "FROZEN_HEADER")
    cases = doc["cases"]
    require(type(cases) is list and len(cases) == 22
            and len({c["id"] for c in cases}) == 22, "FROZEN_INVENTORY")
    target = vars(component).get("analyze")
    require(type(target) is types.FunctionType
            and target.__globals__ is vars(component)
            and target.__module__ == component.__name__, "BOUND_ANALYZE")
    counts = dict(cases_started=0, api_calls_started=0, api_returns=0,
                  api_exceptions=0, expected_rejections_completed=0,
                  records_emitted=0, cases_completed=0)
    for ordinal, case in enumerate(cases, 1):
        counts["cases_started"] += 1
        require(type(case) is dict and set(case) == {"id","input","expected","hand_check"}
                and type(case["id"]) is str and type(case["hand_check"]) is str,
                "CASE_STRUCTURE")
        expected = case["expected"]
        require(type(expected) is dict and expected["kind"] in ("RETURN","VALUE_ERROR"),
                "EXPECTED_KIND")
        if expected["kind"] == "RETURN":
            require(set(expected) == {"kind","monotone","criteria","branches"}
                    and type(expected["monotone"]) is bool, "EXPECTED_RETURN")
        else:
            require(set(expected) == {"kind"}, "EXPECTED_REJECTION")
        counts["api_calls_started"] += 1
        try:
            value = target(case["input"])
        except Exception as error:
            counts["api_exceptions"] += 1
            actual = dict(kind="VALUE_ERROR" if type(error) is ValueError else "UNEXPECTED_EXCEPTION",
                          exception_type=type(error).__name__, message=str(error))
            passed = expected["kind"] == "VALUE_ERROR" and type(error) is ValueError
        else:
            counts["api_returns"] += 1
            actual = dict(kind="RETURN", value=value)
            passed = False
            if expected["kind"] == "RETURN" and type(value) is dict:
                rows = value.get("coordinate_conditions")
                if type(rows) is list and all(type(row) is dict for row in rows):
                    passed = (
                        value.get("schema") == "hepta.ndu-common-box.exact-reference-result.v1"
                        and value.get("input_mode") == case["input"]["mode"]
                        and value.get("all_laws_in_defined_set_common_box_order_nondecreasing")
                            is expected["monotone"]
                        and value.get("universal_box_hypograph_value_equivalence")
                            is expected["monotone"]
                        and strict_equal([row.get("limiting_rational_criterion") for row in rows],
                                         expected["criteria"])
                        and strict_equal([row.get("branch") for row in rows], expected["branches"])
                        and all(value.get(key) is False for key in (
                            "actual_task_covered","actual_conic_program_admitted",
                            "robust_NDU_minimum_at_vertices_claimed",
                            "float_inputs_or_sqrt_used","parameter_or_policy_optimization_performed")))
        record = dict(schema="hepta.box22.fixed-record.v1", ordinal=ordinal,
                      case_id=case["id"], input_as_frozen=case["input"],
                      expected_as_frozen=expected, hand_check_as_frozen=case["hand_check"],
                      actual=actual, matches_handwritten_expectation=passed,
                      counts_before_emit=dict(counts))
        raw = (json.dumps(record, ensure_ascii=False, sort_keys=True,
                          separators=(",",":"), allow_nan=False)+"\n").encode("utf-8")
        require(len(raw) <= 16384, "RECORD_BYTES")
        emit(raw)
        counts["records_emitted"] += 1
        require(passed, "FIXED_CASE_MISMATCH:" + case["id"])
        if expected["kind"] == "VALUE_ERROR":
            counts["expected_rejections_completed"] += 1
        counts["cases_completed"] += 1
    require(counts == dict(cases_started=22, api_calls_started=22, api_returns=16,
                          api_exceptions=6, expected_rejections_completed=6,
                          records_emitted=22, cases_completed=22), "FINAL_COUNTS")
    return dict(schema="hepta.box22.fixed-summary.v1", counts=counts,
                fixture_sha256=FIXTURE_SHA256, component_sha256=COMPONENT_SHA256,
                original_verify_hand_case_calls=0,
                original_analyze_calls=22, internal_rational_operations_instrumented=False,
                actual_task_covered=False, actual_conic_program_admitted=False,
                robust_NDU_minimum_at_vertices_claimed=False,
                new_model_solver_RNG_HIA_calls=0)
