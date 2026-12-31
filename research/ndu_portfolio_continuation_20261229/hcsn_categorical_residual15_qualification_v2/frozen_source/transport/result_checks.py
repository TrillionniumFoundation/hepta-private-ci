"""Read-only literal-writer closure. Never imports NumPy or deserializes arrays."""
import json
import math
from pathlib import Path
from actions_io import bounded_read, identity, inventory
from route_support import require

POSITIVES = ("zero_features_baseline", "binary_unique_optimum",
             "redundant_features", "one_update_budget")
REFUSALS = (
    ("retention_failure", "AFTER_WRITE_BEFORE_ADOPTION"),
    ("partial_deadline", "BETWEEN_BLOCKS"),
    ("float32", "FINITE_F64_MATRIX"),
    ("nan", "NONFINITE_DATA"),
    ("label_range", "LABEL_RANGE"),
    ("label_dtype", "LABEL_SHAPE"),
    ("row_mismatch", "DATA_SHAPE"),
    ("zero_regularization", "POSITIVE_REGULARIZATION"),
    ("boolean_regularization", "POSITIVE_REGULARIZATION"),
    ("too_many_steps", "FINITE_STEPS"),
    ("inference_underflow", "PROBABILITY_UNDERFLOW_OR_NONFINITE"))


def obj(path):
    return json.loads(bounded_read(path))


def finite(value):
    return type(value) in (int, float) and math.isfinite(value)


def validate(root, run):
    root = Path(root)
    q = obj(root / "QUALIFICATION.json")
    names = list(POSITIVES) + [r[0] for r in REFUSALS]
    require(q["schema"] == "hcsn.residual-head-finite-qualification.v1"
            and q["passed"] is True and q["positive_fits"] == 4
            and q["expected_refusals"] == 11, "QUALIFICATION_COUNTS")
    require([r["name"] for r in q["cases"]] == names, "LITERAL_CASE_ORDER")
    require(q["numpy"] == run["environment"]["numpy_version"]
            and q["python"] == run["environment"]["python_version"], "ACTUAL_VERSIONS")
    require(finite(q["elapsed_seconds"]) and 0 <= q["elapsed_seconds"] < 60,
            "ORIGINAL_SCIENCE_DEADLINE")
    for key in ("natural_data_evaluations", "hcsn_forward_calls",
                "feature_producer_gradient_calls"):
        require(q[key] == 0, "ZERO_EXTRA_WORK")
    require(q["strict_real_error_bound"] is None
            and q["natural_calibration_proved"] is False
            and q["performance_advantage_claimed"] is False, "ORIGINAL_NULL_SCOPE")
    secondary = obj(root / "SECONDARY_ERRORS.json")
    require(secondary["errors"] == [] and secondary["secondary_recording_failed"] is False
            and secondary["primary_already_observed"] is False, "NO_HIDDEN_ERRORS")
    expected = {"QUALIFICATION.json", "SECONDARY_ERRORS.json"}
    rows = []
    codes = dict(REFUSALS)
    for summary in q["cases"]:
        name = summary["name"]
        case = root / name
        result_pin = identity(case / "RESULT.json")
        require(result_pin == summary["result"], "CASE_RESULT_PIN")
        result = obj(case / "RESULT.json")
        require(summary["passed"] is True and result["outcome"]["passed"] is True
                and result["preceding_cleanup_complete"] is True, "CASE_PASSED")
        require(result["work"] == summary["work"], "WORK_SAME_OBJECT_VALUE")
        require(result["work"]["dense_call_failed_partial_work_unknown"] is False,
                "NO_UNKNOWN_DENSE_FAILURE")
        require(all(type(v) is int and v >= 0 for k, v in result["work"].items()
                    if k != "dense_call_failed_partial_work_unknown"),
                "NONNEGATIVE_INTEGER_WORK")
        event_raw = bounded_read(case / "events.jsonl")
        require(identity(case / "events.jsonl") == result["event_file"], "EVENT_PIN")
        lines = event_raw.splitlines()
        require(not event_raw or event_raw.endswith(b"\n"), "EVENT_FINAL_LF")
        require(len(lines) == result["events"] <= 2048
                and all(len(line) + 1 <= 16384 for line in lines), "EVENT_COUNT")
        events = [json.loads(line) for line in lines]
        require(all(type(e) is dict and type(e.get("event")) is str for e in events),
                "EVENT_OBJECTS")
        expected.update((name + "/RESULT.json", name + "/events.jsonl"))
        weights = result["weights"]
        require(len(weights) <= 129, "WEIGHT_BOUND")
        for index, row in enumerate(weights):
            relative = "weights/step_{:03d}.npy".format(index)
            require(row["step"] == index and row["path"] == relative, "CONTIGUOUS_WEIGHTS")
            require(identity(case / relative) == {
                "bytes": row["bytes"], "sha256": row["sha256"]}, "RETAINED_WEIGHT_PIN")
            expected.add(name + "/" + relative)
        if name in POSITIVES:
            fit = result["outcome"]["fit"]
            require(fit["accepted_updates"] == summary["accepted_updates"]
                    and len(weights) == fit["accepted_updates"] + 1, "ACCEPTED_WEIGHT_COUNT")
            require(sum(e["event"] == "update_saved" for e in events)
                    == fit["accepted_updates"], "SAVED_EVENT_COUNT")
            completed = [e for e in events if e["event"] == "completed"]
            require(len(completed) == 1 and fit["work"] == completed[0]["work"],
                    "FIT_WORK_BEFORE_INFERENCE")
            inferred = dict(fit["work"])
            for key in ("score_blocks_attempted", "score_blocks_completed"):
                inferred[key] += 1
            for key in ("dense_mac_reserved", "dense_mac_completed"):
                inferred[key] += 8 if name == "redundant_features" else 4
            require(inferred == result["work"], "SEPARATE_INFERENCE_WORK")
            require(finite(fit["objective"]) and finite(fit["baseline_objective"])
                    and fit["objective"] <= fit["baseline_objective"], "OBSERVED_DESCENT")
            require(fit["strict_real_optimality_gap"] is None
                    and fit["calibration_error_bound"] is None
                    and fit["feature_producer_gradient_calls"] == 0, "FIT_NULL_SCOPE")
            if name == "zero_features_baseline":
                require(fit["accepted_updates"] == 0, "BASELINE_ZERO_UPDATES")
            if name == "one_update_budget":
                require(fit["accepted_updates"] == 1 and fit["stop_reason"] == "ITERATION_BUDGET",
                        "ONE_UPDATE")
        else:
            require(summary["expected_refusal"] == codes[name]
                    and result["outcome"]["expected_refusal"] == codes[name], "EXACT_REFUSAL")
        if name in ("binary_unique_optimum", "redundant_features"):
            reference = obj(case / "SCALAR_REFERENCE.json")
            require(reference["decimal_precision"] == 80 and reference["bisections"] == 128
                    and reference["strict_real_error_bound"] is None, "REFERENCE_SCOPE")
            expected.add(name + "/SCALAR_REFERENCE.json")
        rows.append({"name": name, "result": result_pin,
                     "events": len(events), "retained_weights": len(weights)})
    observed, total = inventory(root)
    require({r["path"] for r in observed} == expected
            and len(observed) == len(expected) <= 299, "LITERAL_WRITER_CLOSURE")
    allowed_dirs = set(names) | {name + "/weights" for name in names}
    require({p.relative_to(root).as_posix() for p in root.rglob("*") if p.is_dir()}
            == allowed_dirs, "LITERAL_DIRECTORIES")
    return {"passed": True, "positive_fits": 4, "expected_refusals": 11,
            "fit_entries_from_fixed_branch_manifest": 14,
            "probability_entries_from_fixed_branch_manifest": 5,
            "science_files": len(observed), "science_bytes": total,
            "case_results": rows, "qualification": identity(root / "QUALIFICATION.json"),
            "array_deserializations": 0, "new_candidate_or_reference_calls": 0,
            "strict_real_error_bound": None, "natural_calibration_proved": False}
