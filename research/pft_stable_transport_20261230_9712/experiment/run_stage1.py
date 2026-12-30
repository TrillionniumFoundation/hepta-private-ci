"""Fit and select frozen repair candidates without accessing official test data."""

import argparse
import hashlib
import json
from pathlib import Path
import time

from experiment_common import (HERE, arrays_sha256, center, centered_field,
    distribution_metrics, extract_features, fetch_blob, file_sha256, fit_head,
    log_probabilities, np, partitions, preprocess, process_cost, read_images,
    read_labels, utc_now, verify_sources, versions, write_json)
from hcsn_numpy import block, make_parameters, perturb
from qualification_reference import block_reference, small_block_fixture_v1


def qualify():
    fixture = small_block_fixture_v1()
    reference = block_reference(fixture, substeps=512)
    actual = block(fixture["inputs"], fixture["weights"], layers=fixture["layers"],
                   initial_boundary=fixture["initial_boundary"], initial_ready=fixture["initial_ready"])
    errors = {name: float(np.max(np.abs(actual[name] - reference[name])))
              for name in ("hidden", "boundary", "ready")}
    if max(errors.values()) > 1e-11:
        raise RuntimeError("The unchanged HCSN port failed its fixed RK4 qualification")
    return {"rk4_max_errors": errors, "native_torch_checked_this_run": False}


def select(candidates, anchor_count=None):
    eligible = [row for row in candidates if row["status"] == "ok"
                and row["eligible_for_repair_selection"]
                and (anchor_count is None or row.get("anchors") in (None, anchor_count))]
    return min(eligible, key=lambda row: (round(row["calibration"]["selection_score"], 12),
               round(row["centered_update_norm"], 12), row["id"]))["id"]


def run_seed(seed, inputs, labels, protocol, output):
    from frozen_solver.stable_transport import stable_transport_readout
    from frozen_solver.transported_readout import transport_readout

    started = time.perf_counter()
    base_params = make_parameters(seed)
    changed_params = perturb(base_params, seed)
    feature_started = time.perf_counter()
    old = extract_features(inputs, base_params)
    new = extract_features(inputs, changed_params)
    feature_seconds = time.perf_counter() - feature_started
    old_fit, old_protect, old_cal = old[:2000], old[2000:2400], old[2400:]
    new_fit, new_protect, new_cal = new[:2000], new[2000:2400], new[2400:]
    fit_started = time.perf_counter()
    w0 = fit_head(old_fit, labels)
    fit_seconds = time.perf_counter() - fit_started
    norm0 = float(np.linalg.norm(centered_field(w0)))
    reference_lp = log_probabilities(old_cal, w0)
    protected_scores = center(old_protect @ w0.T)
    payload = {"base__" + k: v for k, v in base_params.items()}
    payload.update({"changed__" + k: v for k, v in changed_params.items()})
    spectral, rows = {}, []
    for count in (32, 400):
        singular = np.linalg.svd(new_protect[:count], compute_uv=False)
        cutoff = max(count, new_protect.shape[1]) * np.finfo(np.float64).eps * singular[0]
        spectral[str(count)] = {"singular_values": singular.tolist(),
            "rank_at_default_cutoff": int(np.count_nonzero(singular > cutoff)),
            "cutoff": float(cutoff), "normalized_smallest_singular": float(singular[-1] / np.sqrt(count)),
            "condition": float(singular[0] / singular[-1]) if singular[-1] > 0 else None}
    for specification in protocol["candidates"]:
        row = dict(specification)
        solve_started = time.perf_counter()
        try:
            count = row.get("anchors", 0)
            diagnostics, ridge, radius = {}, None, None
            if row["method"] in ("original_ridge_head", "unchanged_head"):
                field = w0.copy()
            elif row["method"] == "supervised_refit":
                field = fit_head(new_fit, labels)
            elif row["method"] == "legacy_transport":
                solved = transport_readout(old_protect[:count], new_protect[:count], w0,
                    require_consistent=row["require_consistent"], atol=1e-9, rtol=1e-9)
                field, diagnostics = solved.field, solved.diagnostics
            elif row["method"] == "stable_transport":
                scale = float(np.sum(new_protect[:count] ** 2) / (count * new_protect.shape[1]))
                ridge = row["ridge_multiplier"] * scale
                radius = None if row["radius_fraction"] is None else row["radius_fraction"] * norm0
                solved = stable_transport_readout(old_protect[:count], new_protect[:count], w0,
                    ridge=ridge, radius=radius, row_weights=None, feature_metric=None, storage_dtype="float64")
                field, diagnostics = solved.field, solved.diagnostics
            else:
                raise RuntimeError("Unknown frozen candidate method")
            solve_seconds = time.perf_counter() - solve_started
            if field.shape != (10, 33) or not np.isfinite(field).all():
                raise RuntimeError("Candidate returned invalid or nonfinite readout")
            delta = field - w0
            update_norm = float(np.linalg.norm(centered_field(delta)))
            if not np.isfinite(update_norm):
                raise RuntimeError("Candidate update norm is nonfinite")
            if radius is not None and update_norm > radius + 1e-8 + 1e-9 * radius:
                raise RuntimeError("Stored candidate exceeds its frozen update budget")
            cal_hidden = old_cal if row["body"] == "base" else new_cal
            protect_hidden = old_protect if row["body"] == "base" else new_protect
            cal_metrics = distribution_metrics(reference_lp, log_probabilities(cal_hidden, field))
            residual = center(protect_hidden @ field.T) - protected_scores
            row.update(status="ok", solver=diagnostics, ridge_used=ridge, radius_used=radius,
                solve_wall_seconds=solve_seconds, calibration=cal_metrics,
                centered_update_norm=update_norm, full_update_norm=float(np.linalg.norm(delta)),
                update_to_base_centered_norm_ratio=(update_norm / norm0 if norm0 > 0 else
                                                    0.0 if update_norm == 0 else None),
                class_common_update_max_abs=float(np.abs(delta.mean(axis=0)).max()),
                all400_protection_max_abs=float(np.abs(residual).max()),
                all400_protection_rms=float(np.sqrt(np.mean(residual ** 2))),
                head_key="head__" + row["id"], head_sha256=arrays_sha256({"field": field}),
                information={"common_training_label_dependency": 2000,
                    "additional_supervised_label_uses": 2000 if row["method"] == "supervised_refit" else 0,
                    "solver_paired_anchor_rows": count, "calibration_input_pairs": 1000,
                    "true_protection_or_calibration_labels_used": 0,
                    "shared_all400_diagnostic_not_used_for_selection": True})
            payload[row["head_key"]] = field
        except (ValueError, RuntimeError, np.linalg.LinAlgError, FloatingPointError) as error:
            row.update(status="failed", error_type=type(error).__name__, error=str(error),
                       solve_wall_seconds=time.perf_counter() - solve_started)
        rows.append(row)
    selected = {"anchors_32": select(rows, 32), "anchors_400": select(rows, 400), "global": select(rows)}
    checkpoint = output / f"checkpoint_seed_{seed}.npz"
    np.savez_compressed(checkpoint, **payload)
    report = {"seed": seed, "created_at_utc": utc_now(), "selected_ids": selected,
        "candidate_count": len(rows), "candidates": rows, "spectral": spectral,
        "base_centered_head_norm": norm0, "base_parameter_sha256": arrays_sha256(base_params),
        "changed_parameter_sha256": arrays_sha256(changed_params),
        "old_features_sha256": arrays_sha256({"features": old}),
        "new_features_sha256": arrays_sha256({"features": new}),
        "checkpoint": checkpoint.name, "checkpoint_sha256": file_sha256(checkpoint),
        "cost": {"wall_seconds": time.perf_counter() - started, "paired_feature_wall_seconds": feature_seconds,
            "original_head_fit_seconds": fit_seconds, "body_forward_rows": 6800,
            "old_body_forward_rows": 3400, "new_body_forward_rows": 3400,
            "distinct_training_labels": 2000, "head_fit_label_uses_including_refit": 4000,
            "note": "Shared features and calibration evaluations serve all fixed comparators; 32-anchor solves do not imply that the whole study accesses only 32 examples."}}
    report_path = output / f"stage1_seed_{seed}.json"
    write_json(report_path, report)
    print(json.dumps({"stage": 1, "seed": seed, "selected_ids": selected,
                      "completed_candidates": sum(x["status"] == "ok" for x in rows)}), flush=True)
    return {"seed": seed, "report": report_path.name, "report_sha256": file_sha256(report_path),
            "checkpoint": checkpoint.name, "checkpoint_sha256": file_sha256(checkpoint),
            "selected_ids": selected}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--source-manifest-sha256", required=True)
    parser.add_argument("--out", type=Path, default=HERE / "artifacts")
    args = parser.parse_args()
    started = time.perf_counter()
    args.out.mkdir(parents=True, exist_ok=True)
    if any(args.out.glob("stage1_seed_*.json")) or (args.out / "SELECTION_MANIFEST.json").exists():
        raise RuntimeError("Preserve the existing attempt; an unchanged retry needs a fresh output directory")
    receipt = {"stage": 1, "started_at_utc": utc_now(), "events": [], "status": "running"}
    try:
        protocol, manifest = verify_sources(args.source_manifest_sha256)
        cache = HERE / "cache"
        if any((cache / row["name"]).exists() for row in manifest["files"] if row["role"].startswith("test_")):
            raise RuntimeError("Stage1 requires that official test files have not been fetched into this task cache")
        receipt["qualification"] = qualify()
        split = partitions(protocol)
        train_images = fetch_blob("train_images", 1, manifest, cache, receipt["events"])
        train_labels = fetch_blob("train_labels", 1, manifest, cache, receipt["events"])
        rows = np.concatenate([split[key] for key in ("fit", "protect", "calibration")])
        inputs = preprocess(read_images(train_images, 60000)[rows])
        labels = read_labels(train_labels, 60000)[split["fit"]].copy()
        receipt["events"].append({"event": "training_data_decoded", "at_utc": utc_now(),
            "image_rows_preprocessed": 3400, "label_file_entries_decoded": 60000,
            "labels_passed_to_fitting": 2000, "labels_passed_to_protection_or_selection": 0})
        records = [run_seed(seed, inputs, labels, protocol, args.out) for seed in protocol["stem_seeds"]]
        sealed = {"schema": "pft-fashion-selection-v1", "sealed_at_utc": utc_now(),
            "source_manifest_sha256": args.source_manifest_sha256,
            "protocol_sha256": file_sha256(HERE / "PROTOCOL.json"),
            "input_manifest_sha256": file_sha256(HERE / "INPUT_MANIFEST.json"),
            "versions": versions(), "seeds": records, "test_images_or_labels_accessed": False,
            "frozen_input_sha256": arrays_sha256({"preprocessed_inputs": inputs}),
            "fit_labels_sha256": hashlib.sha256(labels.astype(np.uint8).tobytes()).hexdigest(),
            "selection_rule": protocol["selection"], "all_candidates_retained": True}
        write_json(args.out / "SELECTION_MANIFEST.json", sealed)
        receipt.update(status="completed", versions=versions(),
            selection_manifest_sha256=file_sha256(args.out / "SELECTION_MANIFEST.json"),
            completed_at_utc=utc_now(), test_data_accessed=False)
    except Exception as error:
        receipt.update(status="failed", error_type=type(error).__name__,
                       error=str(error), failed_at_utc=utc_now())
        raise
    finally:
        receipt["cost"] = process_cost(started)
        write_json(args.out / "stage1_receipt.json", receipt)
    print(json.dumps({"stage1_complete": True,
        "selection_manifest_sha256": receipt["selection_manifest_sha256"], "cost": receipt["cost"]}), flush=True)

if __name__ == "__main__":
    main()
