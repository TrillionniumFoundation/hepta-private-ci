"""F64 case metadata crosslinks only; no MNI/MNE parser or numerical oracle."""
from transport_binding import require
from transport_limits import CASE_IDS

NAMES = (
    "P01_min_scales_zero_root", "P02_exact_linear_reward_root", "P03_four_atoms_exact_error",
    "P04_subnormal_positive_error", "P05_rare_count_linear_root", "P06_sqrt5_synthetic_nonzero_error",
    "P07_small_log_threshold", "P08_large_log_first_word", "P09_large_log_bound_endpoint",
    "P10_joint_sqrt_log", "R01_wrong_problem_type", "R02_mutable_atoms", "R03_empty_atoms",
    "R04_five_atoms", "R05_boolean_count", "R06_u32_count_overflow", "R07_zero_total",
    "R08_total_above_cap", "R09_boolean_word", "R10_u64_word_overflow", "R11_infinite_rho",
    "R12_nan_point", "R13_negative_beta", "R14_zero_delta", "R15_bound_above_four",
    "R16_equal_rho_lambda", "R17_beta_M_above_one", "R18_capacity_equality",
    "R19_zero_count_outside_box", "R20_positive_point", "R21_first_over_operation_limit",
    "R22_preexpired_deadline")
CODES = ("PROBLEM_TYPE", "ATOMS_SHAPE", "ATOMS_SHAPE", "ATOMS_SHAPE", "COUNT_WORD",
    "COUNT_WORD", "COUNT_TOTAL", "COUNT_TOTAL", "F64_WORD", "F64_WORD", "F64_NONFINITE",
    "F64_NONFINITE", "PROFILE_NONNEGATIVE", "DELTA_DOMAIN", "BOUND_DOMAIN", "RHO_LAMBDA",
    "BETA_BOUND", "REAL_RANGE_CAPACITY", "CONTINUATION_DOMAIN", "CANDIDATE_DOMAIN",
    "OPERATION_LIMIT", "DEADLINE")
KINDS = {"absolute", "add", "admission", "binade", "compare", "count_sum", "divide",
    "f64_bisect_index", "finish", "integer_sqrt96", "multiply", "negate", "rational",
    "series_add", "series_gap", "series_multiply", "series_quotient",
    "wire_finish", "wire_input", "wire_rational"}


def integer(value, lower=0, upper=(1 << 63) - 1):
    require(type(value) is int and lower <= value <= upper, "BOUNDED_METADATA_INTEGER")
    return value


def equal_pin(value, actual):
    require({k: value[k] for k in ("bytes", "sha256")} == actual, "ORIGINAL_METADATA_PIN")


def work_check(work, cid, entered, positive):
    require(set(work) == {"attempts", "completed", "operation_limit", "deadline_ns",
                         "elapsed_ns", "expired", "by_kind"}, "WORK_KEYS")
    for key in ("attempts", "completed", "operation_limit", "deadline_ns", "elapsed_ns"):
        integer(work[key])
    require(work["operation_limit"] == entered["keywords"]["operation_limit"]
            and work["deadline_ns"] == entered["keywords"]["deadline_ns"]
            and type(work["expired"]) is bool and work["expired"] == (cid == "R22"), "WORK_BINDING")
    kinds, labels, total = work["by_kind"], [], 0
    require(type(kinds) is list and len(kinds) <= len(KINDS), "WORK_KIND_LIST")
    for pair in kinds:
        require(type(pair) is list and len(pair) == 2 and pair[0] in KINDS, "WORK_KIND_ROW")
        labels.append(pair[0])
        total += integer(pair[1], 1, 4097)
    require(labels == sorted(set(labels)) and total == work["attempts"], "WORK_KIND_SUM")
    if positive:
        require(1 <= work["attempts"] == work["completed"] <= 1643, "POSITIVE_WORK")
        for label, count in (("finish", 1), ("wire_input", 1), ("wire_rational", 20), ("wire_finish", 1)):
            require(dict(kinds).get(label) == count, "WIRE_WORK")
        require(dict(kinds).get("integer_sqrt96", 0) == int(cid in ("P06", "P10"))
                and dict(kinds).get("binade", 0) == int(cid in ("P08", "P09", "P10")), "BRANCH_WORK")
    else:
        require(1 <= work["attempts"] <= 4097 and work["completed"] == work["attempts"] - 1,
                "REFUSAL_WORK")
        if cid in ("R21", "R22"):
            require((work["attempts"], work["completed"]) ==
                    ((2, 1) if cid == "R21" else (1, 0)), "SPECIAL_REFUSAL_WORK")
    return total


def check_cases(view, seal, report, input_seal):
    require(len(report["cases"]) == len(input_seal["cases"]) == 32, "THIRTY_TWO_CASE_RECORDS")
    total, previous_checks, previous_time = 0, 0, 0
    output = []
    for index, cid in enumerate(CASE_IDS):
        base = "cases/" + cid + "/"
        saved, entered, record = [view.json(base + name, 16384)
                                  for name in ("INPUT.json", "ENTER.json", "CASE.json")]
        observed = report["cases"][index]
        initial = input_seal["cases"][index]
        positive = index < 10
        code = None if positive else CODES[index - 10]
        status = "RETURNED" if positive else "EXPECTED_REFUSAL"
        require(saved["schema"] == "hepta.f64-residual-qualification.input.v1"
                and saved["case_name"] == NAMES[index] and saved["expected_error"] == code,
                "FIXED_INPUT_RECORD")
        require(initial["case_id"] == cid and initial["name"] == NAMES[index]
                and initial["input"]["path"] == base + "INPUT.json", "PRECALL_INPUT_BINDING")
        inp = view.identity(base + "INPUT.json")
        equal_pin(initial["input"], inp)
        require(record["case_id"] == entered["case_id"] == observed["case_id"] == cid
                and record["name"] == entered["name"] == NAMES[index]
                and integer(record["call_ordinal"], 1, 32) == entered["call_ordinal"] == index + 1
                and record["input_before"] == record["input_after"] == entered["input"] == inp
                and observed["source_input"] == inp and record["input_unchanged"] is True,
                "CASE_SOURCE_IDENTITY")
        require(record["expected_error"] == entered["expected_error"] == code
                and record["keywords"] == entered["keywords"]
                and record["status"] == observed["status"] == status, "CASE_STATUS_CONTRACT")
        keywords = entered["keywords"]
        require(set(keywords) == {"deadline_ns", "operation_limit"}
                and integer(keywords["operation_limit"], 1, 4096) == (1 if cid == "R21" else 4096),
                "CASE_OPERATION_CAP")
        now = integer(entered["monotonic_ns"], 1)
        require(previous_time <= now <= seal["monotonic_ns"], "CASE_SEAL_TIME_ORDER")
        previous_time = now
        deadline = integer(keywords["deadline_ns"])
        require(deadline == 0 if cid == "R22" else 0 < deadline - now <= 5000000000,
                "CASE_FIVE_SECOND_DEADLINE")
        integer(record["caller_elapsed_ns_excludes_retention"])
        checked = integer(observed["checks_through_this_case"], 1, 40000)
        require(checked > previous_checks, "READER_CASE_PROGRESS")
        previous_checks = checked
        if positive:
            value = record["returned"]
            require(value["result"]["path"] == base + "RESULT.mne"
                    and value["source_words"]["path"] == base + "SOURCE.mni", "RETURN_FILE_PATH")
            equal_pin(value["result"], view.identity(base + "RESULT.mne"))
            equal_pin(value["source_words"], view.identity(base + "SOURCE.mni"))
            require(view.identity(base + "RESULT.mne")["bytes"] <= 2621773
                    and view.identity(base + "SOURCE.mni")["bytes"] <= 118, "MATHEMATICAL_WIRE_CAP")
            require(value["object_fields_equal_original_wire"] is True
                    and value["object_fields_sha256"] == value["result"]["sha256"]
                    and value["scope"] == "EXACT_REAL_PROBLEM_OF_SUPPLIED_F64_WORDS"
                    and value["execution_authority"] == "DENY_ALL"
                    and value["unknown"] == dict.fromkeys(("native_origin", "physical_cost",
                                         "model_error", "probability_projection_error")), "RETURN_SCOPE")
            require(observed["anchor"] == ("coarse_sign_scale_only" if cid == "P10"
                                           else "exact_or_polynomial_manual")
                    and observed["high_precision_transcendental_oracle"] is False
                    and observed["native_output_claim"] is False, "MANUAL_ANCHOR_SCOPE")
            work = value["work"]
        else:
            error = view.json(base + "ERROR.json", 16384)
            require(record["error"]["path"] == base + "ERROR.json", "ERROR_FILE_PATH")
            equal_pin(record["error"], view.identity(base + "ERROR.json"))
            require(error["case_id"] == cid and error["expected_refusal"] is True
                    and error["code"] == observed["code"] == code
                    and error["exact_type"] == ("ResidualDeadline" if cid == "R22" else "ResidualError")
                    and error["work"] == record["work"], "ORIGINAL_REFUSAL")
            trace = error["trace"]
            require(trace["module"] == "f64_moment_residual_v1.arithmetic"
                    and trace["type"] == error["exact_type"] and trace["traceback_truncated"] is False
                    and type(trace["frames"]) is list and 0 < len(trace["frames"]) <= 32
                    and error["arbitrary_message_not_formatted"] is True
                    and error["full_exception_object_retained_in_process"] is True, "ORIGINAL_ERROR_TRACE")
            work = error["work"]
        total += work_check(work, cid, entered, positive)
        output.append({"case_id": cid, "status": status, "attempts": work["attempts"]})
    require(total <= 131104, "ALL_CANDIDATE_ATTEMPTS")
    return {"cases": output, "candidate_attempts": total, "last_reader_check": previous_checks}
