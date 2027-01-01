"""Compare only sealed actual returns with the independently frozen Fraction oracle."""
from fractions import Fraction


def numeric_check(raw_case, prepared, primary, reference):
    expected = reference["pure_output"]
    native = primary["native"]
    checks = {
        "literal_input_equal": [int(x) for x in raw_case["words"]] == prepared["input_i64"],
        "reference_status_consistent": reference["status"] == expected[0],
        "vm_returned": primary["vm"].get("status") == "returned",
        "vm_all_ten_equal": primary["vm"].get("values") == expected,
        "abi_status_zero": native["abi_status"] == 0,
        "core_status_equal": native["core_status"] == expected[0],
        "full_return_u64_equal": native["return_u64"] == expected[0],
        "input_unchanged": native["input_allocation_unchanged"] is True,
        "canaries_unchanged": native["output_outer_canaries_unchanged"] is True,
        "one_actual_native_call": native["native_calls"] == 1,
    }
    if expected[0] == 0:
        checks.update({
            "native_all_ten_equal": native["returned_output_i64"] == expected,
            "reference_writes_candidate": reference["native_output_written"] is True,
            "probability_codes_in_box": (1024 <= expected[1] <= 31744
                                          and 33792 <= expected[2] <= 64512),
            "aggregate_and_error_domain": (0 <= expected[3] <= (1 << 20) * expected[5]
                and 0 <= expected[4] <= (1 << 20) * expected[6]
                and 0 <= expected[5] < expected[6] <= (1 << 20)
                and 0 <= expected[7] <= expected[8] <= 8
                and expected[9] == 1 << 21),
            "original_contribution_error_bounds": reference["source_quantization_error_upper"]
                == [str(Fraction(expected[7], 1 << 21)), str(Fraction(expected[8], 1 << 21))],
            "error_sources_not_conflated": (reference["statistical_E_step_error_included"] is False
                and reference["stale_posterior_error_included"] is False
                and reference["production_adoption"] is False),
        })
        if expected[5] == 0:
            checks["zero_transition_keeps_old_h"] = expected[1] == prepared["input_i64"][2]
        literal = reference["literal_statistics_reference"]
        if literal is not None:
            checks["literal_quantization_error_within_bound"] = (
                abs(Fraction(literal["signed_F_error"])) <= Fraction(expected[7], 1 << 21)
                and abs(Fraction(literal["signed_C_error"])) <= Fraction(expected[8], 1 << 21)
                and literal["original_posterior_recomputed"] is False)
    else:
        checks.update({
            "noncandidate_no_output_write": native["output_allocation_unchanged"] is True,
            "no_candidate_diagnostics": expected[1:] == [0] * 9,
            "reference_no_output_write": reference["native_output_written"] is False,
        })
    return {"id": raw_case["id"], "checks": checks, "pass": all(checks.values()),
            "expected_status": expected[0], "owner_adoption": False, "pouw": False}


def abi_check(case, primary):
    # These eight expectations describe the published borrowed-buffer contract.
    # They do not come from the numeric oracle, and do not drive the native call.
    expected = {"A01": (0, 40), "A02": (0, 40), "A03": (0, 41), "A04": (0, 41),
                "A05": (2, 0), "A06": (2, 0), "A07": (4, 0), "A08": (1, 0)}
    abi_status, core_status = expected[case["id"]]
    native = primary["native"]
    checks = {
        "abi_status_equal": native["abi_status"] == abi_status,
        "core_status_equal": native["core_status"] == core_status,
        "full_return_u64_equal": native["return_u64"] == ((abi_status << 32) | core_status),
        "all_input_bytes_unchanged": native["input_allocation_unchanged"] is True,
        "all_output_bytes_unchanged": native["output_allocation_unchanged"] is True,
        "one_actual_native_call": native["native_calls"] == 1,
    }
    return {"id": case["id"], "checks": checks, "pass": all(checks.values())}


def relation_check(relation, reference_relations, primary):
    reference = reference_relations[relation["id"]]
    left, right = (primary[key]["native"]["returned_output_i64"] for key in relation["cases"])
    kind = relation["kind"]
    if kind in ("central_vs_split_fixed_integer_aggregate", "permutation"):
        passed = all(left[i] == right[i] for i in relation["equal_output_indices"])
        if kind == "central_vs_split_fixed_integer_aggregate":
            passed = passed and left[7:9] == [1, 1] and right[7:9] == [2, 2]
    elif kind == "h_tie_vs_one_unit_below":
        passed = left[1] == right[1] + 1 and left[2] == right[2]
    elif kind == "p_tie_vs_one_unit_below":
        passed = left[2] == right[2] + 1 and left[1] == right[1]
    elif kind == "repartition_and_requantization_not_integer_associativity":
        passed = (left[3] != right[3] and left[1:3] == right[1:3]
                  and left[7:9] == [3, 3] and right[7:9] == [1, 1])
    else:
        raise ValueError("unknown frozen relation")
    checks = {"independent_reference_passed": reference["passed"] is True,
              "native_left_matches_reference": left == reference["left"],
              "native_right_matches_reference": right == reference["right"],
              "actual_native_relation": passed}
    return {"id": relation["id"], "kind": kind, "checks": checks, "passed": all(checks.values())}
