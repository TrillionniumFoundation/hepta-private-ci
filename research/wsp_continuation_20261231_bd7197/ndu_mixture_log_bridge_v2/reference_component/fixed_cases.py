"""Fixed handwritten cases for the exact mixed-law reference.

Source-only preparation. A separately reviewed bounded owner must authenticate
the module and this fixture before invoking execute_fixed_cases exactly once.
No target import, source execution, data access, RNG, or numerical call occurs
at module definition. Expected values are frozen inputs, not recomputed oracles.
"""
from fractions import Fraction
import hashlib
import json
import re
import types

FIXTURE_SHA256 = "5c4a0c488ff57e9ae1d5b7c36e4bd6f8b0c662a21a4a3e4175f8a1dd3f5767ab"
COMPONENT_SHA256 = "9291e989391e79b022414284030b48062e6627d79a8ffd002057fd7a901eae44"
MAX_FIXTURE_BYTES = 65536
MAX_SERIALIZED_RECORD_BYTES = 65536
MAX_RECORDS = 18
MAX_DECODE_NODES = 4096
MAX_DECODE_DEPTH = 16
MAX_INPUT_INTEGER_BITS = 16
APIS = ("extrema_fixed_payoff", "separate_extrema_gain_lower",
        "complete_gain_cover", "radical_sign", "sqrt_interval")
_EXECUTION_STARTED = False


def require(condition, message):
    if not condition:
        raise ValueError(message)


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, "DUPLICATE_JSON_KEY")
        result[key] = value
    return result


def decode(value, counters, depth=0):
    counters["nodes"] += 1
    require(counters["nodes"] <= MAX_DECODE_NODES and depth <= MAX_DECODE_DEPTH,
            "FIXED_DECODE_BUDGET")
    if type(value) is dict:
        if set(value) == {"q"}:
            pair = value["q"]
            require(type(pair) is list and len(pair) == 2
                    and all(type(x) is str and re.fullmatch(r"-?(0|[1-9][0-9]*)", x)
                            for x in pair), "RATIONAL_LITERAL")
            numerator, denominator = int(pair[0]), int(pair[1])
            require(denominator > 0 and max(abs(numerator).bit_length(),
                    denominator.bit_length()) <= MAX_INPUT_INTEGER_BITS,
                    "FIXED_RATIONAL_LITERAL_BOUND")
            return Fraction(numerator, denominator)
        if set(value) == {"tuple"}:
            require(type(value["tuple"]) is list, "TUPLE_LITERAL")
            return tuple(decode(x, counters, depth + 1) for x in value["tuple"])
        if set(value) == {"invalid_float_literal"}:
            require(value["invalid_float_literal"] == "0.0", "FIXED_INVALID_FLOAT")
            return 0.0
        return {key: decode(item, counters, depth + 1) for key, item in value.items()}
    if type(value) is list:
        return [decode(item, counters, depth + 1) for item in value]
    require(value is None or type(value) in (str, bool, int), "FIXED_LITERAL_TYPE")
    if type(value) is int:
        require(abs(value).bit_length() <= MAX_INPUT_INTEGER_BITS, "INTEGER_LITERAL_BOUND")
    return value


def encode(value):
    if type(value) is Fraction:
        return {"q": [str(value.numerator), str(value.denominator)]}
    if type(value) is tuple:
        return {"tuple": [encode(x) for x in value]}
    if type(value) is list:
        return [encode(x) for x in value]
    if type(value) is dict:
        require(all(type(key) is str for key in value), "OUTPUT_DICTIONARY_KEYS")
        return {key: encode(item) for key, item in value.items()}
    require(value is None or type(value) in (str, bool, int), "EXACT_OUTPUT_TYPE")
    return value


def strict_match(actual, expected, subset=False):
    if type(actual) is not type(expected):
        return False
    if type(expected) is dict:
        if not set(expected).issubset(actual):
            return False
        if not subset and set(actual) != set(expected):
            return False
        return all(strict_match(actual[key], item, False) for key, item in expected.items())
    if type(expected) in (tuple, list):
        return len(actual) == len(expected) and all(
            strict_match(a, b, False) for a, b in zip(actual, expected))
    return actual == expected

def execute_fixed_cases(component, fixture_bytes, emit):
    """Invoke 18 frozen API calls once; emit each observed outcome before asserting it.

    The caller owns source/environment authentication, resource limits, durable
    record writes, failure-prefix collection, and external terminal observation.
    This function never grants scientific or deployment admission.
    """
    global _EXECUTION_STARTED
    require(_EXECUTION_STARTED is False, "NO_REENTRY")
    _EXECUTION_STARTED = True
    require(type(component) is types.ModuleType and callable(emit), "FIXED_OWNER_INTERFACE")
    require(type(fixture_bytes) is bytes and len(fixture_bytes) <= MAX_FIXTURE_BYTES,
            "FIXTURE_BYTE_LIMIT")
    require(hashlib.sha256(fixture_bytes).hexdigest() == FIXTURE_SHA256,
            "FROZEN_FIXTURE_IDENTITY")
    document = json.loads(fixture_bytes.decode("utf-8"), object_pairs_hook=unique_object)
    require(document["schema"] == "hepta.mixed-law-ndu.handwritten-fixed18.v1"
            and document["component_sha256"] == COMPONENT_SHA256
            and document["case_count"] == MAX_RECORDS
            and document["execution_performed"] is False
            and document["observed_results"] is None, "FROZEN_FIXTURE_HEADER")
    cases = document["cases"]
    require(type(cases) is list and len(cases) == MAX_RECORDS
            and len({case["id"] for case in cases}) == MAX_RECORDS, "FIXED_CASE_INVENTORY")
    functions = {}
    for name in APIS:
        function = vars(component).get(name)
        require(type(function) is types.FunctionType
                and function.__globals__ is vars(component)
                and function.__module__ == component.__name__, "BOUND_COMPONENT_FUNCTION")
        functions[name] = function
    counts = {"cases_started": 0, "api_calls_started": 0, "api_returns": 0,
              "api_exceptions": 0, "expected_rejections_completed": 0,
              "records_emitted": 0, "cases_completed": 0}
    decode_counts = {"nodes": 0}
    for ordinal, case in enumerate(cases, 1):
        counts["cases_started"] += 1
        require(case["api"] in functions, "FIXED_API")
        args = decode(case["args"], decode_counts)
        expected = decode(case["expected"], decode_counts)
        counts["api_calls_started"] += 1
        outcome = None
        try:
            value = functions[case["api"]](*args)
        except Exception as error:
            counts["api_exceptions"] += 1
            outcome = {"kind": "raise", "exception_type": type(error).__name__,
                       "message": str(error)}
            passed = (expected["kind"] == "raise"
                      and type(error) is ValueError
                      and expected["exception_type"] == "ValueError"
                      and str(error) == expected["message"])
        else:
            counts["api_returns"] += 1
            outcome = {"kind": "return", "value": encode(value)}
            if expected["kind"] == "return" and "exact" in expected:
                passed = strict_match(value, expected["exact"])
            elif expected["kind"] == "return" and "subset" in expected:
                passed = strict_match(value, expected["subset"], subset=True)
            else:
                passed = False
        record = {"schema": "hepta.mixed-law-ndu.fixed18.record.v1",
                  "ordinal": ordinal, "case_id": case["id"], "api": case["api"],
                  "arguments_as_frozen": case["args"], "expected_as_frozen": case["expected"],
                  "actual": outcome, "matches_handwritten_expectation": passed,
                  "counts_before_emit": dict(counts)}
        raw = (json.dumps(record, ensure_ascii=False, sort_keys=True,
                          separators=(",", ":"), allow_nan=False) + "\n").encode("utf-8")
        require(len(raw) <= MAX_SERIALIZED_RECORD_BYTES, "SERIALIZED_RECORD_LIMIT")
        emit(raw)
        counts["records_emitted"] += 1
        require(passed, "FIXED_CASE_MISMATCH:" + case["id"])
        if expected["kind"] == "raise":
            counts["expected_rejections_completed"] += 1
        counts["cases_completed"] += 1
    require(counts == {"cases_started": 18, "api_calls_started": 18,
                      "api_returns": 13, "api_exceptions": 5,
                      "expected_rejections_completed": 5,
                      "records_emitted": 18, "cases_completed": 18},
            "FIXED_FINAL_COUNTS")
    return {"schema": "hepta.mixed-law-ndu.fixed18.summary.v1",
            "counts": counts, "decode_nodes": decode_counts["nodes"],
            "component_sha256": COMPONENT_SHA256, "fixture_sha256": FIXTURE_SHA256,
            "internal_component_arithmetic_calls_instrumented": False,
            "complete_payoff_law_authenticated": False,
            "actual_policy_adoption_admitted": False,
            "RNG_model_gradient_HIA_calls": 0}
