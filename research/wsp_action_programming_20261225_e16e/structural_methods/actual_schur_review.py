import os
for thread_variable in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[thread_variable] = "1"
import argparse
import copy
from fractions import Fraction
import gzip
import hashlib
import io
import json
from pathlib import Path
import resource
import signal
import sys
import time

import numpy


def require(condition, message):
    if not condition:
        raise ValueError(message)


def check_budget():
    if time.process_time() > 17.5:
        raise TimeoutError("Independent actual-Schur CPU allocation exhausted")


def interrupted(signum, frame):
    raise TimeoutError("Independent actual-Schur resource boundary")


def identity(payload):
    return {"bytes": len(payload), "sha256": hashlib.sha256(payload).hexdigest()}


def check_identity(observed, expected):
    require(all(observed[field] == expected[field] for field in ("bytes", "sha256")), "Artifact identity mismatch")


def read_payload(path, expected=None, limit=4194304):
    require(path.stat().st_size <= limit, "Artifact exceeds review read limit")
    payload = path.read_bytes()
    observed = identity(payload)
    if expected is not None:
        check_identity(observed, expected)
    return payload, observed


def read_document(path, expected=None):
    payload, observed = read_payload(path, expected)
    return json.loads(gzip.decompress(payload) if payload[:2] == b"\x1f\x8b" else payload), observed


def member_path(root, relative):
    relative_path = Path(relative)
    require(not relative_path.is_absolute() and ".." not in relative_path.parts, "Unsafe artifact path")
    resolved = (root / relative_path).resolve(strict=True)
    require(resolved.is_relative_to(root.resolve()), "Artifact leaves declared root")
    return resolved


def close_scalar(observed, expected, absolute=1e-12, relative=1e-8):
    return abs(observed - expected) <= absolute + relative * max(abs(observed), abs(expected))


def load_calibration(options, preflight, intent, progress):
    progress["phase"] = "pinned_original_checkpoint_and_H48"
    descriptor, descriptor_identity = read_document(options.inputs, intent["input_descriptor"])
    resolved_inputs = {name: (options.inputs.parent / value).resolve() for name, value in descriptor.items()}
    reference = resolved_inputs["reference"]
    reference_mapping = {}
    if reference.is_file():
        reference_document, unused_reference_identity = read_document(reference)
        reference_mapping = {name: (reference.parent / value).resolve() for name, value in reference_document.items()}
        reference = reference_mapping["reference"]
    scientific, scientific_identity = read_document(reference / "PROTOCOL.json")
    evaluation, evaluation_identity = read_document(reference / "EVALUATION_PROTOCOL.json")
    require(scientific_identity["sha256"] == preflight["scientific_protocol_sha256"], "Scientific protocol differs")
    require(evaluation_identity["sha256"] == preflight["evaluation_protocol_sha256"], "Evaluation protocol differs")
    dataset_root = reference_mapping.get("dataset_root", Path(scientific["dataset_root"]))
    dataset, dataset_identity = read_document(dataset_root / "DATASET.json", scientific["dataset"])
    require(len(dataset["cases"]) == 177, "Calibration world count differs")
    model_payload, model_identity = read_payload(resolved_inputs["model"])
    require(model_identity["sha256"] == intent["protocol"]["base_model_sha256"], "Original checkpoint differs")
    model = json.loads(gzip.decompress(model_payload))
    readout = numpy.asarray(model["network"]["w2"], dtype="<f8")
    require(readout.shape == (4, 48) and numpy.isfinite(readout).all(), "Readout shape or coefficients differ")
    rows, weights, feature_pins = [], [], []
    maximum_world_weight_error = Fraction()
    for case in dataset["cases"]:
        check_budget()
        payload, unused_identity = read_payload(member_path(dataset_root, case["features"]["file"]), case["features"])
        features = numpy.load(io.BytesIO(payload), allow_pickle=False)
        require(features.dtype == numpy.dtype("<f8") and features.ndim == 2 and features.shape[1] == 49, "Frozen feature shape or dtype differs")
        require(numpy.isfinite(features).all() and numpy.all(features[:, 48] == 1), "Invalid hidden features or bias column")
        rows.append(features[:, :48])
        row_weight = 1 / (177 * len(features))
        weights.append(numpy.full(len(features), row_weight))
        maximum_world_weight_error = max(maximum_world_weight_error, abs(Fraction(row_weight) * len(features) - Fraction(1, 177)))
        feature_pins.append(case["features"])
    hidden = numpy.vstack(rows)
    sample_weights = numpy.concatenate(weights)
    require(hidden.shape == (76984, 48) and numpy.all(sample_weights > 0), "Full calibration state count differs")
    require(abs(float(sample_weights.sum()) - 1) < 1e-14, "Calibration weights do not normalize numerically")
    return model, readout, hidden, sample_weights, {
        "input_descriptor": descriptor_identity, "scientific_protocol": scientific_identity,
        "evaluation_protocol": evaluation_identity, "dataset": dataset_identity, "base_model": model_identity,
        "cache_manifest": identity(json.dumps(feature_pins, sort_keys=True).encode()),
        "maximum_exact_world_weight_error": str(maximum_world_weight_error)}


def verify_plans(options, preflight, result, plans, readout, hidden, sample_weights, progress):
    progress["phase"] = "independent_QR_projection_and_exact_parameter_deltas"
    weighted_hidden = numpy.sqrt(sample_weights)[:, None] * hidden
    triangular = numpy.linalg.qr(weighted_hidden, mode="r")
    gram = hidden.T @ (sample_weights[:, None] * hidden)
    qr_gram_error = float(numpy.max(numpy.abs(triangular.T @ triangular - gram)))
    require(qr_gram_error <= 1e-12 and close_scalar(qr_gram_error, plans["QR_gram_maximum_error"]), "QR compression Gram check fails")
    singular_values = numpy.linalg.svd(triangular, compute_uv=False)
    require(numpy.allclose(singular_values, plans["full_hidden_numeric_singular_values"], rtol=1e-9, atol=1e-12), "Recorded full-feature spectrum differs")
    numerical_rank = int(numpy.count_nonzero(singular_values > 1e-12 * singular_values[0]))
    precision = None
    if numerical_rank == 48:
        triangular_inverse = numpy.linalg.solve(triangular, numpy.eye(48))
        precision = triangular_inverse @ triangular_inverse.T
    require(len(plans["plans"]) == 48 and [row["neuron"] for row in plans["plans"]] == list(range(48)), "Removal family changed")
    radius = Fraction(result["protocol_radius"])
    parameter_arrays, reports = {}, []
    for saved in plans["plans"]:
        check_budget()
        neuron = saved["neuron"]
        progress["plans_checked"] = neuron
        payload, parameter_identity = read_payload(member_path(options.run, saved["readout"]["file"]), saved["readout"])
        require(len(payload) == 4 * 48 * 8, "Frozen readout byte shape differs")
        changed = numpy.frombuffer(payload, dtype="<f8").reshape(4, 48)
        require(numpy.isfinite(changed).all() and numpy.all(changed[:, neuron] == 0), "Removed outgoing column is not exactly zero")
        retained = numpy.array([index for index in range(48) if index != neuron])
        delta = changed - readout
        exact_norm_squared = sum(((Fraction(float(after)) - Fraction(float(before))) ** 2
                                  for after, before in zip(changed.ravel(), readout.ravel(), strict=True)), Fraction())
        require(exact_norm_squared == Fraction(saved["exact_delta_norm_squared"]), "Exact installed-parameter norm differs")
        require(saved["inside_numeric_radius"] == (exact_norm_squared <= radius ** 2), "Radius feasibility differs")
        require(close_scalar(float(numpy.linalg.norm(delta)), saved["delta_norm"]), "Displayed rounded-delta norm differs")
        residual = hidden @ delta.T
        observed_error = float(numpy.sum(sample_weights[:, None] * residual * residual))
        maximum_error = float(numpy.max(numpy.abs(residual)))
        require(close_scalar(observed_error, saved["weighted_four_logit_error"]), "Full-H calibration loss differs")
        require(close_scalar(maximum_error, saved["maximum_logit_error"]), "Full-H maximum logit error differs")
        compressed_residual = triangular @ delta.T
        compressed_error = float(numpy.sum(compressed_residual * compressed_residual))
        require(close_scalar(observed_error, compressed_error), "QR compression changes the declared loss")
        retained_design = triangular[:, retained]
        removed_target = triangular[:, neuron:neuron + 1] @ readout[:, neuron:neuron + 1].T
        if precision is not None:
            coefficients = -precision[retained, neuron] / precision[neuron, neuron]
            independent_transfer = coefficients[:, None] * readout[:, neuron][None, :]
            predicted_error = float(numpy.dot(readout[:, neuron], readout[:, neuron]) / precision[neuron, neuron])
            retained_rank = 47
            method = "full-rank inverse-Gram leave-one-column identity from QR triangular inverse"
        else:
            independent_transfer, unused_residual, retained_rank, unused_singular_values = numpy.linalg.lstsq(retained_design, removed_target, rcond=1e-12)
            projected_residual = retained_design @ independent_transfer - removed_target
            predicted_error = float(numpy.sum(projected_residual * projected_residual))
            method = "singular fallback: independent truncated least-squares projection of compressed design"
        transfer_error = float(numpy.linalg.norm(delta[:, retained].T - independent_transfer))
        require(transfer_error <= 1e-8 * (1 + float(numpy.linalg.norm(independent_transfer))), "Frozen transfer differs from independent projection")
        require(saved["rank"] == int(retained_rank), "Reported retained numerical rank differs")
        require(close_scalar(predicted_error, observed_error) and close_scalar(predicted_error, saved["schur_prediction"]), "Independent Schur residual prediction differs")
        normal_residual = float(numpy.linalg.norm(retained_design.T @ compressed_residual))
        require(close_scalar(normal_residual, saved["normal_equation_residual"]), "Reported normal-equation residual differs")
        reinstalled = readout + delta
        roundtrip_words = int(numpy.count_nonzero(reinstalled.view("<u8") != changed.view("<u8")))
        parameter_arrays[neuron] = changed
        reports.append({"neuron": neuron, "parameter_identity": parameter_identity, "outgoing_column_zero": True,
                        "exact_delta_norm_squared": str(exact_norm_squared), "inside_numeric_radius": saved["inside_numeric_radius"],
                        "independent_calibration_four_logit_error": observed_error, "independent_maximum_logit_error": maximum_error,
                        "compressed_loss": compressed_error, "independent_Schur_prediction": predicted_error,
                        "saved_Schur_prediction": saved["schur_prediction"], "transfer_difference_norm": transfer_error,
                        "normal_equation_residual": normal_residual, "retained_numerical_rank": int(retained_rank),
                        "independent_method": method, "reinstallation_word_mismatches": roundtrip_words,
                        "reinstallation_maximum_absolute_difference": float(numpy.max(numpy.abs(reinstalled - changed)))})
    expected_selections = {"minimum_calibration_error": min(plans["plans"], key=lambda row: (row["weighted_four_logit_error"], row["neuron"]))["neuron"]}
    feasible = [row for row in plans["plans"] if row["inside_numeric_radius"]]
    if feasible:
        expected_selections["minimum_error_within_numeric_radius"] = min(feasible, key=lambda row: (row["weighted_four_logit_error"], row["neuron"]))["neuron"]
    require(plans["selections"] == expected_selections, "Diagnostic selection differs")
    return parameter_arrays, {"plans": reports, "selections": expected_selections,
                             "inside_numeric_radius_count": len(feasible), "QR_gram_maximum_error": qr_gram_error,
                             "full_feature_numerical_rank": numerical_rank, "minimum_singular_value": float(singular_values[-1]),
                             "maximum_singular_value": float(singular_values[0]),
                             "rank_is_numerical_not_exact_dyadic_proof": True}


def verify_probe(options, preflight, result, plans, parameter_arrays, model, readout, hidden, sample_weights, progress):
    progress["phase"] = "frozen_control_models_and_saved_probe_aggregates"
    probe, probe_identity = read_document(options.run / "PROBE_INTENT.json", preflight["probe_intent"])
    fresh_result, unused_identity = read_document(options.fresh / "RESULT.json", preflight["fresh2_RESULT"])
    manifest_pin = fresh_result["saved_manifests"]["ALL_ACTIONS_BEFORE_INDEPENDENT_PMFS.json"]
    manifest, manifest_identity = read_document(options.fresh / "ALL_ACTIONS_BEFORE_INDEPENDENT_PMFS.json", manifest_pin)
    expected_cases = [case for domain in ("iid", "ood") for case in [entry for entry in manifest["cases"] if entry["split"] == domain][:16]]
    require(len(expected_cases) == 32 and probe["cases"] == expected_cases, "Deterministic exposed stress cohort differs")
    require(probe["selected_plans"] == result["plans"] and probe["fresh_manifest"] == manifest_identity, "Probe source pins differ")
    require(result["probe"]["preexisting_fresh_manifest_identity"] == manifest_identity, "Reported fresh manifest differs")
    require(result["probe"]["outcomes_used_for_reselection"] is False, "Shift outcome selection differs")
    state_count = sum(case["states"] for case in expected_cases)
    expected_labels = [selection + "__" + variant for selection in plans["selections"] for variant in ("compensated", "uncompensated", "permuted")]
    require(set(probe["labels"]) == set(expected_labels) == set(result["probe"]["labels"]), "Probe label family differs")
    require(result["counts"]["original_Actor_predict_calls"] == state_count, "Reported baseline Actor counter differs")
    require(result["counts"]["modified_Actor_predict_calls"] == state_count * len(expected_labels), "Reported modified Actor counter differs")
    require(result["counts"]["probe_worlds"] == result["probe"]["worlds"] == 32, "Reported probe worlds differ")
    reports = {}
    for selection, neuron in plans["selections"].items():
        check_budget()
        retained = [index for index in range(48) if index != neuron]
        frozen_plan = parameter_arrays[neuron]
        rounded_delta = frozen_plan - readout
        compensated = readout + rounded_delta
        uncompensated = readout.copy()
        uncompensated[:, neuron] = 0
        permuted = uncompensated.copy()
        permuted[:, retained] += numpy.roll(rounded_delta[:, retained], 1, axis=1)
        for variant, candidate in (("compensated", compensated), ("uncompensated", uncompensated), ("permuted", permuted)):
            label = selection + "__" + variant
            saved = result["probe"]["labels"][label]
            require(numpy.all(candidate[:, neuron] == 0), "A control changed the removed zero column")
            changed_model = copy.deepcopy(model)
            changed_model["network"]["w2"] = candidate.tolist()
            model_identity = identity(json.dumps(changed_model, sort_keys=True).encode())
            require(model_identity["sha256"] == saved["changed_model_sha256"], "Actually probed model identity differs")
            require(saved["neuron"] == neuron and saved["states"] == state_count, "Saved control state count differs")
            require(isinstance(saved["action_changes"], int) and 0 <= saved["action_changes"] <= state_count, "Invalid action-change aggregate")
            require(all(numpy.isfinite(saved[field]) and saved[field] >= 0 for field in ("equal_world_logit_MSE", "maximum_logit_error")), "Invalid probe logit aggregate")
            require(saved["equal_world_logit_MSE"] <= 4 * saved["maximum_logit_error"] ** 2 + 1e-12, "Saved probe loss exceeds its maximum-error envelope")
            calibration_residual = hidden @ (candidate - readout).T
            calibration_error = float(numpy.sum(sample_weights[:, None] * calibration_residual * calibration_residual))
            reports[label] = {"neuron": neuron, "changed_model_identity": model_identity,
                              "calibration_four_logit_error_recomputed": calibration_error,
                              "reported_stress_action_changes": saved["action_changes"], "reported_stress_states": state_count,
                              "reported_stress_equal_world_four_logit_squared_error": saved["equal_world_logit_MSE"],
                              "reported_stress_maximum_logit_error": saved["maximum_logit_error"],
                              "frozen_plan_equal_probed_readout": bool(numpy.array_equal(candidate.view("<u8"), frozen_plan.view("<u8"))) if variant == "compensated" else None,
                              "actual_stress_forwards_independently_replayed": False}
    return {"probe_INTENT_identity": probe_identity, "fresh_manifest_identity": manifest_identity,
            "worlds": 32, "states": state_count, "labels": reports,
            "negative_controls_reconstructed": True, "probe_metrics_verification": "Pinned aggregate identities, family, counters, model construction and necessary numerical envelopes only; no per-state outputs were saved for independent stress metric replay"}


def analyze(options, progress):
    preflight, preflight_identity = read_document(options.preflight)
    check_identity(identity(Path(__file__).read_bytes()), preflight["verifier_source"])
    intent, intent_identity = read_document(options.run / "INTENT.json", preflight["INTENT"])
    require(intent["sources"] == preflight["executed_source_identities"] and intent["protocol"] == preflight["protocol"], "Executed source or protocol differs")
    require(intent["before_calibration"] is True and intent["already_exposed_fresh2_aggregate_results"] is True, "Declared calibration/probe scope differs")
    result, result_identity = read_document(options.run / "RESULT.private.json")
    require(result["completed"] is True and result["production_adoption"] is False, "Actual-Schur run incomplete or production scope changed")
    require(result["new_worlds"] == result["new_PMFS"] == result["new_gradient_steps"] == 0, "Run scope changed")
    require(result["exact_redundancy_proven"] is False and result["useful_new_behavior_written"] is False and result["freed_slot_production_admitted"] is False, "Reported claim boundaries changed")
    plans, plans_identity = read_document(options.run / "PLANS_BEFORE_SHIFT.json", result["plans"])
    require(plans == result["calibration"] and plans["selection_before_shift_probe"] is True, "Frozen plan copy differs")
    require(plans["calibration_worlds"] == 177 and plans["calibration_states"] == 76984, "Calibration scope differs")
    model, readout, hidden, weights, calibration_identities = load_calibration(options, preflight, intent, progress)
    require(plans["cache_manifest"] == calibration_identities["cache_manifest"], "Calibration feature pin stream differs")
    result["protocol_radius"] = intent["protocol"]["radius"]
    parameter_arrays, plan_review = verify_plans(options, preflight, result, plans, readout, hidden, weights, progress)
    probe_review = verify_probe(options, preflight, result, plans, parameter_arrays, model, readout, hidden, weights, progress)
    read_payload(options.run / "RESULT.private.json", result_identity)
    read_payload(options.run / "PLANS_BEFORE_SHIFT.json", plans_identity)
    progress["phase"] = "complete"
    return {"schema": "actual-schur-independent-review-v1", "completed": True, "plan_review": plan_review,
            "probe_review": probe_review, "calibration_worlds": 177, "calibration_states": 76984,
            "identities": {"preflight": preflight_identity, "INTENT": intent_identity, "RESULT": result_identity,
                           "PLANS": plans_identity, "calibration": calibration_identities},
            "source_core_or_Actor_imported": False, "original_files_modified": False,
            "new_Actor_calls": 0, "new_worlds": 0, "new_training_steps": 0, "new_PMFS": 0,
            "coordinate_scope": "Separate4x48=192 outgoing parameters, not159 continuation-only parameters",
            "limitations": ["Floating-point numerical verification, not exact redundancy or exact-rank proof",
                            "Radius selection is over48 frozen unconstrained absorption plans, not all feasible192-dimensional programs",
                            "Protected calibration uses76984 observed activation rows and is not data-free",
                            "Outgoing zeros do not establish useful new detector response, protected-domain capacity, action invariance or quality admission",
                            "Fresh-v2 stress worlds and outcomes were already exposed; no holdout claim",
                            "Probe action/error aggregates cannot be independently reproduced without unsaved per-state outputs or forbidden new Actor calls",
                            "ndu_ray_search/PROTOCOL.json remains outside the executed source pin list; current dependency identity is separately recorded"]}


def main():
    parser = argparse.ArgumentParser(description="Bounded independent actual-Schur arithmetic and saved-evidence review; no Actor or root source imports; stdout only.")
    parser.add_argument("--run", type=Path, required=True)
    parser.add_argument("--inputs", type=Path, required=True)
    parser.add_argument("--fresh", type=Path, required=True)
    parser.add_argument("--preflight", type=Path, required=True)
    options = parser.parse_args()
    resource.setrlimit(resource.RLIMIT_CPU, (18, 19))
    resource.setrlimit(resource.RLIMIT_AS, (1073741824, 1073741824))
    signal.signal(signal.SIGXCPU, interrupted)
    signal.signal(signal.SIGALRM, interrupted)
    signal.alarm(60)
    progress = {"phase": "load_frozen_source_contract"}
    started = time.process_time()
    try:
        output = analyze(options, progress)
    except Exception as error:
        output = {"schema": "actual-schur-independent-review-v1", "completed": False,
                  "error_type": type(error).__name__, "error": str(error), "progress": progress,
                  "original_files_modified": False, "new_Actor_calls": 0, "new_worlds": 0}
    finally:
        signal.alarm(0)
    output["analysis_CPU_seconds"] = time.process_time() - started
    output["process_CPU_seconds"] = time.process_time()
    output["verifier_source"] = identity(Path(__file__).read_bytes())
    print(json.dumps(output, ensure_ascii=False, sort_keys=True, indent=2))
    return 0 if output["completed"] else 1


if __name__ == "__main__":
    sys.exit(main())
