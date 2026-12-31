"""Read sealed bridge originals; no candidate, fixture or reference evaluation."""
from actions_io import bounded_read, exact_path, identity, inventory, raw_json
from route_support import BASE, SCIENCE_BYTES, json_file, require


def validate(root, run):
    contract_path = BASE / "SCIENCE_WRITER_CONTRACT_V1.json"
    require(identity(contract_path) == run["writer_contract"], "WRITER_CONTRACT_IDENTITY")
    contract = json_file(contract_path)
    ids, expected_errors = contract["case_ids"], contract["expected_errors"]
    rows, total = inventory(root)
    by_name = {row["path"]: row for row in rows}
    names = [row["path"] for row in rows]
    require(len(rows) <= 64 and total <= SCIENCE_BYTES, "SCIENCE_CAPACITY")
    require(set(names) <= set(contract["allowed_names"]), "EXACT_WRITER_NAME_DOMAIN")
    require("FAILED.json" not in names and set(names) == set(contract["normal_names"])
            and len(rows) == 44, "COMPLETE_44_ORIGINALS")

    def read(name):
        raw = bounded_read(exact_path(root, name))
        obj = json_file(exact_path(root, name))
        require(raw_json(obj) == raw, "CANONICAL_ORIGINAL_JSON")
        return obj

    def linked(row):
        require(type(row) is dict and set(row) == {"path", "bytes", "sha256"}
                and by_name.get(row["path"]) == row, "EXACT_ORIGINAL_LINK")

    fixed = read("FIXED_INPUTS.json")
    require(type(fixed) is list and len(fixed) == 20
            and [case["case_id"] for case in fixed] == ids, "FIXED_INPUT_ORDER")
    summary, terminal = read("SUMMARY.json"), read("TERMINAL.json")
    require(summary["schema"] == "categorical256-bridge20-qualification.v1"
            and summary["finite_checks_passed"] is True, "SUMMARY_GATE")
    require(summary["candidate_calls"] == 20 and summary["independent_exact_rows"] == 8
            and summary["positive_cases"] == 8 and summary["expected_refusals"] == 12,
            "FIXED_CALL_COUNTS")
    require(summary["failures"] == [] and summary["first_error"] is None,
            "NO_SCIENTIFIC_PRIMARY")
    require(summary["p256_or_inverse_calls"] == summary["neural_fit_calls"]
            == summary["neural_probability_calls"] == summary["natural_samples"] == 0
            and summary["calibration_error_bound"] is None
            and summary["execution_permission"] == "DENY_ALL", "SCIENTIFIC_SCOPE")
    require(summary["hard_deadline_requires_outer_supervisor"] is True
            and type(summary["elapsed_ns"]) is int and 0 <= summary["elapsed_ns"] < 15000000000
            and type(summary["deadline_ns"]) is int and summary["deadline_ns"] > 0,
            "SCIENTIFIC_CLOCK_PREFIX")
    require(summary["artifact_capacity"] == {
        "file_bytes": 524288, "total_bytes": 4194304, "files": 64}, "WRITER_CAPACITY")
    require(terminal["phase_complete"] is True and terminal["finite_checks_passed"] is True
            and type(terminal["exit_code"]) is int and terminal["exit_code"] == 0
            and 0 <= terminal["elapsed_ns"] < 15000000000, "TERMINAL_PREFIX_GATE")
    seal = read("CANDIDATE_ORIGINALS_SEAL.json")
    require(seal["candidate_calls"] == 20 and seal["reference_loaded"] is False
            and seal["p256_or_inverse_calls"] == seal["neural_fit_calls"]
            == seal["neural_probability_calls"] == 0, "CANDIDATE_BEFORE_REFERENCE_SEAL")
    case_names = [name + ".json" for name in ids]
    diagnostic_names = ["CHECK_" + name + ".json" for name in ids]
    require(seal["originals"] == [by_name[name] for name in case_names],
            "TWENTY_ORIGINALS_SEALED_IN_SOURCE_ORDER")
    linked(summary["original_seal"])
    require(summary["original_seal"]["path"] == "CANDIDATE_ORIGINALS_SEAL.json"
            and summary["diagnostics"] == [by_name[name] for name in diagnostic_names],
            "SUMMARY_ORIGINAL_LINKS")
    saved_names = (["FIXED_INPUTS.json"] + case_names + ["CANDIDATE_ORIGINALS_SEAL.json"]
                   + diagnostic_names + ["SUMMARY.json"])
    require(terminal["original_files"] == [by_name[name] for name in saved_names]
            and len(terminal["original_files"]) == 43, "ALL_PRETERMINAL_ORIGINALS")
    positive, refusal = [], []
    positive_check_names = [
        "returned_without_error", "exact_reference_counts", "complete_ordered_source",
        "normalization_sum", "denominator_and_floor", "declared_alpha_floor",
        "declared_output_identity", "exact_inf_error", "exact_l1_error",
        "fixed_iteration_counts", "checkpoints_and_remainder", "bounded_integer_operations",
        "completed_data_only", "declared_comparison_bounds"]
    for index, name in enumerate(ids):
        original, check = read(case_names[index]), read(diagnostic_names[index])
        inp = fixed[index]
        require(original["case_id"] == check["case_id"] == inp["case_id"] == name
                and original["input"] == inp and inp["expected_error"] == expected_errors[index],
                "CASE_ID_AND_FIXED_INPUT_LINK")
        require(check["error"] is None and check["passed"] is True
                and type(check["checks"]) is list and check["checks"]
                and all(type(c) is dict and c["passed"] is True for c in check["checks"]),
                "INDEPENDENT_DIAGNOSTICS_PASS")
        work = original["work"]
        if index < 8:
            result = original["result"]
            require(original["error"] is None and type(result) is dict, "POSITIVE_RETURN")
            expected_names = positive_check_names + (
                ["lower_label_tie_rule"] if name == "P06_seven_tied_remainders" else [])
            require([c["name"] for c in check["checks"]] == expected_names,
                    "ALL_INDEPENDENT_POSITIVE_CHECKS")
            counts = result["counts"]
            require(type(counts) is list and len(counts) == 256
                    and all(type(n) is int and n >= 4096 for n in counts)
                    and sum(counts) == result["denominator"] == 16777216
                    and counts == check["exact_expected_counts"], "REFERENCE_COUNTS_MATCH")
            require(result["source_binary64_words"] == inp["words"]
                    and result["exact_source_sum"] == check["exact_source_sum"]
                    and result["uniform_alpha"] == ["1", "16"]
                    and result["probability_floor"] == ["1", "4096"],
                    "COMPLETE_SOURCE_AXIS_AND_MIXTURE")
            require(result["schema"] == "categorical256-probability-bridge.v1"
                    and result["label_axis"] == "byte-index-0-through-255"
                    and result["error_comparison"] ==
                        "exactly normalized and uniform-mixed source words"
                    and result["remainder_tie_rule"] ==
                        "descending exact remainder; lower label index first", "OUTPUT_IDENTITY")
            require(result["probability_error_inf_bound"] == ["1", "16777216"]
                    and result["probability_error_l1_bound"] == ["1", "65536"]
                    and result["mixture_log_error_bound"] == ["1", "4096"],
                    "FIXED_DECLARED_BOUNDS")
            require(result["natural_calibration_error_bound"] is None
                    and result["model_real_arithmetic_error_bound"] is None
                    and result["owner_execution_permission"] == "DENY_ALL",
                    "NO_NATURAL_OR_OWNER_AUTHORITY")
            require(result["work"] == work and work["arithmetic_complete"] is True
                    and work["words_validated"] == work["exact_divisions"] == 256
                    and work["sort_passes"] == 8 and work["sort_assignments"] == 2048
                    and type(work["sort_comparisons"]) is int
                    and 0 <= work["sort_comparisons"] <= 1793
                    and type(work["maximum_integer_bits"]) is int
                    and 0 <= work["maximum_integer_bits"] <= 1100, "FIXED_WORK_BOUNDS")
            require(work["checkpoint_entries"] == original["callback_entries"] == 289
                    and work["increments"] == result["remainder_increments"]
                    and 0 <= work["increments"] < 256, "CHECKPOINT_AND_REMAINDER_COUNTS")
            require(check["reference_method"] ==
                    "struct binary64 as_integer_ratio; Fraction; library stable sort"
                    and check["natural_samples"] == check["candidate_calls_added"] == 0,
                    "INDEPENDENT_REFERENCE_SCOPE")
            positive.append({"case_id": name, "work": work,
                "exact_inf_error": check["exact_inf_error"], "exact_l1_error": check["exact_l1_error"]})
        else:
            require(original["result"] is None and type(original["error"]) is dict
                    and original["error"]["type"] == expected_errors[index], "EXACT_REFUSAL")
            extra = {"R09_nonempty_work": "existing_work_unchanged",
                     "R10_first_checkpoint": "no_word_before_first_checkpoint",
                     "R11_final_checkpoint": "complete_arithmetic_but_no_handoff"}
            checks = ["exact_error_type", "no_returned_result"]
            if name in extra:
                checks.append(extra[name])
            require([c["name"] for c in check["checks"]] == checks,
                    "ALL_INDEPENDENT_REFUSAL_CHECKS")
            if name == "R09_nonempty_work":
                require(work == {"preexisting": 1}, "CALLER_WORK_UNCHANGED")
            if name == "R10_first_checkpoint":
                require(original["callback_entries"] == 1 and work["words_validated"] == 0,
                        "REFUSAL_BEFORE_FIRST_WORD")
            if name == "R11_final_checkpoint":
                require(original["callback_entries"] == work["checkpoint_entries"] == 289
                        and work["arithmetic_complete"] is True
                        and work["words_validated"] == work["exact_divisions"] == 256
                        and work["sort_assignments"] == 2048, "FINAL_CHECKPOINT_WITHOUT_HANDOFF")
            refusal.append({"case_id": name, "error_type": original["error"]["type"],
                            "callback_entries": original["callback_entries"], "work": work})
    return {"schema": "hepta.bridge20.original-result-readback.v1", "passed": True,
            "files": len(rows), "bytes": total, "candidate_calls": 20,
            "positive_returns": 8, "expected_refusals": 12, "independent_exact_rows": 8,
            "positive_cases": positive, "refusals": refusal,
            "source_order_and_original_links_exact": True,
            "candidate_or_fixture_or_reference_calls_by_reader": 0,
            "natural_calibration_error_bound": None, "authority": "DENY_ALL",
            "outer_zero_exit_and_complete_delivery_required": True}
