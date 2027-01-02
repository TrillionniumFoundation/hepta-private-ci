"""A single frozen-candidate test evaluation; no fit or parameter selection."""
import csv
import joblib
import numpy as np
from digits_io import (Timer, identity, measured, observed_environment,
                       parse_selected_rows, read_json, require_identity, write_json)
from digits_models import METHODS, metrics, scores


def load_model(run, method, selected, field_module):
    path = run / selected["model_artifact"]
    if method == "shared_field":
        return field_module.GaussianField.from_json(path.read_text())
    if method == "rbf_svc":
        # Only our own generated joblib, checked against the explicitly pinned manifest.
        return joblib.load(path)
    artifact = read_json(path)
    if artifact["method"] != method:
        raise ValueError("baseline model kind differs")
    return {key: np.asarray(value, dtype=np.float64) if isinstance(value, list) else value
            for key, value in artifact["parameters"].items()}


def preflight(run, protocol, expected_candidate, expected_protocol):
    actual = identity(run / "CANDIDATES.json")
    if actual["sha256"] != expected_candidate:
        raise ValueError("candidate manifest differs from explicit final-evaluation identity")
    if identity(run / "protocol.json")["sha256"] != expected_protocol:
        raise ValueError("protocol differs from explicit final-evaluation identity")
    candidate = read_json(run / "CANDIDATES.json")
    require_identity(run / "protocol.json", candidate["protocol"])
    require_identity(run / "split.json", candidate["split"])
    require_identity(run / "PREPARED.json", candidate["prepared_receipt"])
    if candidate["field_source"] != protocol["field_source"]:
        raise ValueError("field source identity differs")
    train = read_json(run / "TRAIN_RESULT.json")
    if train["status"] != "complete" or train["candidate_manifest"] != actual:
        raise ValueError("a complete matching training stage is required")
    if candidate["status"] != "complete_train_validate" or candidate["counts"]["test_labels_parsed"] != 0:
        raise ValueError("candidate stage is incomplete or already used test labels")
    for relative, expected in candidate["artifacts"].items():
        path = (run / relative).resolve()
        if not path.is_relative_to(run):
            raise ValueError("candidate artifact escapes its run directory")
        require_identity(path, expected)
    return candidate


def paired_bootstrap(candidate_correct, baseline_correct, options):
    difference = candidate_correct.astype(np.int64) - baseline_correct.astype(np.int64)
    generator = np.random.Generator(np.random.PCG64(options["seed"]))
    indices = generator.integers(0, len(difference), size=(options["replicates"], len(difference)), dtype=np.int64)
    means = np.mean(difference[indices], axis=1)
    lower, upper = np.quantile(means, [0.025, 0.975], method=options["quantile_method"])
    return {"accuracy_delta_candidate_minus_baseline": float(np.mean(difference)),
            "percentile95_lower": float(lower), "percentile95_upper": float(upper),
            "candidate_only_correct": int(np.sum(candidate_correct & ~baseline_correct)),
            "baseline_only_correct": int(np.sum(~candidate_correct & baseline_correct)),
            "both_correct": int(np.sum(candidate_correct & baseline_correct)),
            "both_incorrect": int(np.sum(~candidate_correct & ~baseline_correct)),
            "options": options}, means


def evaluate_test(run, protocol, split, field_module, budget, expected_candidate,
                  expected_protocol, command):
    candidate = preflight(run, protocol, expected_candidate, expected_protocol)
    environment = observed_environment()
    # Create-only marker is written after every identity check and before any test label is decoded.
    write_json(run / "TEST_STARTED.json", {
        "schema": "hepta.gaussian-field.digits.test-start.v1", "command": command,
        "expected_candidate_sha256": expected_candidate, "expected_protocol_sha256": expected_protocol,
        "test_labels_parsed_before_marker": 0, "test_evaluations_per_run_allowed": 1})
    stage_costs = {}
    selected = candidate["selected"]
    models, stage_costs["model_load"] = measured(lambda: {
        method: load_model(run, method, selected[method], field_module) for method in METHODS})
    encoder = read_json(run / "encoder.json")
    loaded, stage_costs["data"] = measured(lambda: parse_selected_rows(run, protocol, split["row_ids"]["test"]))
    pixels, labels, data_access = loaded
    encoded, stage_costs["encoder_apply"] = measured(lambda: (
        pixels / encoder["input_pixel_divisor"] - np.asarray(encoder["mean"], dtype=np.float64))
        @ np.asarray(encoder["components"], dtype=np.float64).T)
    if not np.isfinite(encoded).all():
        raise ValueError("nonfinite test encoding")
    results, arrays, predictions = {}, {"row_ids": np.asarray(split["row_ids"]["test"]), "labels": labels}, {}
    stage_costs["test_prediction"], stage_costs["test_scoring"] = {}, {}
    for method in METHODS:
        raw_scores, stage_costs["test_prediction"][method] = measured(lambda: scores(method, models[method], encoded))
        evaluated, stage_costs["test_scoring"][method] = measured(lambda: metrics(
            raw_scores, labels, selected[method]["temperature"]))
        metric, prediction, probabilities = evaluated
        results[method] = {**metric, "temperature_frozen_on_validation": selected[method]["temperature"],
                           "candidate_index": selected[method]["candidate_index"]}
        arrays[method + "_scores"] = raw_scores
        arrays[method + "_predictions"] = prediction
        arrays[method + "_probabilities"] = probabilities
        predictions[method] = prediction
        budget.check()
    baseline = candidate["strongest_validation_baseline"]
    bootstrapped, stage_costs["bootstrap"] = measured(lambda: paired_bootstrap(
        predictions["shared_field"] == labels, predictions[baseline] == labels, protocol["evaluation"]["bootstrap"]))
    paired, bootstrap_means = bootstrapped
    paired["baseline_selected_using_validation_only"] = baseline
    margin = protocol["evaluation"]["noninferiority_margin_accuracy"]
    numerical_passed = bool(candidate["numerical_gates_passed"])
    paired["noninferiority_margin_accuracy"] = margin
    paired["noninferiority_gate_passed"] = paired["percentile95_lower"] >= -margin
    serialization_timer = Timer()
    artifacts = {}
    with (run / "test_arrays.npz").open("xb") as handle:
        np.savez_compressed(handle, **arrays)
    artifacts["test_arrays.npz"] = identity(run / "test_arrays.npz")
    with (run / "paired_bootstrap_deltas.npy").open("xb") as handle:
        np.save(handle, bootstrap_means, allow_pickle=False)
    artifacts["paired_bootstrap_deltas.npy"] = identity(run / "paired_bootstrap_deltas.npy")
    with (run / "test_predictions.csv").open("x", encoding="utf-8", newline="") as handle:
        columns = ["row_id", "true_label"] + list(METHODS)
        writer = csv.DictWriter(handle, fieldnames=columns)
        writer.writeheader()
        for index, row_id in enumerate(split["row_ids"]["test"]):
            writer.writerow({"row_id": row_id, "true_label": int(labels[index]),
                **{method: int(predictions[method][index]) for method in METHODS}})
    artifacts["test_predictions.csv"] = identity(run / "test_predictions.csv")
    stage_costs["serialization"] = serialization_timer.elapsed()
    budget.check()
    return {"schema": "hepta.gaussian-field.digits.test-result.v1", "status": "complete",
            "candidate_manifest": identity(run / "CANDIDATES.json"), "protocol": identity(run / "protocol.json"),
            "metrics": results, "paired_accuracy": paired, "numerical_gates_passed": numerical_passed,
            "bounded_test_acceptance_passed": numerical_passed and paired["noninferiority_gate_passed"],
            "acceptance_scope": "one fixed real-image sample holdout; no general superiority, large-model, writer/OOD, or PoN qualification claim",
            "artifacts": artifacts, "data_access": data_access, "environment": environment,
            "stage_costs": stage_costs, "counts": {"test_rows": len(labels), "test_labels_parsed": len(labels),
                "test_evaluation_invocations": 1, "model_prediction_calls": len(METHODS),
                "model_fits": 0, "temperature_selection_calls": 0, "test_guided_parameter_changes": 0},
            "test_labels_used_for_selection": False, "refit_after_test": False}
