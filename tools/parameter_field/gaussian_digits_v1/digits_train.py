"""One train/validation selection pass; this module never requests test rows."""
import hashlib
import json
import joblib
import numpy as np
from scipy.spatial.distance import pdist
from sklearn.decomposition import PCA
from digits_io import (Timer, identity, measured, observed_environment,
                       parse_selected_rows, write_bytes, write_json)
from digits_models import (METHODS, SvdCounter, audit_candidate, calibrate,
                           fit_candidate, grid, metrics, scores, selection_key)


def save_model(run, method, model):
    if method == "shared_field":
        name = "selected_field.json"
        artifact = write_bytes(run / name, (model.to_json() + "\n").encode())
    elif method == "rbf_svc":
        name = "selected_rbf_svc.joblib"
        with (run / name).open("xb") as handle:
            joblib.dump(model, handle, compress=3)
        artifact = identity(run / name)
    else:
        name = "selected_" + method + ".json"
        values = {key: value.tolist() if isinstance(value, np.ndarray) else value
                  for key, value in model.items()}
        artifact = write_json(run / name, {"method": method, "parameters": values})
    return name, artifact


def _sum_cost(rows, key):
    return {unit: sum(row[key][unit] for row in rows)
            for unit in ("wall_seconds", "process_cpu_seconds")}


def train_validate(run, prepared, protocol, split, field_module, budget):
    environment = observed_environment()
    stage_costs = {}
    train_rows, validation_rows = split["row_ids"]["train"], split["row_ids"]["validation"]
    loaded, stage_costs["data"] = measured(lambda: parse_selected_rows(
        run, protocol, train_rows + validation_rows))
    pixels, labels, data_access = loaded
    n_train = len(train_rows)
    train_labels, validation_labels = labels[:n_train], labels[n_train:]
    if sorted(np.unique(train_labels).tolist()) != protocol["dataset"]["classes"]:
        raise ValueError("training classes differ from public class domain")
    target = np.eye(10, dtype=np.float64)[train_labels]
    encoder = PCA(n_components=protocol["encoder"]["pca_components"],
                  svd_solver=protocol["encoder"]["pca_svd_solver"],
                  whiten=protocol["encoder"]["whiten"])
    with SvdCounter() as pca_counter:
        _, stage_costs["encoder_fit"] = measured(lambda: encoder.fit(
            pixels[:n_train] / protocol["encoder"]["pixel_divisor"]))
    encoded, stage_costs["encoder_apply"] = measured(lambda: (
        (pixels / protocol["encoder"]["pixel_divisor"]) - encoder.mean_) @ encoder.components_.T)
    z_train, z_validation = encoded[:n_train], encoded[n_train:]
    if not np.isfinite(encoded).all():
        raise ValueError("encoder produced nonfinite values")
    budget.check()
    serialization_timer = Timer()
    artifacts = {"encoder.json": write_json(run / "encoder.json", {
        "schema": "hepta.digits.pca32.encoder.v1", "fit_rows": "train only",
        "input_pixel_divisor": protocol["encoder"]["pixel_divisor"],
        "dtype": "float64", "whiten": False, "mean": encoder.mean_.tolist(),
        "components": encoder.components_.tolist(), "singular_values": encoder.singular_values_.tolist(),
        "apply_formula": protocol["encoder"]["apply_formula"], "svd_calls": pca_counter.counts})}
    stage_costs["encoder_serialization"] = serialization_timer.elapsed()
    center_timer = Timer()
    center_domain = protocol["centers"]["domain"].encode()
    source_digest = bytes.fromhex(protocol["dataset"]["sha256"])
    ordered_rows = sorted(train_rows, key=lambda row_id: hashlib.sha256(
        center_domain + source_digest + row_id.to_bytes(4, "little")).digest())
    center_rows = ordered_rows[:max(protocol["centers"]["counts"])]
    position = {row_id: index for index, row_id in enumerate(train_rows)}
    centers = z_train[[position[row_id] for row_id in center_rows]]
    distances = pdist(centers, metric="euclidean")
    positive = distances[distances > 0]
    if not len(positive):
        raise ValueError("all center distances vanish")
    scale = float(np.median(positive))
    stage_costs["centers"] = center_timer.elapsed()
    artifacts["GEOMETRY.json"] = write_json(run / "GEOMETRY.json", {
        "center_row_ids": center_rows, "d_med_euclidean": scale,
        "positive_pair_distances": len(positive), "total_pair_distances": len(distances),
        "source_rows": "train only", "labels_used_for_centers": False})
    winners, rows, total_counts = {}, [], {key: 0 for key in pca_counter.counts}
    with (run / "candidate_progress.jsonl").open("x", encoding="utf-8") as log:
        for index, (method, parameters) in enumerate(grid(protocol)):
            row = {"index": index, "method": method, "parameters": parameters}
            candidate_timer = Timer()
            try:
                with SvdCounter() as counter:
                    fitted, row["fit_cost"] = measured(lambda: fit_candidate(
                        method, parameters, protocol, z_train, target, train_labels,
                        centers, scale, field_module))
                model, row["fit_report"] = fitted
                row["svd_calls"] = dict(counter.counts)
                for key, value in counter.counts.items():
                    total_counts[key] += value
                budget.check()
                row["audit"], row["audit_cost"] = measured(lambda: audit_candidate(
                    method, model, parameters, protocol, z_train, target))
                raw_scores, row["validation_cost"] = measured(lambda: scores(method, model, z_validation))
                correct = int(np.sum(np.argmax(raw_scores, axis=1) == validation_labels))
                row.update(status="complete", validation_correct=correct,
                           validation_rows=len(validation_labels), validation_accuracy=correct / len(validation_labels))
                key = selection_key(method, parameters, correct)
                if method not in winners or key < winners[method]["key"]:
                    winners[method] = {"key": key, "model": model, "scores": raw_scores,
                                       "row": row, "parameters": parameters}
                budget.check()
            except Exception as error:
                row.update(status="failed", error_type=type(error).__name__, error=str(error),
                           candidate_cost_before_failure=candidate_timer.elapsed())
                if "counter" in locals():
                    row["svd_calls"] = dict(counter.counts)
                log.write(json.dumps(row, sort_keys=True, allow_nan=False) + "\n")
                log.flush()
                raise
            rows.append(row)
            log.write(json.dumps(row, sort_keys=True, allow_nan=False) + "\n")
            log.flush()
            if index + 1 in (48, 54, 70, 118):
                print(json.dumps({"stage": "train_validate", "completed_fits": index + 1,
                                  "method_completed": method, "test_labels_parsed": 0}), flush=True)
    if len(rows) != 118 or total_counts["numpy_completed"] != 102 or total_counts["scipy_completed"] != 0:
        raise ValueError("actual model fit/decomposition counts differ from protocol")
    if pca_counter.counts["numpy_completed"] + pca_counter.counts["scipy_completed"] != 1:
        raise ValueError("actual PCA decomposition count differs from protocol")
    serialize_timer = Timer()
    artifacts["all_candidates.json"] = write_json(run / "all_candidates.json", rows)
    artifacts["shared_field_48_candidates.json"] = write_json(
        run / "shared_field_48_candidates.json", [row for row in rows if row["method"] == "shared_field"])
    artifacts["candidate_progress.jsonl"] = identity(run / "candidate_progress.jsonl")
    selected = {}
    calibration_costs = {}
    validation_arrays = {"row_ids": np.asarray(validation_rows), "labels": validation_labels}
    for method in METHODS:
        winner = winners[method]
        calibrated, calibration_costs[method] = measured(lambda: calibrate(
            winner["scores"], validation_labels, protocol["decoder"]["temperature_grid"]))
        temperature, temperature_rows = calibrated
        metric, prediction, probabilities = metrics(winner["scores"], validation_labels, temperature)
        name, model_identity = save_model(run, method, winner["model"])
        artifacts[name] = model_identity
        selected[method] = {"candidate_index": winner["row"]["index"], "parameters": winner["parameters"],
                            "model_artifact": name, "temperature": temperature,
                            "temperature_grid": temperature_rows, "validation": metric}
        validation_arrays[method + "_scores"] = winner["scores"]
        validation_arrays[method + "_predictions"] = prediction
        validation_arrays[method + "_probabilities"] = probabilities
    with (run / "selected_validation_arrays.npz").open("xb") as handle:
        np.savez_compressed(handle, **validation_arrays)
    artifacts["selected_validation_arrays.npz"] = identity(run / "selected_validation_arrays.npz")
    priority = ("rbf_svc", "unnormalized_rbf", "linear_ridge")
    strongest = min(priority, key=lambda method: (-selected[method]["validation"]["correct"], priority.index(method)))
    stage_costs["selection_calibration_serialization_inclusive"] = serialize_timer.elapsed()
    stage_costs["calibration_nested"] = calibration_costs
    counts = {"logical_model_fits": len(rows), "model_svd_calls": total_counts,
              "pca_svd_calls": pca_counter.counts, "svc_fits": 16, "temperature_evaluations": 28,
              "train_labels_parsed": n_train, "validation_labels_parsed": len(validation_rows),
              "test_labels_parsed": 0, "test_evaluations": 0, "train_validation_refits": 0}
    manifest = {"schema": "hepta.gaussian-field.digits.candidates.v1", "status": "complete_train_validate",
                "prepared_receipt": identity(run / "PREPARED.json"),
                "protocol": identity(run / "protocol.json"), "split": identity(run / "split.json"),
                "field_source": protocol["field_source"], "runner_commit": prepared["runner_commit"],
                "artifacts": artifacts, "selected": selected, "strongest_validation_baseline": strongest,
                "counts": counts, "numerical_gates_passed": True,
                "probability_is_decoder_not_claimed_same_bsde": True,
                "test_labels_parsed_before_freeze": 0}
    candidate_identity = write_json(run / "CANDIDATES.json", manifest)
    budget.check()
    optimization = {
        "shared_field": {"direct_svd_fits": 48, "neural_backward_calls": 0, "gradient_optimizer_steps": 0},
        "linear_ridge": {"direct_svd_fits": 6}, "unnormalized_rbf": {"direct_svd_fits": 48},
        "rbf_svc": {"libsvm_fits": 16, "pairwise_iterations_total": sum(sum(row["fit_report"]["pairwise_iterations"])
                    for row in rows if row["method"] == "rbf_svc"),
                    "iterations_are_not_neural_backpropagation": True}}
    return {"schema": "hepta.gaussian-field.digits.train-result.v1", "status": "complete",
            "candidate_manifest": candidate_identity, "counts": counts, "data_access": data_access,
            "environment": environment, "stage_costs": stage_costs,
            "per_method_costs": {method: {key: _sum_cost([row for row in rows if row["method"] == method], key)
                                        for key in ("fit_cost", "audit_cost", "validation_cost")} for method in METHODS},
            "optimization_accounting": optimization,
            "cost_scope": "wall/process CPU; disjoint per-candidate costs, nested stage totals labeled; no money estimate",
            "numeric_repeat_runs": 0, "candidate_selection_runs": 1,
            "selected": selected, "strongest_validation_baseline": strongest}
