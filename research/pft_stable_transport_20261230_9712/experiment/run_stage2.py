"""Read the official test split only after verifying sealed candidates/selections."""

import argparse
import json
from pathlib import Path
import time

from experiment_common import (HERE, arrays_sha256, evaluation_metrics, extract_features,
    fetch_blob, file_sha256, log_probabilities, np, preprocess, process_cost,
    read_images, read_labels, utc_now, verify_sources, versions, write_json)


def load_sealed(args, protocol):
    if file_sha256(args.selection_manifest) != args.selection_sha256:
        raise RuntimeError("Stage1 selection bytes do not match the separately supplied seal")
    sealed = json.loads(args.selection_manifest.read_text())
    if (sealed["source_manifest_sha256"] != args.source_manifest_sha256
            or sealed["protocol_sha256"] != file_sha256(HERE / "PROTOCOL.json")
            or sealed["input_manifest_sha256"] != file_sha256(HERE / "INPUT_MANIFEST.json")
            or sealed["test_images_or_labels_accessed"]):
        raise RuntimeError("Sealed source/data identity or stage boundary does not match")
    if [row["seed"] for row in sealed["seeds"]] != protocol["stem_seeds"]:
        raise RuntimeError("Sealed seeds differ from the frozen protocol")
    expected_ids = [row["id"] for row in protocol["candidates"]]
    loaded = []
    for record in sealed["seeds"]:
        report_path = args.selection_manifest.parent / record["report"]
        checkpoint_path = args.selection_manifest.parent / record["checkpoint"]
        if file_sha256(report_path) != record["report_sha256"] or file_sha256(checkpoint_path) != record["checkpoint_sha256"]:
            raise RuntimeError("Frozen candidate report or checkpoint changed")
        report = json.loads(report_path.read_text())
        if [row["id"] for row in report["candidates"]] != expected_ids or report["selected_ids"] != record["selected_ids"]:
            raise RuntimeError("Frozen candidate order or selected identities changed")
        with np.load(checkpoint_path, allow_pickle=False) as archive:
            values = {key: archive[key].copy() for key in archive.files}
        base = {k.removeprefix("base__"): v for k, v in values.items() if k.startswith("base__")}
        changed = {k.removeprefix("changed__"): v for k, v in values.items() if k.startswith("changed__")}
        if arrays_sha256(base) != report["base_parameter_sha256"] or arrays_sha256(changed) != report["changed_parameter_sha256"]:
            raise RuntimeError("Frozen HCSN body parameters changed")
        for row in report["candidates"]:
            if row["status"] == "ok" and arrays_sha256({"field": values[row["head_key"]]}) != row["head_sha256"]:
                raise RuntimeError("Frozen candidate readout changed")
        loaded.append((report, values, base, changed))
    return sealed, loaded


def evaluate_seed(report, values, base, changed, inputs, labels):
    started = time.perf_counter()
    old, new = extract_features(inputs, base), extract_features(inputs, changed)
    feature_seconds = time.perf_counter() - started
    reference_lp = log_probabilities(old, values["head__base"])
    rows = []
    for candidate in report["candidates"]:
        row = {"id": candidate["id"], "status": candidate["status"], "body": candidate["body"]}
        if candidate["status"] == "ok":
            field = values[candidate["head_key"]]
            hidden = old if candidate["body"] == "base" else new
            score_started = time.perf_counter()
            metrics = evaluation_metrics(reference_lp, log_probabilities(hidden, field), labels)
            metrics["calibration_objective_measured_on_test"] = metrics.pop("selection_score")
            row.update(test=metrics, scoring_wall_seconds=time.perf_counter() - score_started,
                head_sha256=candidate["head_sha256"], centered_update_norm=candidate["centered_update_norm"],
                update_to_base_centered_norm_ratio=candidate["update_to_base_centered_norm_ratio"],
                selected_before_test_for=[key for key, value in report["selected_ids"].items() if value == row["id"]])
        else:
            row.update(error_type=candidate["error_type"], error=candidate["error"])
        rows.append(row)
    lookup = {row["id"]: row for row in rows}
    comparisons = {}
    for family, comparator in (("anchors_32", "anchors_32_unregularized"),
                               ("anchors_400", "anchors_400_unregularized"),
                               ("global", "changed_body_unchanged_head")):
        selected = report["selected_ids"][family]
        if lookup[comparator]["status"] == "ok":
            comparisons[family] = {"selected_id": selected, "comparator_id": comparator,
                "selected_minus_comparator": {key: lookup[selected]["test"][key] - lookup[comparator]["test"][key]
                    for key in ("mean_forward_kl", "mean_delta_nll", "upper20_delta_nll", "accuracy")},
                "centered_update_norm_difference": lookup[selected]["centered_update_norm"] - lookup[comparator]["centered_update_norm"]}
        else:
            comparisons[family] = {"selected_id": selected, "comparator_id": comparator, "comparator_failed_before_test": True}
    return {"seed": report["seed"], "selected_ids_frozen_in_stage1": report["selected_ids"],
        "candidates": rows, "predeclared_comparisons": comparisons,
        "test_feature_hashes": {"old": arrays_sha256({"features": old}), "new": arrays_sha256({"features": new})},
        "cost": {"wall_seconds": time.perf_counter() - started, "paired_feature_wall_seconds": feature_seconds,
            "old_body_forward_rows": 10000, "new_body_forward_rows": 10000,
            "true_test_labels_for_scoring": 10000, "test_labels_used_to_choose_or_fit": 0}}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--source-manifest-sha256", required=True)
    parser.add_argument("--selection-sha256", required=True)
    parser.add_argument("--selection-manifest", type=Path, default=HERE / "artifacts/SELECTION_MANIFEST.json")
    parser.add_argument("--out", type=Path, default=HERE / "artifacts")
    args = parser.parse_args()
    started = time.perf_counter()
    args.out.mkdir(parents=True, exist_ok=True)
    if (args.out / "TEST_RESULTS.json").exists():
        raise RuntimeError("Preserve existing test results; an unchanged retry requires a fresh output directory")
    receipt = {"stage": 2, "started_at_utc": utc_now(), "events": [], "status": "running"}
    try:
        protocol, manifest = verify_sources(args.source_manifest_sha256)
        sealed, loaded = load_sealed(args, protocol)
        receipt["events"].append({"event": "all_stage1_identities_verified_before_test_access",
            "at_utc": utc_now(), "selection_manifest_sha256": args.selection_sha256,
            "original_seal_at_utc": sealed["sealed_at_utc"]})
        test_images = fetch_blob("test_images", 2, manifest, HERE / "cache", receipt["events"])
        test_labels = fetch_blob("test_labels", 2, manifest, HERE / "cache", receipt["events"])
        inputs = preprocess(read_images(test_images, 10000))
        labels = read_labels(test_labels, 10000)
        receipt["events"].append({"event": "test_decoded_for_fixed_candidate_scoring", "at_utc": utc_now(),
            "images": 10000, "labels": 10000, "labels_used_for_fitting_or_selection": 0})
        result = {"schema": "pft-fashion-stable-transport-test-v1", "complete": False,
            "source_manifest_sha256": args.source_manifest_sha256,
            "protocol_sha256": file_sha256(HERE / "PROTOCOL.json"),
            "selection_manifest_sha256": args.selection_sha256,
            "test_preprocessed_inputs_sha256": arrays_sha256({"inputs": inputs}),
            "versions": versions(), "runs": [], "post_test_tuning_permitted": False,
            "scope": protocol["scope"], "test_same_rows_across_seeds": True,
            "aggregation_scope": "Report each seed and descriptive seed averages; repeated test rows are not 30000 independent examples."}
        for report, values, base, changed in loaded:
            run = evaluate_seed(report, values, base, changed, inputs, labels)
            result["runs"].append(run)
            write_json(args.out / "TEST_RESULTS.json", result)
            print(json.dumps({"stage": 2, "seed": run["seed"],
                "frozen_selected_ids": run["selected_ids_frozen_in_stage1"],
                "comparisons": run["predeclared_comparisons"]}), flush=True)
        result["complete"] = True
        result["completed_at_utc"] = utc_now()
        write_json(args.out / "TEST_RESULTS.json", result)
        receipt.update(status="completed", complete=True, versions=versions(),
            test_results_sha256=file_sha256(args.out / "TEST_RESULTS.json"), completed_at_utc=utc_now())
    except Exception as error:
        receipt.update(status="failed", error_type=type(error).__name__,
                       error=str(error), failed_at_utc=utc_now())
        raise
    finally:
        receipt["cost"] = process_cost(started)
        write_json(args.out / "stage2_receipt.json", receipt)
    print(json.dumps({"stage2_complete": True, "test_results_sha256": receipt["test_results_sha256"],
                      "cost": receipt["cost"]}), flush=True)


if __name__ == "__main__":
    main()
