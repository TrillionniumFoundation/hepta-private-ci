"""Independently audit a completed HAR run from saved arrays, without training.

Uses NumPy only. It never calls the evaluated models or selects new hyperparameters.
The audit establishes saved-file consistency, not trusted execution attestation.
"""
import argparse
import hashlib
import json
import math
from pathlib import Path
import platform
import statistics
import time
import numpy as np


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def read(path):
    return json.loads(Path(path).read_text())


def score(logits, labels, subjects, temperature=1.):
    values = np.asarray(logits, dtype=np.float64) / temperature
    if values.shape != (len(labels), 6) or not np.isfinite(values).all():
        raise ValueError("invalid saved logits")
    predicted = np.argmax(values, axis=1)
    confusion = np.bincount(labels * 6 + predicted, minlength=36).reshape(6, 6)
    maximum = values.max(axis=1)
    lse = maximum + np.log(np.exp(values - maximum[:, None]).sum(axis=1))
    individual = {str(s): float(np.mean(predicted[subjects == s] == labels[subjects == s]))
                  for s in np.unique(subjects)}
    return dict(accuracy=float(np.mean(predicted == labels)),
                balanced_accuracy=float(np.mean(np.diag(confusion) / confusion.sum(axis=1))),
                cross_entropy=float(np.mean(lse - values[np.arange(len(labels)), labels])),
                confusion_matrix=confusion.tolist(), subjects=individual,
                subject_macro_accuracy=float(np.mean(list(individual.values()))))


def equal(actual, expected):
    if isinstance(expected, dict):
        return actual.keys() == expected.keys() and all(equal(actual[k], v) for k, v in expected.items())
    if isinstance(expected, list):
        return len(actual) == len(expected) and all(equal(a, b) for a, b in zip(actual, expected))
    if type(expected) in (float, int):
        return bool(np.isfinite(actual) and np.isclose(actual, expected, atol=1e-10, rtol=1e-10))
    return actual == expected


def review(task_root, output):
    started = time.perf_counter()
    task_root, output = Path(task_root), Path(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    if output.exists():
        raise FileExistsError(output)
    suite_root = task_root / "suite_prespecified"
    suite, frozen, test = [read(suite_root / name) for name in
                           ("SUITE.json", "SELECTIONS.json", "test/TEST.json")]
    manifest = read(task_root / "prepared_v1/DATA.json")
    source = task_root / "source"
    protocol_path = source / "research/hcsn_continuation_20261228/encoder/PROTOCOL.json"
    protocol = read(protocol_path)
    checks, rows = {}, []
    checks["completed_suite_and_test"] = suite["status"] == test["status"] == "complete"
    checks["source_unchanged_recorded"] = suite["source_unchanged"] and test["source_unchanged"]
    checks["all_source_bytes_match"] = all(sha(source / p) == digest for p, digest in test["source"].items())
    checks["common_source_contract"] = test["source"] == frozen["source"] == suite["source"]
    checks["selection_identity"] = sha(suite_root / "SELECTIONS.json") == test["selection_sha256"]
    checks["protocol_identity"] = sha(protocol_path) == frozen["protocol_sha256"] == manifest["protocol_sha256"]
    manifest_digest = sha(task_root / "prepared_v1/DATA.json")
    checks["suite_data_manifest_identity"] = manifest_digest == suite["data_manifest_sha256"]
    checks["test_split_identity"] = test["test_split"] == manifest["splits"]["test"]
    checks["suite_stage_completion"] = all(s["status"] == "complete" and s["returncode"] == 0 and math.isfinite(s["wall_seconds"]) and s["wall_seconds"] >= 0 for s in suite["stages"])
    checks["unique_suite_stages"] = len({s["stage"] for s in suite["stages"]}) == len(suite["stages"])
    sets = [set(manifest["splits"][x]["subjects"]) for x in ("train", "validation", "test")]
    checks["subject_disjoint"] = not (sets[0] & sets[1] or sets[0] & sets[2] or sets[1] & sets[2])
    checks["normalization_training_subject_record"] = set(manifest["normalization_fitted_subjects"]) == sets[0]
    checks["prepared_split_bytes"] = all(sha(task_root / "prepared_v1" / spec["path"]) == spec["sha256"]
                                         for spec in manifest["splits"].values())
    expected = {(arm, seed) for arm in protocol["arms"] for seed in protocol["seeds"]}
    checks["exact_test_coverage"] = len(test["records"]) == len(expected) and {(x["arm"], x["seed"]) for x in test["records"]} == expected
    checks["exact_frozen_coverage"] = len(frozen["records"]) == len(expected) and {(x["arm"], x["seed"]) for x in frozen["records"]} == expected
    logits_path = suite_root / "test/test_logits.npz"
    checks["test_logits_identity"] = sha(logits_path) == test["test_logits_sha256"]
    with np.load(logits_path, allow_pickle=False) as saved, np.load(task_root / "prepared_v1/test.npz", allow_pickle=False) as data, np.load(task_root / "prepared_v1/validation.npz", allow_pickle=False) as validation_data:
        labels, subjects = saved["labels"], saved["subjects"]
        checks["test_labels_subjects"] = np.array_equal(labels, data["labels"]) and np.array_equal(subjects, data["subjects"])
        for item in test["records"]:
            key = f"{item['arm']}_seed{item['seed']}"
            directory = suite_root / "fits" / key
            fit = read(directory / "TRAIN.json")
            selection = next(x for x in frozen["records"] if x["directory"] == key)
            checks[key + ":fit_identity"] = sha(directory / "TRAIN.json") == selection["train_sha256"]
            checks[key + ":completed"] = item["fit_status"] == item["evaluation_status"] == fit["status"] == "complete"
            checks[key + ":sources"] = fit["source"] == test["source"] and fit["source_unchanged"]
            checks[key + ":record_arm_seed"] = fit["arm"] == selection["arm"] == item["arm"] and fit["seed"] == selection["seed"] == item["seed"]
            checks[key + ":data_manifest_identity"] = fit["data_manifest_sha256"] == selection["data_manifest_sha256"] == manifest_digest
            checks[key + ":used_splits"] = fit["used_splits"] == {k: manifest["splits"][k] for k in ("train", "validation")}
            checks[key + ":test_isolation_record"] = not fit["test_opened"] and not frozen["test_opened"]
            checks[key + ":test_metrics"] = all(equal(score(saved[key], labels, subjects, temperature), item[name])
                                                  for name, temperature in (("raw", 1.), ("calibrated", item["temperature"])))
            ridge = item["arm"].endswith("ridge")
            count = len(protocol["ridge_lambdas"]) if ridge else protocol["optimizer"]["epochs"]
            batches = math.ceil(manifest["splits"]["train"]["shape"][0] / protocol["optimizer"]["batch_size"])
            steps = 0 if ridge else batches * count
            budget = dict(optimizer_steps=steps, optimizer_attempts=steps, readout_backward_steps=steps,
                          body_backward_steps=0 if arm_frozen(item["arm"]) else steps,
                          linear_solves=count if ridge else 0, linear_solve_attempts=count if ridge else 0)
            checks[key + ":recorded_work_budget"] = all(type(fit[k]) is int and fit[k] == v for k, v in budget.items())
            checks[key + ":all_candidates"] = len(fit["candidates"]) == count and [x["index"] for x in fit["candidates"]] == list(range(count))
            checks[key + ":candidate_bytes"] = all(sha(directory / x["checkpoint"]["path"]) == x["checkpoint"]["sha256"] for x in fit["candidates"])
            checks[key + ":candidate_budget"] = all(c["lambda"] == protocol["ridge_lambdas"][i] and c["linear_solves"] == 1 if ridge else c["epoch"] == i + 1 and c["cumulative_optimizer_steps"] == batches * (i + 1) for i, c in enumerate(fit["candidates"]))
            checks[key + ":initial_checkpoint_bytes"] = sha(directory / fit["initial_checkpoint"]["path"]) == fit["initial_checkpoint"]["sha256"]
            checks[key + ":validation_identity"] = sha(directory / "validation_outputs.npz") == fit["validation_outputs_sha256"]
            with np.load(directory / "validation_outputs.npz", allow_pickle=False) as validation:
                checks[key + ":validation_labels_subjects"] = np.array_equal(validation["validation_labels"], validation_data["labels"]) and np.array_equal(validation["validation_subjects"], validation_data["subjects"])
                values = [score(validation[f"validation_logits_{i}"], validation["validation_labels"], validation["validation_subjects"]) for i in range(count)]
                checks[key + ":all_validation_metrics"] = all(equal(v, c["validation"]) for v, c in zip(values, fit["candidates"]))
                best = max(range(count), key=lambda i: (values[i]["accuracy"], -values[i]["cross_entropy"], -i))
                checks[key + ":validation_only_choice"] = best == fit["selected"]["candidate"] and selection["checkpoint"] == fit["selected"]["checkpoint"] == fit["candidates"][best]["checkpoint"]
                selected_logits_delta = float(np.max(np.abs(validation["selected_validation_logits"].astype(np.float64) - validation[f"validation_logits_{best}"])))
                checks[key + ":selected_validation_logits"] = bool(np.allclose(validation["selected_validation_logits"], validation[f"validation_logits_{best}"], atol=2e-5, rtol=2e-4))
                calibrated = [(t, score(validation["selected_validation_logits"], validation["validation_labels"], validation["validation_subjects"], t)) for t in protocol["temperature_grid"]]
                checks[key + ":all_calibration_metrics"] = equal([dict(temperature=t, validation=v) for t, v in calibrated], fit["calibration"])
                checks[key + ":temperature_choice"] = min(calibrated, key=lambda x: x[1]["cross_entropy"])[0] == fit["selected_temperature"] == selection["temperature"] == item["temperature"]
            selected = directory / selection["checkpoint"]["path"]
            with np.load(directory / fit["initial_checkpoint"]["path"], allow_pickle=False) as initial, np.load(selected, allow_pickle=False) as final:
                changes = {}
                for name in initial.files:
                    if name.startswith("body."):
                        delta = final[name].astype(np.float64) - initial[name]
                        changes[name] = dict(changed_elements=int(np.count_nonzero(delta)), l2_change=float(np.linalg.norm(delta)), maximum_change=float(np.abs(delta).max()))
                checks[key + ":body_change_values"] = equal(changes, fit["selected_body_changes"])
            stage = next(x for x in suite["stages"] if x["stage"] == key)
            rows.append(dict(arm=item["arm"], seed=item["seed"], parameters=fit["parameters"],
                             test=item["raw"], calibrated_ce=item["calibrated"]["cross_entropy"],
                             full_fit_subprocess_seconds=stage["wall_seconds"],
                             fit_internal_seconds=fit.get("total_wall_seconds"),
                             selected_validation_logits_max_difference=selected_logits_delta,
                             optimizer_steps=fit["optimizer_steps"], body_backward_steps=fit["body_backward_steps"],
                             changed_body_elements=sum(x["changed_elements"] for x in changes.values()),
                             train_sha256=sha(directory / "TRAIN.json")))
    summary = []
    for arm in protocol["arms"]:
        group = [x for x in rows if x["arm"] == arm]
        accuracy = [x["test"]["accuracy"] for x in group]
        summary.append(dict(arm=arm, accuracy_mean=statistics.mean(accuracy), accuracy_seed_sd=statistics.stdev(accuracy),
                            median_fit_seconds=statistics.median(x["full_fit_subprocess_seconds"] for x in group),
                            accuracies=accuracy, all_fit_seconds=[x["full_fit_subprocess_seconds"] for x in group],
                            fitted_feature_realizations=1 if arm.endswith("ridge") or arm == "hcsn_frozen_head" else len(group),
                            optimizer_seed_runs=0 if arm.endswith("ridge") else len(group),
                            cost_repetitions=len(group)))
    result = dict(schema="hepta.hcsn.har-saved-independent-review.v1", passed=all(checks.values()),
                  checks=checks, check_count=len(checks), rows=rows, summary=summary,
                  source=test["source"], source_sha256=sha(__file__), source_run_profile=test["profile"],
                  source_suite_seconds=suite["elapsed_seconds"], new_training_steps=0, new_model_forwards=0,
                  source_files={name: sha(suite_root / name) for name in ("SUITE.json", "SELECTIONS.json", "test/TEST.json", "test/test_logits.npz")},
                  python=platform.python_version(), numpy=np.__version__, elapsed_seconds=time.perf_counter()-started,
                  scope="Saved arrays, all candidate files, selection and source consistency; one frozen dataset and three seeds. Not execution attestation or general model superiority.")
    output.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
    print(json.dumps({"passed": result["passed"], "checks": len(checks), "failed": [k for k, v in checks.items() if not v], "summary": summary}, indent=2))
    return result


def arm_frozen(arm):
    return arm in ("hcsn_frozen_head", "hcsn_ridge", "raw_ridge")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--task-root", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    result = review(args.task_root, args.output)
    raise SystemExit(0 if result["passed"] else 1)
