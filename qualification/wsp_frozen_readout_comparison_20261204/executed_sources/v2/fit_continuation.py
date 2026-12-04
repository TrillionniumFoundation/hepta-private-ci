"""Uniform parameter continuation of all 207 existing CE candidates."""
import time
START = time.perf_counter()
CPU_START = time.process_time()
import sys
import io
import json
from pathlib import Path
import readout_common as common
from readout_common import (K, checked_json, coordinate_ce, coordinate_equivalence, deadline,
    load_plan, metrics, normalized_error, raw_ce, read_array, sha, synthetic_gradient_check,
    write_json, write_new)
import numpy as np
import scipy
from scipy.optimize import minimize

ROOT = Path(sys.argv[1])
PLAN_SHA = sys.argv[2]
plan = load_plan(ROOT, PLAN_SHA)
COUNTS = {"candidates_attempted": 0, "additional_optimizer_iterations": 0,
          "additional_optimizer_reported_function_evaluations": 0, "objective_closure_calls": 0,
          "callback_extra_evaluations": 0, "recorded_accepted_iterations": 0,
          "fallback_to_v1": 0, "train_affine_applications": 0, "validation_affine_applications": 0,
          "encoder_calls": 0, "encoder_backward": 0}
TIMES = {"ce_continuation_and_checks": 0.0, "metric_and_selection": 0.0,
         "input_verification_io": 0.0, "serialization": 0.0}


def check_time():
    deadline(START, plan["fit_wall_cap_seconds"])


def load(desc):
    begin = time.perf_counter()
    value = read_array(desc)
    TIMES["input_verification_io"] += time.perf_counter() - begin
    return value


def publish(path, value, binary=False):
    begin = time.perf_counter()
    pin = write_new(path, value) if binary else write_json(path, value)
    TIMES["serialization"] += time.perf_counter() - begin
    return pin


def run():
    synthetic_check = synthetic_gradient_check()
    assert not common.ARRAY_READS
    previous = checked_json(plan["v1_inputs"]["fit_result"])
    old_seal = checked_json(plan["v1_inputs"]["selection_seal"])
    old_plan = checked_json(plan["v1_inputs"]["plan"])
    assert old_plan["executed_sources"]["readout_common.py"] == plan["executed_sources"]["readout_common.py"]
    assert previous["passed"] and previous["test_arrays_read"] == 0
    assert old_seal["fit_report"] == plan["v1_inputs"]["fit_result"]
    assert old_seal["fit_inputs"] == plan["v1_inputs"]["fit_inputs"]
    inputs = checked_json(plan["v1_inputs"]["fit_inputs"])
    descriptions = {r["key"]: r for r in inputs["rows"]}
    assert len(previous["rows"]) == len(descriptions) == 69
    validation_y = load(inputs["validation_labels"])
    directory = ROOT / "candidate_arrays"
    directory.mkdir(mode=0o700)
    rows, selections = [], []
    for row_index, old_row in enumerate(previous["rows"]):
        check_time()
        desc = descriptions[old_row["key"]]
        X, y, V = load(desc["fit_features"]), load(desc["fit_labels"]), load(desc["validation_features"])
        assert X.shape == (1845, old_row["dimension"]) and V.shape == (275, X.shape[1])
        mean = X.mean(axis=0)
        centered = X - mean
        variance = np.mean(centered * centered, axis=0)
        pin = old_row["candidate_arrays"]
        old_raw = Path(pin["path"]).read_bytes()
        assert len(old_raw) == pin["bytes"] and sha(old_raw) == pin["sha256"]
        old_arrays = np.load(io.BytesIO(old_raw), allow_pickle=False)
        old_candidates = [c for c in old_row["candidates"] if c["method"] == "ce"]
        assert [c["menu_index"] for c in old_candidates] == [0, 1, 2]
        arrays, candidates = {}, []
        for old in old_candidates:
            check_time()
            begin = time.perf_counter()
            candidate_id = old["id"]
            d = X.shape[1]
            regularization = old["parameter"]
            assert regularization == 0.001 * d / 108 * plan["lambda_multipliers"][old["menu_index"]]
            initial_W, initial_b = old_arrays[candidate_id + "_W"], old_arrays[candidate_id + "_b"]
            initial_raw_objective = raw_ce(X, y, initial_W, initial_b, regularization)[0]
            assert normalized_error(initial_raw_objective, old["diagnostic"]["objective"]) <= 1e-8
            scale = np.sqrt(variance + regularization)
            Z = centered / scale
            q0 = np.concatenate(((initial_W * scale[:, None]).ravel(), initial_b + mean @ initial_W))
            reconstructed_W = q0[:d * K].reshape(d, K) / scale[:, None]
            reconstructed_b = q0[d * K:] - mean @ reconstructed_W
            roundtrip = {"weight": normalized_error(initial_W, reconstructed_W),
                         "bias": normalized_error(initial_b, reconstructed_b)}
            assert max(roundtrip.values()) <= 1e-12
            initial_check = coordinate_equivalence(X, y, mean, scale, regularization, q0)
            old_iterations = old["diagnostic"]["iterations"]
            old_evaluations = old["diagnostic"]["function_gradient_evaluations"]
            options = dict(plan["ce_optimizer_options"])
            options["maxiter"] = plan["total_iteration_cap"] - old_iterations
            options["maxfun"] = plan["total_function_evaluation_budget"] - old_evaluations
            assert options["maxiter"] > 0 and options["maxfun"] > 0
            state = {"calls": 0, "callback_extra": 0, "accepted_iterations": 0}
            trace = []

            def trace_row(q, value, gradient, additional_iteration):
                gb = gradient[d * K:]
                raw_gW = scale[:, None] * gradient[:d * K].reshape(d, K) + mean[:, None] * gb
                raw_inf = max(float(np.abs(raw_gW).max()), float(np.abs(gb).max()))
                return [additional_iteration, old_iterations + additional_iteration, float(value),
                        float(np.abs(gradient).max()), raw_inf, state["calls"], time.perf_counter() - begin]

            def objective(q):
                check_time()
                value, gradient, _ = coordinate_ce(Z, y, scale, regularization, q)
                state["calls"] += 1
                state["q"], state["value"], state["gradient"] = q.copy(), value, gradient.copy()
                return value, gradient

            initial_value, initial_gradient, _ = coordinate_ce(Z, y, scale, regularization, q0)
            trace.append(trace_row(q0, initial_value, initial_gradient, 0))

            def callback(q):
                check_time()
                state["accepted_iterations"] += 1
                if not np.array_equal(state.get("q"), q):
                    state["callback_extra"] += 1
                    objective(q)
                trace.append(trace_row(q, state["value"], state["gradient"], state["accepted_iterations"]))

            optimum = minimize(objective, q0, method="L-BFGS-B", jac=True, callback=callback, options=options)
            assert old_iterations + int(optimum.nit) <= plan["total_iteration_cap"]
            if optimum.status in (0, 1):
                assert state["accepted_iterations"] == int(optimum.nit)
            proposed_W = optimum.x[:d * K].reshape(d, K) / scale[:, None]
            proposed_b = optimum.x[d * K:] - mean @ proposed_W
            finite = bool(np.isfinite(proposed_W).all() and np.isfinite(proposed_b).all() and np.isfinite(optimum.fun))
            terminal_check = None
            proposed_objective = None
            terminal_qualification_error = None
            if finite:
                try:
                    terminal_check = coordinate_equivalence(X, y, mean, scale, regularization, optimum.x)
                    proposed_objective = raw_ce(X, y, proposed_W, proposed_b, regularization)[0]
                except (AssertionError, FloatingPointError) as qualification_error:
                    terminal_qualification_error = str(qualification_error)
            tolerance = 1e-12 * max(1.0, abs(initial_raw_objective))
            adopted = bool(finite and terminal_qualification_error is None and optimum.status in (0, 1)
                           and proposed_objective <= initial_raw_objective + tolerance)
            if adopted:
                W, b, final_objective, final_check = proposed_W, proposed_b, proposed_objective, terminal_check
            else:
                W, b, final_objective, final_check = initial_W, initial_b, initial_raw_objective, initial_check
                COUNTS["fallback_to_v1"] += 1
            COUNTS["candidates_attempted"] += 1
            COUNTS["additional_optimizer_iterations"] += int(optimum.nit)
            COUNTS["additional_optimizer_reported_function_evaluations"] += int(optimum.nfev)
            COUNTS["objective_closure_calls"] += state["calls"]
            COUNTS["callback_extra_evaluations"] += state["callback_extra"]
            COUNTS["recorded_accepted_iterations"] += state["accepted_iterations"]
            TIMES["ce_continuation_and_checks"] += time.perf_counter() - begin
            begin_metric = time.perf_counter()
            training, validation = metrics(X @ W + b, y), metrics(V @ W + b, validation_y)
            COUNTS["train_affine_applications"] += 1
            COUNTS["validation_affine_applications"] += 1
            TIMES["metric_and_selection"] += time.perf_counter() - begin_metric
            arrays[candidate_id + "_W"], arrays[candidate_id + "_b"] = W, b
            arrays[candidate_id + "_iteration_trace"] = np.asarray(trace, dtype=np.float64)
            candidates.append({"id": candidate_id, "menu_index": old["menu_index"], "method": "ce",
                "parameter": regularization, "eligible": True, "continued_parameters_adopted": adopted,
                "weight_frobenius_norm": float(np.linalg.norm(W)), "bias_l2_norm": float(np.linalg.norm(b)),
                "training": training, "validation": validation,
                "v1_objective": initial_raw_objective, "final_objective": final_objective,
                "objective_reduction": initial_raw_objective - final_objective,
                "v1_training": old["training"], "v1_validation": old["validation"],
                "diagnostic": {"solver_success": bool(optimum.success), "solver_status": int(optimum.status),
                    "solver_message": str(optimum.message), "v1_iterations": old_iterations,
                    "additional_iterations": int(optimum.nit), "total_iterations": old_iterations + int(optimum.nit),
                    "v1_function_evaluations": old_evaluations, "additional_function_evaluations": int(optimum.nfev),
                    "total_function_evaluations": old_evaluations + int(optimum.nfev),
                    "objective_closure_calls": state["calls"], "callback_extra_evaluations": state["callback_extra"],
                    "recorded_accepted_iterations": state["accepted_iterations"], "iteration_trace_rows": len(trace),
                    "initial_roundtrip": roundtrip, "initial_equivalence": initial_check,
                    "solver_terminal_equivalence": terminal_check, "adopted_terminal_equivalence": final_check,
                    "terminal_qualification_error": terminal_qualification_error,
                    "solver_proposed_objective": proposed_objective, "adoption_objective_tolerance": tolerance,
                    "optimizer_options": options, "curvature_history_restarted": True}})
        old_arrays.close()
        begin_select = time.perf_counter()
        primary = old_row["selected"]["ce"]
        secondary = min(candidates, key=lambda c: (-c["validation"]["correct"], -c["validation"]["macro_f1"],
                                                   c["weight_frobenius_norm"], c["menu_index"]))["id"]
        assert primary in {c["id"] for c in candidates}
        TIMES["metric_and_selection"] += time.perf_counter() - begin_select
        begin_serialize = time.perf_counter()
        buffer = io.BytesIO()
        np.savez(buffer, **arrays)
        new_pin = write_new(directory / (old_row["key"].replace("/", "__") + ".npz"), buffer.getvalue())
        TIMES["serialization"] += time.perf_counter() - begin_serialize
        result_row = {k: old_row[k] for k in ("key", "seed", "arm", "mode", "dimension")}
        result_row.update({"v1_candidate_arrays": old_row["candidate_arrays"], "candidate_arrays": new_pin,
                          "candidates": candidates, "primary_fixed_v1_selection": primary,
                          "secondary_validation_selection": secondary})
        rows.append(result_row)
        for role, winner in (("primary", primary), ("secondary", secondary)):
            selections.append({"key": old_row["key"], "role": role, "candidate_id": winner, "candidate_arrays": new_pin})
        publish(ROOT / (f"progress_{row_index + 1:02d}.json"), result_row)
        print(json.dumps({"phase": "continue", "completed_representations": row_index + 1,
            "completed_candidates": COUNTS["candidates_attempted"], "additional_iterations": COUNTS["additional_optimizer_iterations"],
            "wall_seconds": time.perf_counter() - START}), flush=True)
    assert len(rows) == 69 and COUNTS["candidates_attempted"] == 207 and len(selections) == 138
    assert not any("/test/" in str(v["key"]) or str(v["key"]).startswith("test/") for v in common.ARRAY_READS.values())
    check_time()
    result = {"schema": "frozen_readout_ce_continuation_fit_v2", "passed": True, "status": "COMPLETE",
        "plan_sha256": PLAN_SHA, "v1_inputs": plan["v1_inputs"], "rows": rows,
        "aliases": inputs["aliases"], "counts": COUNTS, "time_categories_seconds": TIMES.copy(),
        "wall_seconds_before_report_and_seal": time.perf_counter() - START,
        "cpu_seconds_before_report_and_seal": time.process_time() - CPU_START,
        "array_reads": common.ARRAY_READS, "synthetic_gradient_check": synthetic_check,
        "iteration_trace_columns": ["additional_iteration", "total_iteration", "objective", "coordinate_gradient_inf",
                                    "raw_gradient_inf", "objective_closure_calls", "candidate_wall_seconds"],
        "test_arrays_read": 0, "fresh_blind_claimed": False, "global_optimum_claimed": False,
        "runtime": {"python": sys.version, "numpy": np.__version__, "scipy": scipy.__version__}}
    result_pin = publish(ROOT / "FIT_RESULT.json", result)
    seal = {"schema": "frozen_readout_ce_continuation_seal_v2", "plan_sha256": PLAN_SHA,
        "fit_report": result_pin, "fit_inputs": plan["v1_inputs"]["fit_inputs"],
        "test_inputs": old_seal["test_inputs"], "v1_test_result": plan["v1_inputs"]["test_result"],
        "selected": selections, "aliases": inputs["aliases"], "canonical_primary_heads": 69,
        "canonical_secondary_heads": 69, "logical_heads_per_role": 72, "test_arrays_read_before_seal": 0}
    seal_pin = publish(ROOT / "SELECTION_SEAL.json", seal)
    receipt = {"schema": "frozen_readout_ce_continuation_fit_receipt_v2", "passed": True, "status": "succeeded",
        "plan_sha256": PLAN_SHA, "fit_report": result_pin, "selection_seal": seal_pin,
        "wall_seconds_through_report_and_seal": time.perf_counter() - START,
        "cpu_seconds_through_report_and_seal": time.process_time() - CPU_START,
        "time_categories_seconds_through_seal": TIMES.copy(), "counts": COUNTS, "test_arrays_read": 0}
    receipt_pin = publish(ROOT / "FIT_EXECUTION_RECEIPT.json", receipt)
    print(json.dumps({"phase": "fit_terminal", "status": "succeeded", "receipt": receipt_pin,
                      "selection_seal": seal_pin, "wall_seconds": time.perf_counter() - START}), flush=True)


try:
    run()
except BaseException as error:
    failure = {"schema": "frozen_readout_ce_continuation_failure_v2", "status": "failed", "plan_sha256": PLAN_SHA,
               "error_type": type(error).__name__, "error": str(error), "counts": COUNTS,
               "wall_seconds": time.perf_counter() - START, "test_arrays_read": 0, "no_automatic_rerun": True}
    write_json(ROOT / "FIT_FAILURE.json", failure)
    print(json.dumps(failure), flush=True)
    raise
