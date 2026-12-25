"""Independent validator for the original seed65017 eight-arm replay.

The launcher is parsed with AST literal evaluation and never executed.
NumPy inference uses archived parameter bytes; no optimizer is run.
"""

import argparse
import ast
import base64
from datetime import datetime, timezone
import hashlib
import io
import json
import math
from pathlib import Path
import platform
import sys
import zlib

import numpy as np
import scipy
from threadpoolctl import threadpool_limits
import independent_forward as independent

SOURCE_SHA = "3e4e42268e3fa778ccadad6cc4f1a230e98dd677720332d03d879b803eded068"
PROTOCOL_SHA = "8fcfd3eb6f2a2ffaa0f8a4d40f879e21c6d0c0ec75614069669dc76f1649e584"
TRAIN_SHA = "42ed87db71c9c3442e6593af3ddc327375003026c9c6cfe57167b3b74cc9434d"
MATH_SHA = "e99a3a0c0737cc3e417e2795e4ce7bf98be5c047ec52525e88c59c60acc6229a"
MODULE_SHAS = {"operators": "8c5e07782716837038598b03a749b9a6e254f4304e5853b77c5a6e041ba67f73",
               "preflight": "3c745c9e8ba26217b368598988408cf99366ea434fe39a4683a7429fe9bfc13d",
               "experiment": "ef19004d815599c218a5b999a22a9e9e533fdf2d10e49af20bb7bc1ec1fde77f"}
SEED, CHECKPOINTS = 65017, (0, 16, 32, 64, 96, 128)
ARMS = independent.ARMS
RK_ARMS = ("plain_RK4", "additive_native_RK4")
FORWARD_MAX_TOL, RETAINED_CE_TOL, FORWARD_CE_TOL = 2e-4, 2e-6, 5e-4


def digest(value):
    return hashlib.sha256(value if isinstance(value, bytes) else np.ascontiguousarray(value).tobytes()).hexdigest()


def json_read(path):
    def invalid(value):
        raise ValueError("nonfinite JSON value: " + value)
    def unique(pairs):
        out = {}
        for key, value in pairs:
            if key in out:
                raise ValueError("duplicate JSON field: " + key)
            out[key] = value
        return out
    return json.loads(Path(path).read_text(), parse_constant=invalid, object_pairs_hook=unique)


def finite(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


class Audit:
    def __init__(self):
        self.checks = []

    def check(self, name, condition, details=None):
        item = {"name": name, "pass": bool(condition)}
        if details is not None:
            item["details"] = details
        self.checks.append(item)
        return bool(condition)

    def close(self, name, x, y, tol):
        good = finite(x) and finite(y)
        error = abs(float(x)-float(y)) if good else None
        return self.check(name, good and error <= tol, {"absolute_error": error, "tolerance": tol})

    def duration(self, name, value):
        return self.check(name, finite(value) and value >= 0)


def recover_inputs(source, audit):
    raw = Path(source).read_bytes()
    if not audit.check("source_sha_exact", digest(raw) == SOURCE_SHA):
        raise ValueError("wrong executable source")
    recovered = {}
    for node in ast.parse(raw).body:
        if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
            name = node.targets[0].id
            if name in ("TRAIN", "MATH", "META", "MODULES"):
                recovered[name] = ast.literal_eval(node.value)
    meta = recovered["META"]
    audit.check("original_protocol_sha", meta["protocol_sha256"] == PROTOCOL_SHA)
    audit.check("original_module_sha_manifest", meta["module_sha256"] == MODULE_SHAS)
    modules = json.loads(zlib.decompress(base64.b64decode(recovered["MODULES"], validate=True)))
    for name, expected in MODULE_SHAS.items():
        audit.check("embedded_module_identity." + name, digest(modules[name].encode()) == expected)
    fixtures = {}
    for embedded, filename, expected in (("TRAIN", "train_fixture.npz", TRAIN_SHA), ("MATH", "gpu_math_fixture.npz", MATH_SHA)):
        binary = base64.b64decode(recovered[embedded], validate=True)
        manifest = meta["fixtures"][filename]
        audit.check("fixture_archive_identity." + filename, digest(binary) == expected == manifest["sha256"] and len(binary) == manifest["bytes"])
        with np.load(io.BytesIO(binary), allow_pickle=False) as data:
            audit.check("fixture_keys." + filename, set(data.files) == set(manifest["arrays"]))
            arrays = {key: data[key] for key in data.files}
        for key, array in arrays.items():
            record = manifest["arrays"][key]
            audit.check("fixture_array_identity." + filename + "." + key,
                        list(array.shape) == record["shape"] and str(array.dtype) == record["dtype"] and digest(array) == record["sha256"])
        fixtures[embedded] = arrays
    data = fixtures["TRAIN"]
    fit, val = data["fit_index"], data["val_index"]
    audit.check("old_split_sizes", len(fit) == 6744 and len(val) == 750 and len(data["test_label"]) == 3498)
    audit.check("old_split_disjoint_cover", np.array_equal(np.sort(np.concatenate((fit, val))), np.arange(7494)))
    fit_x = data["train_raw"].reshape(-1, 8, 2)[fit].astype(np.float64)
    audit.check("fit_only_mean_recomputed", np.max(np.abs(fit_x.mean(axis=(0, 1))-data["mean"])) <= 1e-12)
    audit.check("fit_only_std_recomputed", np.max(np.abs(fit_x.std(axis=(0, 1))-data["std"])) <= 1e-12)
    audit.check("valid_known_labels", all(bool(np.isin(data[key], np.arange(10)).all()) for key in ("train_label", "test_label")))
    return meta, data, fixtures["MATH"]


def decode_parameters(arm, snapshot, audit, label):
    expected = independent.parameter_shapes(arm)
    if not audit.check(label + ".parameter_names", set(snapshot) == set(expected)):
        raise ValueError("missing or extra trainable parameter")
    result = {}
    for name, shape in expected.items():
        item = snapshot[name]
        raw = base64.b64decode(item["data_base64"], validate=True)
        valid = (item["shape"] == list(shape) and item["dtype"] == "float32_le"
                 and len(raw) == 4*math.prod(shape) and digest(raw) == item["sha256"])
        if not audit.check(label + ".parameter_bytes." + name, valid):
            raise ValueError("parameter byte identity failed")
        array = np.frombuffer(raw, dtype="<f4").reshape(shape)
        if not audit.check(label + ".parameter_finite." + name, np.isfinite(array).all()):
            raise ValueError("nonfinite archived parameter")
        result[name] = array
    return result


def verify_score(audit, label, recorded, logits, labels):
    calculated = independent.score(logits, labels)
    audit.check(label + ".n_correct", recorded["n"] == calculated["n"] and recorded["correct"] == calculated["correct"])
    audit.close(label + ".accuracy", recorded["accuracy"], calculated["accuracy"], 1e-15)
    audit.close(label + ".cross_entropy_from_archived_logits", recorded["cross_entropy"], calculated["cross_entropy"], RETAINED_CE_TOL)
    audit.check(label + ".logits_sha", digest(logits) == recorded["logits_sha256"])
    audit.duration(label + ".seconds", recorded["seconds"])
    return calculated


def verify_forward(audit, label, arm, params, x, labels, data, recorded_score, archived_logits=None, archived_pred=None, steps=23):
    logits, features, diagnostics = independent.forward(arm, params, x, data["native_coeff32"], data["inverse_coeff32"], steps)
    score = independent.score(logits, labels)
    audit.close(label + ".independent_forward_ce", score["cross_entropy"], recorded_score["cross_entropy"], FORWARD_CE_TOL)
    if diagnostics["max_phase_norm_error"] is not None:
        audit.check(label + ".independent_phase_norm", diagnostics["max_phase_norm_error"] <= 5e-13)
    if archived_logits is not None:
        difference = np.abs(logits-archived_logits.astype(np.float64))
        max_error = float(difference.max())
        rms = float(np.sqrt(np.mean(difference**2)))
        audit.check(label + ".independent_forward_max_logit_error", max_error <= FORWARD_MAX_TOL,
                    {"max_error": max_error, "rms_error": rms, "tolerance": FORWARD_MAX_TOL})
        archived_pred = archived_logits.argmax(axis=1)
    else:
        max_error = rms = None
    disagreement = np.flatnonzero(logits.argmax(axis=1) != archived_pred)
    ordered = np.sort(logits, axis=1)
    margins = ordered[:, -1]-ordered[:, -2]
    audit.check(label + ".forward_prediction_disagreements_numerically_ambiguous",
                len(disagreement) == 0 or bool((margins[disagreement] <= 2*FORWARD_MAX_TOL).all()),
                {"disagreements": len(disagreement), "indices": disagreement.tolist()})
    spectrum = None
    original_spectrum = recorded_score.get("diagnostic", {}).get("feature_spectrum")
    if original_spectrum is not None:
        spectrum = independent.feature_spectrum(features)
        audit.close(label + ".effective_rank_recomputed", spectrum["effective_rank"], original_spectrum["effective_rank"], 5e-4)
    return {"score": score, "diagnostic": diagnostics, "max_logit_error": max_error,
            "rms_logit_error": rms, "prediction_disagreement_indices": disagreement.tolist(),
            "disagreement_cpu_margins": margins[disagreement].tolist(),
            "independent_effective_rank": None if spectrum is None else spectrum["effective_rank"]}, logits


def check_preflight(audit, report):
    audit.check("preflight.actual_cuda", report["device"] == "cuda" and report["actual_matrix_product"] == 10416
                and report["full_cpu_contract"] is False and bool(report["accelerator"]))
    audit.check("preflight.numeric_checks_declared_pass", report["all_numeric_checks_pass"] is True)
    audit.check("preflight.operator_dtypes", set(report["operators"]) == {"float32", "float64"})
    for dtype, ops in report["operators"].items():
        for duration in ("long", "short"):
            row = ops[duration]
            audit.check(f"preflight.{dtype}.{duration}.numeric_gates", row["critical_drive_gradients_finite"] is True
                        and 0 <= row["value_max_error"] < (1e-10 if dtype == "float64" else 2e-6)
                        and 0 <= row["drive_gradient_max_error"] < (1e-8 if dtype == "float64" else 2e-5)
                        and 0 <= row["whole_vs_two_half_steps_error"] < (1e-11 if dtype == "float64" else 2e-6))
            if dtype == "float32":
                audit.check(f"preflight.{dtype}.{duration}.price_gates", 0 <= row["price_value_max_error"] < 2e-6 and 0 <= row["price_drive_gradient_max_error"] < 2e-5)
        if dtype == "float32":
            for kind in ("native_price", "inverse_price_normalized"):
                audit.check("preflight.float32." + kind, 0 <= ops[kind]["value_max_error"] < 2e-6 and 0 <= ops[kind]["derivative_max_error"] < 2e-5)
            for kind in ("plain_rk4_23", "native_rk4_23"):
                audit.check("preflight.float32." + kind, 0 <= ops[kind]["phase_error_against_independent_numpy_same_scheme"] < 2e-5)
    models = report["models"]
    audit.check("preflight.models_eight", set(models["rows"]) == set(ARMS))
    for arm, model in models["rows"].items():
        audit.check("preflight.model." + arm, model["parameter_count"] == (2230 if arm == "tanh_full_bias" else 2194)
                    and model["gradient_finite"] is True and model["adam_smoke_finite"] is True
                    and finite(model["gradient_norm"]) and model["gradient_norm"] > 0 and finite(model["loss"]))
    audit.check("preflight.circle_shared_initialization", len(set(models["circle_parameter_sha256"].values())) == 1)
    audit.check("preflight.tanh_shared_initialization", models["rnn_common_weight_sha256"]["tanh_tied_bias"] == models["rnn_common_weight_sha256"]["tanh_full_bias"] and models["tied_vs_full_bias_initial_logits_difference"] == 0)
    budget = report["synthetic_budget"]
    audit.check("budget.synthetic_cuda", budget["device"] == "cuda" and budget["synthetic_only"] is True and budget["dataset_labels_read"] is False)
    audit.check("budget.eight_original_arms", [x["arm"] for x in budget["rows"]] == list(ARMS))
    estimates = []
    for row in budget["rows"]:
        times = row["timed_update_seconds"]
        audit.check("budget.three_timed_after_two_warmup." + row["arm"], row["warmup_updates"] == 2 and len(times) == 3 and all(finite(x) and x >= 0 for x in times))
        audit.duration("budget.inference." + row["arm"], row["inference_512_seconds"])
        estimate = 128*max(times)+(37 if row["arm"] in RK_ARMS else 19)*row["inference_512_seconds"]
        audit.close("budget.estimated_arm." + row["arm"], estimate, row["estimated_128_update_plus_evaluation_seconds"], 1e-9)
        estimates.append(estimate)
    raw = sum(estimates)
    audit.close("budget.raw_total", raw, budget["raw_estimate_seconds"], 1e-8)
    audit.close("budget.conservative_total", 2*raw+60, budget["conservative_total_seconds"], 1e-8)
    audit.check("budget.original_gate", budget["safety_multiplier"] == 2 and budget["fixed_shared_reserve_seconds"] == 60 and budget["fits_600_seconds"] == (2*raw+60 < 600))
    return budget["fits_600_seconds"]


def verify_step_timing(audit, row):
    label, trace = row["arm"], row["step_trace"]
    audit.check(label + ".128_updates", row["completed_updates"] == 128 and [r["update"] for r in trace] == list(range(1, 129)))
    for step in trace:
        name = label + ".update" + str(step["update"])
        audit.check(name + ".finite_loss_gradient", finite(step["loss"]) and step["loss"] >= 0 and finite(step["gradient_norm_before_clip"]) and step["gradient_norm_before_clip"] >= 0)
        audit.check(name + ".clip_flag", isinstance(step["clipped"], bool) and step["clipped"] == (step["gradient_norm_before_clip"] > 1.))
        audit.duration(name + ".wall", step["wall_seconds"])
        audit.duration(name + ".cuda", step["cuda_event_seconds"])
    audit.close(label + ".update_wall_sum", sum(r["wall_seconds"] for r in trace), row["update_wall_seconds"], 1e-8)
    audit.close(label + ".update_cuda_sum", sum(r["cuda_event_seconds"] for r in trace), row["update_cuda_event_seconds"], 1e-8)
    audit.close(label + ".clipped_fraction", sum(r["clipped"] for r in trace)/128, row["gradient_clipped_fraction"], 1e-15)
    for name in ("initialization_seconds", "fit_including_evaluations_seconds", "whole_model_seconds"):
        audit.duration(label + "." + name, row[name])
    audit.check(label + ".timing_scope_order", row["update_wall_seconds"] <= row["fit_including_evaluations_seconds"]+1e-6 and row["fit_including_evaluations_seconds"] <= row["whole_model_seconds"]+1e-6)
    audit.check(label + ".positive_gpu_memory_record", isinstance(row["peak_allocated_bytes"], int) and row["peak_allocated_bytes"] > 0)


def validate(source, result_path, predictions_path):
    audit = Audit()
    output = {"started_utc": datetime.now(timezone.utc).isoformat(), "checks": audit.checks,
              "validator_sha256": digest(Path(__file__).read_bytes()),
              "forward_sha256": digest(Path(independent.__file__).read_bytes()),
              "plan_sha256": digest(Path(__file__).with_name("VALIDATION_PLAN.md").read_bytes()),
              "environment": {"python": platform.python_version(), "numpy": np.__version__, "scipy": scipy.__version__},
              "training_performed": False, "original_torch_module_imported": False,
              "historically_exposed_development_cohort": True, "seed": SEED,
              "checkpoint_replays": [], "half_step_replays": [], "numerical_gate_outcomes": [],
              "reported_failures_preserved": [], "all_eight_arms_trained": False}
    try:
        meta, data, _ = recover_inputs(source, audit)
        output["input_hashes"] = {"result.json": digest(Path(result_path).read_bytes()), "predictions.npz": digest(Path(predictions_path).read_bytes())}
        result = json_read(result_path)
        output["original_status"] = result["status"]
        output["reported_failures_preserved"] = result.get("failures", [])
        audit.check("result.exact_source_build", result["source_sha256"] == SOURCE_SHA and result["build"] == meta)
        audit.check("result.schema_mode_seed", result["schema"] == "hcsn-fullphase-eight-arm-v1" and result["mode"] == "fixed_development_benchmark" and result["seed"] == SEED)
        expected_protocol = {"seeds": [65003, 65017, 65029], "arms": list(ARMS), "updates": 128, "batch": 192,
                             "validation_thresholds": [.8, .85], "official_test_checkpoints": [128], "bp_training": True,
                             "integer_counts_used_for_training": False}
        audit.check("result.original_protocol", result["protocol"] == expected_protocol and result["device_requested"] == "cuda")
        audit.check("result.prediction_archive_sha", result["prediction_archive_sha256"] == output["input_hashes"]["predictions.npz"])
        with np.load(predictions_path, allow_pickle=False) as archive:
            predictions = {name: archive[name] for name in archive.files}
            audit.check("predictions.unique_keys", len(archive.files) == len(predictions))
        expected_keys = {f"{SEED}_{a}_{step}_validation_pred" for a in ARMS for step in CHECKPOINTS}
        expected_keys |= {f"{SEED}_{a}_final_{split}_logits" for a in ARMS for split in ("validation", "test")}
        expected_keys |= {f"{SEED}_{a}_final_half_step_{split}_logits" for a in RK_ARMS for split in ("validation", "test")}
        audit.check("predictions.registered_keys_only", set(predictions) <= expected_keys)
        labels = {"validation": data["train_label"][data["val_index"]], "test": data["test_label"]}
        output["all_archived_prediction_scores"] = {}
        for name, array in predictions.items():
            split = "validation" if "validation" in name else "test"
            if name.endswith("_pred"):
                audit.check("prediction_array." + name, array.dtype == np.uint8 and array.shape == (len(labels[split]),) and bool(np.isin(array, np.arange(10)).all()))
                correct = int(np.sum(array == labels[split]))
                output["all_archived_prediction_scores"][name] = {"n": len(array), "correct": correct, "accuracy": correct/len(array)}
            else:
                audit.check("logit_array." + name, array.dtype == np.float32 and array.shape == (len(labels[split]), 10) and bool(np.isfinite(array).all()))
                output["all_archived_prediction_scores"][name] = independent.score(array, labels[split])
        if result["status"] == "PREFLIGHT_FAILED":
            audit.check("failed_preflight.no_completed_training", not result["rows"] and not predictions and result["all_arms_completed"] is False and len(result["failures"]) >= 1)
            output["scope"] = "validated failure record; no successful CUDA training or model replay claimed"
        else:
            audit.check("result.cuda_float32", result["device"] == "cuda" and result["dtype"] == "float32" and bool(result["accelerator"]))
            audit.check("result.original_counts", result["counts"] == {"fit": 6744, "validation": 750, "official_test": 3498})
            audit.check("result.fit_only_normalization", result["normalization"] == {"mean": data["mean"].tolist(), "std": data["std"].tolist(), "source": "6744 fitting rows only"})
            budget_pass = check_preflight(audit, result["preflight"])
            output["registered_budget_pass"] = budget_pass
            output["cost_scope"] = {k: result.get(k) for k in ("bootstrap_seconds", "input_setup_seconds", "elapsed_seconds")}
            output["cost_scope"]["preflight_seconds"] = result["preflight"]["elapsed_seconds"]
            if result["status"] == "PREFLIGHT_ONLY_BUDGET_INSUFFICIENT":
                audit.check("budget_refusal.no_training", not budget_pass and not result["rows"] and not predictions and result["all_arms_completed"] is False)
                output["scope"] = "valid registered budget refusal; no accuracy or speed claim"
            else:
                audit.check("training.allowed_by_original_budget", budget_pass)
                shift = (3*(65003, 65017, 65029).index(SEED)) % len(ARMS)
                expected_order = list(ARMS[shift:]+ARMS[:shift])
                audit.check("training.original_arm_order", result["arm_order"] == expected_order)
                rows = result["rows"]
                row_arms = [r["arm"] for r in rows]
                failed_arms = [f["arm"] for f in result["failures"] if "arm" in f]
                audit.check("training.complete_or_preserved_failure_each_arm", len(set(row_arms)) == len(row_arms) and len(set(failed_arms)) == len(failed_arms)
                            and set(row_arms).isdisjoint(failed_arms) and (set(row_arms) | set(failed_arms)) == set(ARMS))
                batch = np.random.default_rng(SEED+200000).integers(6744, size=(128, 192))
                batch_sha = digest(batch)
                raw_train = independent.standardize_observations(data["train_raw"], data["mean"], data["std"])
                x = {"validation": raw_train[data["val_index"]], "test": independent.standardize_observations(data["test_raw"], data["mean"], data["std"])}
                initial_parameters = {}
                for row in rows:
                    arm = row["arm"]
                    audit.check(arm + ".registered_identity", arm in ARMS and row["seed"] == SEED and row["status"] == "complete" and row["order_index"] == expected_order.index(arm))
                    audit.check(arm + ".parameter_count", row["parameter_count"] == (2230 if arm == "tanh_full_bias" else 2194))
                    audit.check(arm + ".same_original_batch_draws", row["batch_indices_sha256"] == batch_sha)
                    verify_step_timing(audit, row)
                    checkpoints = row["checkpoints"]
                    audit.check(arm + ".six_checkpoints", [c["update"] for c in checkpoints] == list(CHECKPOINTS))
                    previous_clock = -1.
                    final_params, final_cpu = None, {}
                    for checkpoint in checkpoints:
                        update = checkpoint["update"]; name = f"{arm}.checkpoint{update}"
                        params = decode_parameters(arm, checkpoint["parameter_state"], audit, name)
                        if update == 0:
                            initial_parameters[arm] = {k: digest(v) for k, v in params.items()}
                        audit.duration(name + ".cumulative_method_seconds", checkpoint["cumulative_method_seconds"])
                        audit.check(name + ".clock_order", previous_clock <= checkpoint["cumulative_method_seconds"] <= row["fit_including_evaluations_seconds"]+1e-6)
                        previous_clock = checkpoint["cumulative_method_seconds"]
                        audit.close(name + ".cumulative_update_wall", sum(t["wall_seconds"] for t in row["step_trace"][:update]), checkpoint["cumulative_update_wall_seconds"], 1e-8)
                        audit.close(name + ".cumulative_update_cuda", sum(t["cuda_event_seconds"] for t in row["step_trace"][:update]), checkpoint["cumulative_update_cuda_event_seconds"], 1e-8)
                        pred = predictions[f"{SEED}_{arm}_{update}_validation_pred"]
                        record = checkpoint["validation"]
                        correct = int(np.sum(pred == labels["validation"]))
                        audit.check(name + ".archived_validation_n_correct", record["n"] == 750 and record["correct"] == correct)
                        audit.close(name + ".archived_validation_accuracy", record["accuracy"], correct/750, 1e-15)
                        archived_logits = predictions[f"{SEED}_{arm}_final_validation_logits"] if update == 128 else None
                        if archived_logits is not None:
                            verify_score(audit, name + ".validation", record, archived_logits, labels["validation"])
                            audit.check(name + ".final_prediction_equals_logits_argmax", np.array_equal(pred, archived_logits.argmax(axis=1)))
                        checked, cpu_logits = verify_forward(audit, name, arm, params, x["validation"], labels["validation"], data, record, archived_logits, pred)
                        output["checkpoint_replays"].append({"arm": arm, "update": update, "split": "validation", **checked})
                        if update != 128:
                            audit.check(name + ".no_early_official_test", "official_test" not in checkpoint)
                        else:
                            final_params = params; final_cpu["validation"] = cpu_logits
                            test_logits = predictions[f"{SEED}_{arm}_final_test_logits"]
                            verify_score(audit, arm + ".final_test", checkpoint["official_test"], test_logits, labels["test"])
                            checked, final_cpu["test"] = verify_forward(audit, arm + ".test", arm, params, x["test"], labels["test"], data, checkpoint["official_test"], test_logits)
                            output["checkpoint_replays"].append({"arm": arm, "update": 128, "split": "test", **checked})
                    for threshold in (.8, .85):
                        hit = next((c for c in checkpoints if c["validation"]["accuracy"] >= threshold), None)
                        value = row["time_to_validation_quality"][str(threshold)]
                        audit.check(arm + ".quality_crossing_flags." + str(threshold), value["reached"] == (hit is not None) and value["right_censored"] == (hit is None))
                        if hit is None:
                            audit.check(arm + ".quality_censored_budget." + str(threshold), value["update_budget"] == 128)
                            audit.close(arm + ".quality_censor_time." + str(threshold), value["cumulative_method_seconds"], row["fit_including_evaluations_seconds"], 1e-8)
                        else:
                            audit.check(arm + ".first_observed_threshold_update." + str(threshold), value["update"] == hit["update"])
                            for clock in ("cumulative_method_seconds", "cumulative_update_wall_seconds"):
                                audit.close(arm + ".quality_time." + str(threshold) + "." + clock, value[clock], hit[clock], 1e-8)
                    verification = row["final_half_step_verification"]
                    if arm not in RK_ARMS:
                        audit.check(arm + ".no_unscheduled_half_step", verification is None)
                    else:
                        audit.check(arm + ".same_weights_46_substeps_record", verification["same_final_weights"] is True and verification["substeps"] == 46)
                        for split in ("validation", "test"):
                            v = verification[split]; name = arm + ".half_step." + split
                            fine = predictions[f"{SEED}_{arm}_final_half_step_{split}_logits"]
                            coarse = predictions[f"{SEED}_{arm}_final_{split}_logits"]
                            fine_score = verify_score(audit, name, v["refined"], fine, labels[split])
                            coarse_score = independent.score(coarse, labels[split])
                            difference = abs(fine-coarse)
                            maximum, rms = float(difference.max()), float(np.sqrt(np.mean(difference**2)))
                            disagree = np.flatnonzero(fine.argmax(axis=1) != coarse.argmax(axis=1))
                            sorted_coarse = np.sort(coarse, axis=1); margins = sorted_coarse[:, -1]-sorted_coarse[:, -2]
                            audit.close(name + ".max_difference", maximum, v["logits_max_absolute_difference"], 1e-12)
                            audit.close(name + ".rms_difference", rms, v["logits_rms_difference"], 1e-10)
                            audit.check(name + ".original_gate_outcome_recorded", v["logits_gate_pass"] == (maximum < 2e-4))
                            audit.check(name + ".disagreement_indices", v["prediction_disagreements"] == len(disagree) and v["disagreement_indices"] == disagree.tolist())
                            audit.check(name + ".disagreement_margins", np.allclose(v["disagreement_original_margins"], margins[disagree], rtol=0, atol=1e-12))
                            audit.close(name + ".accuracy_difference", fine_score["accuracy"]-coarse_score["accuracy"], v["accuracy_difference"], 1e-15)
                            audit.close(name + ".ce_difference", fine_score["cross_entropy"]-coarse_score["cross_entropy"], v["cross_entropy_difference"], 4e-6)
                            checked, fine_cpu = verify_forward(audit, name, arm, final_params, x[split], labels[split], data, v["refined"], fine, steps=46)
                            cpu_difference = np.abs(fine_cpu-final_cpu[split])
                            output["half_step_replays"].append({"arm": arm, "split": split, "archived_max_difference": maximum,
                                "independent_cpu_max_difference": float(cpu_difference.max()), "original_gate_pass": maximum < 2e-4, **checked})
                            output["numerical_gate_outcomes"].append({"arm": arm, "split": split, "original_half_step_gate_pass": maximum < 2e-4})
                circle_inits = [initial_parameters[a] for a in ARMS if a in initial_parameters and not a.startswith("tanh_")]
                audit.check("actual_circle_initial_parameters_identical", all(p == circle_inits[0] for p in circle_inits) if circle_inits else True)
                if all(a in initial_parameters for a in ("tanh_tied_bias", "tanh_full_bias")):
                    audit.check("actual_tanh_common_initial_parameters_identical", {k:v for k,v in initial_parameters["tanh_tied_bias"].items() if k != "state_bias"} == {k:v for k,v in initial_parameters["tanh_full_bias"].items() if k != "state_bias"})
                complete = len(rows) == 8 and not result["failures"]
                audit.check("result.completion_flags_consistent", result["all_arms_completed"] == complete and result["status"] == ("COMPLETE" if complete else "INCOMPLETE_SCIENTIFIC_RESULT"))
                if complete:
                    audit.check("predictions.complete_68_arrays", len(predictions) == 68 and set(predictions) == expected_keys)
                output["all_eight_arms_trained"] = complete
                output["timing_quality_records"] = [{"arm": r["arm"], "validation_thresholds": r["time_to_validation_quality"],
                    "update_wall_seconds": r["update_wall_seconds"], "update_cuda_event_seconds": r["update_cuda_event_seconds"],
                    "fit_including_evaluations_seconds": r["fit_including_evaluations_seconds"], "whole_model_seconds": r["whole_model_seconds"]} for r in rows]
                audit.check("timing.nonoverlapping_model_cost_within_entry", sum(r["whole_model_seconds"] for r in rows) <= result["elapsed_seconds"]+1e-6)
                output["scope"] = "independent NumPy inference from every archived checkpoint, not optimizer-trajectory replay"
    except Exception as error:
        audit.check("validation_completed_without_exception", False)
        output["exception"] = {"type": type(error).__name__, "message": str(error)}
    output["failed_checks"] = [x for x in audit.checks if not x["pass"]]
    output["artifact_validation_pass"] = not output["failed_checks"]
    output["all_registered_half_step_gates_pass"] = bool(output["numerical_gate_outcomes"]) and all(x["original_half_step_gate_pass"] for x in output["numerical_gate_outcomes"])
    output["status"] = ("validated_complete_with_recorded_gate_outcomes" if output["all_eight_arms_trained"] else "validated_failure_or_refusal_record") if output["artifact_validation_pass"] else "rejected_or_incomplete_validation"
    return output


def self_test(source):
    audit = Audit()
    _, data, fixture = recover_inputs(source, audit)
    state, drive = fixture["state"], fixture["drive"]
    for name, duration in (("long", independent.DURATION), ("short", .2)):
        p, q = independent.flow(state[:, 0], state[:, 1], drive, duration)
        embedding = np.column_stack((2*p*q, 2*q*q-2))
        error = float(np.max(abs(embedding-fixture["exact_"+name])))
        audit.check("self_test.flow_value." + name, error < 1e-10, {"max_error": error})
        pp, qq = independent.flow(state[:, 0], state[:, 1], drive, duration/2)
        pp, qq = independent.flow(pp, qq, drive, duration/2)
        audit.check("self_test.flow_semigroup." + name, np.max(abs(np.column_stack((2*pp*qq, 2*qq*qq-2))-embedding)) < 1e-11)
    for native, name in ((None, "plain_rk4_23"), (fixture["native_coeff32"], "native_rk4_23")):
        value = independent.rk4_phase(fixture["phase"], drive, 23, native)
        error = float(np.max(abs(value-fixture[name])))
        audit.check("self_test.rk4_fixture." + name, error < (1e-10 if native is None else 2e-5), {"max_error": error})
    for arm in ARMS:
        params = {k: np.zeros(shape, dtype=np.float32) for k, shape in independent.parameter_shapes(arm).items()}
        logits, _, diagnostics = independent.forward(arm, params, np.zeros((2, 8, 2)), data["native_coeff32"], data["inverse_coeff32"])
        audit.check("self_test.zero_head." + arm, np.array_equal(logits, np.zeros((2, 10))))
        if diagnostics["max_phase_norm_error"] is not None:
            audit.check("self_test.phase_norm." + arm, diagnostics["max_phase_norm_error"] <= 5e-13)
        audit.check("self_test.parameter_count." + arm, sum(v.size for v in params.values()) == (2230 if arm == "tanh_full_bias" else 2194))
    snapshot = {}
    for name, shape in independent.parameter_shapes("plain_exact").items():
        raw = np.zeros(shape, dtype="<f4").tobytes()
        snapshot[name] = {"shape": list(shape), "dtype": "float32_le", "sha256": digest(raw),
                          "data_base64": base64.b64encode(raw).decode()}
    decoded = decode_parameters("plain_exact", snapshot, audit, "self_test.parameter_snapshot")
    audit.check("self_test.parameter_snapshot_count", sum(x.size for x in decoded.values()) == 2194)
    bad = {name: dict(value) for name, value in snapshot.items()}
    bad["head.bias"]["sha256"] = "0"*64
    rejected = False
    try:
        decode_parameters("plain_exact", bad, Audit(), "deliberate_corruption")
    except ValueError:
        rejected = True
    audit.check("self_test.corrupt_parameter_sha_rejected", rejected)
    return {"actual_cloud_results_read": False, "training_performed": False, "checks": audit.checks,
            "passed": all(x["pass"] for x in audit.checks), "validator_sha256": digest(Path(__file__).read_bytes()),
            "forward_sha256": digest(Path(independent.__file__).read_bytes())}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", required=True)
    parser.add_argument("--result")
    parser.add_argument("--predictions")
    parser.add_argument("--output", required=True)
    parser.add_argument("--self-test", action="store_true")
    args = parser.parse_args()
    if not args.self_test and (not args.result or not args.predictions):
        parser.error("--result and --predictions required unless --self-test")
    with threadpool_limits(limits=1):
        result = self_test(args.source) if args.self_test else validate(args.source, args.result, args.predictions)
    Path(args.output).write_text(json.dumps(result, indent=2, allow_nan=False)+"\n")
    passed = result.get("passed", result.get("artifact_validation_pass", False))
    print(json.dumps({"output": args.output, "status": result.get("status", "self_test"), "passed": passed,
                      "checks": len(result["checks"]), "failed_checks": sum(not x["pass"] for x in result["checks"])}))
    return 0 if passed else 2


if __name__ == "__main__":
    sys.exit(main())
