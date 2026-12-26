"""Passive comparison of saved return words. No load, proof or native call."""
from fractions import Fraction as Q
from bridge_exact_records import clone
from fee_budget_bridge import (
    admit, PROFILE, ETA, EXP_SCALE, FEE_DENOMINATOR, BUDGET_SCALE)
from gate_reference import (
    GENERAL_PROFILE, exact_reference, fraction_verdict,
    scaled_budget, encode_upper_cost_ratio)

def compare_saved_return(prepared, returned, *, retain):
    """Caller must preserve/authenticate the original backend response separately.

    This function reports consistency, not evidence that a backend ran.
    Reconstructs four directed quantizations with the old independent helper;
    no exp producer is called again.
    """
    if not callable(retain):
        raise ValueError("Explicit durable comparison retainer")
    retain(clone({"stage": "comparison_intent", "returned": returned,
                  "prepared": prepared}))
    request = admit(prepared["request"])
    bound = prepared["exp"]
    if (prepared["schema"] != "hia.exp-fee-bridge.request.v1"
            or prepared["profile"] != PROFILE
            or prepared["eta"] != ETA
            or prepared["exact_x"] != ETA*request["cost"]
            or prepared["budget_scale"] != BUDGET_SCALE
            or prepared["fee_denominator"] != FEE_DENOMINATOR
            or bound["x"] != ETA*request["cost"]
            or bound["denominator"] != EXP_SCALE
            or bound["upper"] != Q(bound["upper_numerator"], EXP_SCALE)
            or type(bound["upper_numerator"]) is not int
            or not EXP_SCALE <= bound["upper_numerator"] < 55*EXP_SCALE):
        raise ValueError("Prepared bridge metadata differs")
    fee = encode_upper_cost_ratio(bound["upper_numerator"], EXP_SCALE,
                                  FEE_DENOMINATOR)
    if (prepared["fee_numerator"] != fee % 65536
            or prepared["fee_upper"] != Q(fee % 65536, FEE_DENOMINATOR)):
        raise ValueError("Saved fee metadata differs from its exact packing")
    words = [request["n"]+512*request["d"], fee]
    for label, upper in (("child0", True), ("child1", True), ("parent", False)):
        value = request[label]
        words.append(scaled_budget(value.numerator, value.denominator,
                                   BUDGET_SCALE, upper=upper))
    integer = exact_reference(words, profile=GENERAL_PROFILE)
    rational = fraction_verdict(words, profile=GENERAL_PROFILE)
    result = {"schema": "hia.exp-fee-bridge.saved-comparison.v1",
        "arguments": words, "supplied_return": returned,
        "independent_integer": integer, "independent_fraction_return": rational,
        "reconstructed_words_equal": prepared["arguments"] == words,
        "return_word_equal": type(returned) is int
                            and returned == integer["return_word"] == rational,
        "native_calls_here": 0, "exp_calls_here": 0,
        "source_and_actual_backend_authentication_required": True,
        "conditional_real_gate_supported": type(returned) is int and returned == 1
            and prepared["arguments"] == words and returned == integer["return_word"] == rational,
        "quantization_reconstruction_divisions": 4}
    retain(clone({"stage": "comparison_returned_before_assert", "result": result}))
    if not result["reconstructed_words_equal"] or not result["return_word_equal"]:
        raise ValueError("Saved backend return or prepared ABI differs from exact references")
    return result
