"""Finite synthetic qualification; no natural data, model load or HCSN training."""
import argparse
from dataclasses import replace
import json
import math
import os
from pathlib import Path
import sys
import time
import traceback

BEGAN = time.monotonic()
DEADLINE = BEGAN + 60

import numpy as np
from convex_residual_head import FitConfig, ReadoutError, empty_work, fit, probabilities
from qualification_support import (Ledger, require, scalar_reference,
    scalar_objective_and_gradient, serial_result, successful_observations, write_json,
    secondary_report, keep_first, note_secondary, raise_first)


class InjectedSaveFailure(OSError):
    pass


class InjectedDeadline(TimeoutError):
    pass


def checkpoint():
    if time.monotonic() >= DEADLINE:
        raise TimeoutError("QUALIFICATION_SIXTY_SECONDS")


def preserve_case_failure(ledger, work, error):
    primary = (error, error.__traceback__)
    if not ledger.finalized:
        try:
            ledger.close(work, {"passed": False, "type": type(error).__name__,
                                "message": str(error)[:512]})
        except BaseException as secondary:
            note_secondary("case_failure_retention:" + ledger.directory.name, secondary)
    raise_first(primary)


def positive(root, name, features, base, labels, config):
    ledger = Ledger(root, name, checkpoint)
    work = empty_work()
    try:
        result = fit(features, base, labels, config=config, record=ledger.record,
                     retain_weights=ledger.retain, checkpoint=checkpoint, work=work)
        successful_observations(result, ledger)
        scores_before = work["score_blocks_completed"]
        prediction = probabilities(features, base, result["weights"],
                                    work=work, checkpoint=checkpoint)
        require(work["score_blocks_completed"] == scores_before + 1,
                "INFERENCE_CHARGED")
        require(float(np.max(np.abs(prediction.sum(axis=1) - 1))) <= 1e-14,
                "PREDICTION_MASS")
        require(not prediction.flags.writeable and not result["weights"].flags.writeable,
                "RETURNED_ARRAYS_READ_ONLY")
        require(work["dense_mac_reserved"] == work["dense_mac_completed"],
                "COMPLETED_DENSE_WORK")
        if name == "zero_features_baseline":
            require(result["accepted_updates"] == 0
                    and np.array_equal(result["weights"], np.zeros((2, 1))),
                    "ZERO_FEATURE_OPTIMUM")
            require(float(np.max(np.abs(prediction - np.array([[.8, .2], [.8, .2]]))))
                    <= 1e-15, "OFFSET_BASELINE_PRESERVED")
        else:
            columns = features.shape[1]
            weights = result["weights"]
            a = float(weights[0].sum())
            expected_value, squared = scalar_objective_and_gradient(
                a, config.regularization, columns)
            require(abs(result["objective"] - expected_value) <= 2e-13,
                    "INDEPENDENT_SCALAR_OBJECTIVE")
            require(abs(result["gradient_gap_diagnostic"]
                        - squared / (2 * config.regularization)) <= 2e-13,
                    "SAME_RETURNED_POINT_GRADIENT")
            require(float(np.max(np.abs(weights[0] + weights[1]))) <= 1e-14,
                    "CLASS_GAUGE")
            require(float(np.max(np.abs(weights[0] - a / columns))) <= 1e-14,
                    "REDUNDANT_FEATURE_SYMMETRY")
            if name == "one_update_budget":
                require(result["accepted_updates"] == 1
                        and result["stop_reason"] == "ITERATION_BUDGET"
                        and result["work"]["gradient_completions"] == 2,
                        "FINITE_BUDGET_FINAL_GRADIENT")
            else:
                reference = scalar_reference(config.regularization / columns)
                write_json(ledger.directory / "SCALAR_REFERENCE.json", reference)
                require(abs(a - reference["midpoint_float"]) <= 1e-7,
                        "INDEPENDENT_OPTIMUM_REFERENCE")
        pin = ledger.close(work, {"passed": True, "fit": serial_result(result)})
        return {"name": name, "passed": True, "result": pin,
                "accepted_updates": result["accepted_updates"], "work": dict(work)}
    except BaseException as error:
        preserve_case_failure(ledger, work, error)


def refusal(root, name, features, base, labels, config, expected_code,
            *, special=None):
    ledger = Ledger(root, name, checkpoint)
    work = empty_work()
    expected_type = ReadoutError
    if special == "save":
        expected_type = InjectedSaveFailure
    if special == "deadline":
        expected_type = InjectedDeadline

    def retain(step, weights):
        ledger.retain(step, weights)
        if special == "save" and step == 1:
            raise InjectedSaveFailure("AFTER_WRITE_BEFORE_ADOPTION")

    def checked():
        checkpoint()
        if special == "deadline" and work["score_blocks_completed"] >= 1:
            raise InjectedDeadline("BETWEEN_BLOCKS")

    try:
        try:
            if special == "underflow":
                probabilities(features, base, np.zeros((2, 1), dtype=np.float64),
                              work=work, checkpoint=checkpoint)
            else:
                fit(features, base, labels, config=config, record=ledger.record,
                    retain_weights=retain, checkpoint=checked, work=work)
        except expected_type as error:
            require(str(error) == expected_code, "EXACT_EXPECTED_REFUSAL")
            if special == "save":
                require(len(ledger.saved) == 2
                        and not any(e["event"] in ("update_saved", "completed")
                                    for e in ledger.events), "FAILED_SAVE_NOT_ADOPTED")
                require(any(e["event"] == "trial" and e["descent_passed"]
                            for e in ledger.events), "DESCENT_SEPARATE_FROM_ADOPTION")
            if special == "deadline":
                require(work["objective_attempts"] == 1
                        and work["objective_completions"] == 0
                        and work["dense_mac_completed"] > 0,
                        "PARTIAL_FAILED_WORK_PRESERVED")
            if special == "underflow":
                require(work["score_blocks_completed"] == 1,
                        "FAILED_INFERENCE_CHARGED")
            pin = ledger.close(work, {"passed": True, "expected_refusal": expected_code,
                                      "type": type(error).__name__})
            return {"name": name, "passed": True, "expected_refusal": expected_code,
                    "result": pin, "work": dict(work)}
        raise AssertionError("EXPECTED_FAILURE_DID_NOT_OCCUR")
    except BaseException as error:
        preserve_case_failure(ledger, work, error)


def run(root):
    x = np.array([[1.], [-1.]], dtype=np.float64)
    base = np.zeros((2, 2), dtype=np.float64)
    labels = np.array([0, 1], dtype=np.int64)
    config = FitConfig(regularization=.1, gradient_stop=1e-10)
    results = []
    results.append(positive(root, "zero_features_baseline", np.zeros_like(x),
                            np.array([[math.log(4), 0.], [math.log(4), 0.]]), labels, config))
    results.append(positive(root, "binary_unique_optimum", x, base, labels, config))
    results.append(positive(root, "redundant_features", np.repeat(x, 2, axis=1),
                            base, labels, config))
    results.append(positive(root, "one_update_budget", x, base, labels,
                            replace(config, steps=1, gradient_stop=0)))
    results.append(refusal(root, "retention_failure", x, base, labels, config,
                           "AFTER_WRITE_BEFORE_ADOPTION", special="save"))
    results.append(refusal(root, "partial_deadline", x, base, labels,
                           replace(config, block_rows=1), "BETWEEN_BLOCKS", special="deadline"))
    cases = [
        ("float32", x.astype(np.float32), base, labels, config, "FINITE_F64_MATRIX"),
        ("nan", np.array([[np.nan], [-1.]]), base, labels, config, "NONFINITE_DATA"),
        ("label_range", x, base, np.array([0, 2], dtype=np.int64), config, "LABEL_RANGE"),
        ("label_dtype", x, base, labels.astype(np.int32), config, "LABEL_SHAPE"),
        ("row_mismatch", x, base[:1], labels, config, "DATA_SHAPE"),
        ("zero_regularization", x, base, labels, replace(config, regularization=0),
         "POSITIVE_REGULARIZATION"),
        ("boolean_regularization", x, base, labels, replace(config, regularization=True),
         "POSITIVE_REGULARIZATION"),
        ("too_many_steps", x, base, labels, replace(config, steps=129), "FINITE_STEPS"),
    ]
    for name, features, offsets, target, configuration, code in cases:
        results.append(refusal(root, name, features, offsets, target, configuration, code))
    results.append(refusal(root, "inference_underflow", x,
                           np.array([[1e4, -1e4], [1e4, -1e4]]), labels, config,
                           "PROBABILITY_UNDERFLOW_OR_NONFINITE", special="underflow"))
    require(len(results) == 15 and all(r["passed"] for r in results), "FIXED_FIFTEEN_CASES")
    checkpoint()
    return {"schema": "hcsn.residual-head-finite-qualification.v1", "passed": True,
            "positive_fits": 4, "expected_refusals": 11, "cases": results,
            "numpy": np.__version__, "python": sys.version,
            "elapsed_seconds": time.monotonic() - BEGAN,
            "natural_data_evaluations": 0, "hcsn_forward_calls": 0,
            "feature_producer_gradient_calls": 0, "strict_real_error_bound": None,
            "natural_calibration_proved": False, "performance_advantage_claimed": False}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    root = Path(args.output)
    os.umask(0o077)
    root.mkdir(mode=0o700, parents=False, exist_ok=False)
    primary = None
    try:
        result = run(root)
        pin = write_json(root / "QUALIFICATION.json", result)
        checkpoint()
        print(json.dumps({"passed": True, "qualification": pin}, sort_keys=True), flush=True)
        checkpoint()
    except BaseException as error:
        primary = (error, error.__traceback__)
    try:
        write_json(root / "SECONDARY_ERRORS.json", {
            "scope": "errors observed through the pre-final-deadline journal write",
            **secondary_report(),
            "primary_already_observed": primary is not None})
    except BaseException as error:
        primary = keep_first(primary, "secondary_journal_write", error)
    try:
        checkpoint()
    except BaseException as error:
        primary = keep_first(primary, "final_deadline", error)
    if primary is not None:
        error, original_traceback = primary
        try:
            failure = {"passed": False, "type": type(error).__name__,
                       "message": str(error)[:512],
                       "traceback": "".join(traceback.format_exception(
                           type(error), error, original_traceback))[-16384:],
                       "secondary_errors": secondary_report(),
                       "elapsed_seconds": time.monotonic() - BEGAN}
            write_json(root / "FAILED.json", failure)
        except BaseException as secondary:
            note_secondary("failed_report_retention", secondary)
        try:
            error.add_note("Secondary qualification errors: " +
                           json.dumps(secondary_report(), sort_keys=True, allow_nan=False))
        except BaseException:
            pass
        raise_first(primary)


if __name__ == "__main__":
    main()
