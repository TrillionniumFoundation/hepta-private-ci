"""Independent record, optimizer, metric and NumPy-forward speech audit.

Run only after official artifacts arrive. This code never imports the Torch
training implementation or optimizes a model. A separate aggregate command
uses all complete case reviews for paired speaker bootstrap comparisons.
"""

import argparse
import hashlib
import json
from pathlib import Path
import time
import traceback

import numpy as np

from speech_numpy_reference import NumpyEncoder, softmax, verify_references


ROOT = Path(__file__).resolve().parents[1]
BUDGETS = {
    "raw_norm_abs": 2e-11,
    "clip_component_abs": 2e-12,
    "adam_parameter_abs": 5e-10,
    "normalization_abs": 2e-14,
    "metric_abs": 2e-12,
    "forward_logit_abs": 2e-8,
    "forward_probability_abs": 2e-9,
    "prediction_mismatches": 0,
    "event_count_mismatches": 0,
}


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def read_npz(path):
    with np.load(path, allow_pickle=False) as source:
        return {name: source[name].copy() for name in source.files}


def maximum_error(left, right):
    left, right = np.asarray(left), np.asarray(right)
    if left.shape != right.shape:
        raise ValueError("incompatible independent comparison shapes")
    if not np.isfinite(left).all() or not np.isfinite(right).all():
        raise ValueError("nonfinite independent comparison input")
    return float(np.max(np.abs(left-right), initial=0.))


def source_record(protocol_path):
    protocol = json.loads(protocol_path.read_text())
    for name, expected in protocol["source_sha256"].items():
        if sha(ROOT/name) != expected:
            raise ValueError("official frozen source identity changed: "+name)
    reference = verify_references()
    return protocol, {"official_protocol_sha256": sha(protocol_path),
                      "independent_review_sha256": sha(__file__),
                      "independent_forward_sha256": sha(Path(__file__).with_name("speech_numpy_reference.py")),
                      "old_reference_sha256": reference}


def completion_manifest_checks(case_directory, explicit=None):
    candidates = [case_directory.parent/name for name in
                  ("completed.json", "payload_completed.json", "payload_completed_v1.json")]
    candidates += [case_directory/name for name in
                   ("completed.json", "payload_completed.json", "payload_completed_v1.json")]
    if explicit is not None:
        candidates.insert(0, explicit)
    identities, found = [], False
    for path in candidates:
        if not path.exists():
            continue
        manifest = json.loads(path.read_text())
        if not isinstance(manifest.get("files"), list):
            continue
        matches = []
        for entry in manifest["files"]:
            relative = entry.get("path", "")
            if not relative.startswith("results/"):
                continue
            target = case_directory/relative.removeprefix("results/")
            if target.is_file():
                digest = sha(target)
                matches.append({"path": str(target), "sha256": digest,
                                "matches": digest == entry.get("sha256")
                                    and target.stat().st_size == entry.get("bytes")})
            else:
                matches.append({"path": str(target), "missing": True, "matches": False})
        if matches:
            found = True
            identities.append({"manifest": str(path), "sha256": sha(path), "members": matches})
    return {"found": found, "manifests": identities,
            "all_available_member_hashes_match": all(
                member["matches"] for item in identities for member in item["members"])}


def independent_metrics(arrays):
    logits = arrays["logits"]
    labels, predictions = arrays["labels"], np.argmax(logits, axis=-1)
    probability = softmax(logits)
    maximum = logits.max(axis=1)
    log_partition = maximum+np.log(np.exp(logits-maximum[:, None]).sum(axis=1))
    cross_entropy = float(np.mean(log_partition-logits[np.arange(len(labels)), labels]))
    confusion = np.bincount(10*labels+predictions, minlength=100).reshape(10, 10)
    speakers = np.unique(arrays["speaker"])
    speaker_accuracy = {
        str(speaker): float(np.mean(predictions[arrays["speaker"] == speaker]
                                   == labels[arrays["speaker"] == speaker]))
        for speaker in speakers}
    result = {"samples": len(labels), "accuracy": float(np.mean(predictions == labels)),
              "cross_entropy": cross_entropy, "confusion": confusion.tolist(),
              "speaker_accuracy": speaker_accuracy}
    if "event_counts" in arrays:
        counts = arrays["event_counts"]
        if (counts.ndim != 2 or len(counts) != len(labels) or
                not np.issubdtype(counts.dtype, np.integer) or np.any(counts < 0)):
            raise ValueError("nonnegative integer sample-by-cell event counts required")
        event_sample = counts.sum(axis=1) > 0
        result.update(total_events=int(counts.sum()), samples_with_event=int(event_sample.sum()),
                      event_sample_fraction=float(event_sample.mean()),
                      mean_active_unit_fraction=float(np.mean(counts > 0)))
    return result, probability, predictions


def metric_difference(expected, actual):
    differences = {}
    for name in ("samples", "accuracy", "cross_entropy", "confusion",
                 "total_events", "samples_with_event", "event_sample_fraction",
                 "mean_active_unit_fraction"):
        if name in actual or name in expected:
            if name not in actual or name not in expected:
                raise ValueError("official and independently derived metric fields differ")
            differences[name] = maximum_error(actual[name], expected[name])
    if set(actual["speaker_accuracy"]) != set(expected["speaker_accuracy"]):
        raise ValueError("speaker metric identity mismatch")
    differences["speaker_accuracy"] = max(
        abs(actual["speaker_accuracy"][key]-expected["speaker_accuracy"][key])
        for key in actual["speaker_accuracy"])
    return differences


def review_case(args, emit):
    protocol, identities = source_record(args.protocol)
    directory = args.case_dir.resolve()
    summary = json.loads((directory/"summary.json").read_text())
    configuration = json.loads((directory/"configuration.json").read_text())
    name, seed = configuration["model"], configuration["seed"]
    if name not in protocol["models"] or seed not in protocol["seeds"]:
        raise ValueError("official configuration is outside protocol")
    if configuration["protocol_sha256"] != sha(args.protocol) or summary["configuration"] != configuration:
        raise ValueError("official configuration/protocol mismatch")
    if summary["source_sha256"] != protocol["source_sha256"] or summary["data_sha256"] != protocol["data_sha256"]:
        raise ValueError("summary source identity mismatch")
    for filename, expected in protocol["data_sha256"].items():
        if sha(args.data_dir/filename) != expected:
            raise ValueError("frozen acoustic data changed")

    files = {path.name: sha(path) for path in sorted(directory.iterdir()) if path.is_file()}
    completion = completion_manifest_checks(directory, args.completion_manifest)
    checks = {"completion_manifest_present": completion["found"],
              "completion_member_hashes": completion["all_available_member_hashes_match"]}
    layout = json.loads((directory/"parameter_layout.json").read_text())
    offset = 0
    for block in layout:
        if block["offset"] != offset or int(np.prod(block["shape"])) != block["count"]:
            raise ValueError("parameter layout is not a contiguous declared partition")
        offset += block["count"]
    if offset != protocol["parameter_counts"][name]:
        raise ValueError("parameter count mismatch")
    trace = read_npz(directory/"updates.npz")
    raw, effective, parameters = (trace[key] for key in
                                   ("raw_gradients", "effective_gradients", "parameters"))
    if raw.shape != effective.shape or raw.ndim != 2 or raw.shape[1] != offset:
        raise ValueError("gradient trace shape")
    updates = len(raw)
    if parameters.shape != (updates+1, offset) or updates != summary["updates"]:
        raise ValueError("parameter/update count mismatch")
    schedule = np.load(ROOT/"learning/speech_batch_schedule_v1.npy", allow_pickle=False)
    expected_indices = schedule[protocol["seeds"].index(seed), :updates]
    checks["batch_schedule_exact"] = bool(np.array_equal(trace["batch_indices"], expected_indices))
    progress = [json.loads(line) for line in (directory/"progress.jsonl").read_text().splitlines() if line]
    update_rows = [row for row in progress if row["phase"] == "update"]
    if len(update_rows) != updates:
        raise ValueError("progress/update trace count mismatch")
    checks["monotone_progress_times"] = all(
        right["elapsed_seconds"] >= left["elapsed_seconds"] for left, right in zip(progress, progress[1:]))

    beta1, beta2 = protocol["adam_betas"]
    lr, epsilon = protocol["learning_rate"], protocol["adam_epsilon"]
    clip_max, clip_epsilon = protocol["gradient_norm_max"], protocol["gradient_clip_denominator_epsilon"]
    first, second, replayed = np.zeros(offset), np.zeros(offset), parameters[0].copy()
    errors = {"raw_norm_abs": 0., "effective_norm_abs": 0., "clip_component_abs": 0.,
              "adam_parameter_abs": 0., "adam_step_from_stored_previous_abs": 0.}
    trace_hashes = True
    for index, (g_raw, g, row) in enumerate(zip(raw, effective, update_rows), start=1):
        raw_norm = float(np.linalg.norm(g_raw))
        clip = min(1., clip_max/(raw_norm+clip_epsilon))
        errors["raw_norm_abs"] = max(errors["raw_norm_abs"], abs(raw_norm-row["raw_gradient_l2"]))
        errors["effective_norm_abs"] = max(errors["effective_norm_abs"],
            abs(float(np.linalg.norm(g))-row["effective_gradient_l2"]))
        errors["clip_component_abs"] = max(errors["clip_component_abs"], maximum_error(g_raw*clip, g))
        first = beta1*first+(1-beta1)*g
        second = beta2*second+(1-beta2)*g*g
        decrement = (lr/(1-beta1**index))*first/(np.sqrt(second)/math_sqrt(1-beta2**index)+epsilon)
        from_stored = parameters[index-1]-decrement
        replayed = replayed-decrement
        errors["adam_parameter_abs"] = max(errors["adam_parameter_abs"], maximum_error(replayed, parameters[index]))
        errors["adam_step_from_stored_previous_abs"] = max(
            errors["adam_step_from_stored_previous_abs"], maximum_error(from_stored, parameters[index]))
        trace_hashes &= (row["iteration"] == index
            and row["parameter_sha256"] == hashlib.sha256(parameters[index].tobytes()).hexdigest()
            and row["gradient_sha256"] == hashlib.sha256(g.tobytes()).hexdigest())
    checks.update(raw_gradient_norm=errors["raw_norm_abs"] <= BUDGETS["raw_norm_abs"],
                  effective_gradient_norm=errors["effective_norm_abs"] <= BUDGETS["raw_norm_abs"],
                  gradient_clipping=errors["clip_component_abs"] <= BUDGETS["clip_component_abs"],
                  complete_adam_replay=errors["adam_parameter_abs"] <= BUDGETS["adam_parameter_abs"],
                  adam_step_replay=errors["adam_step_from_stored_previous_abs"] <= BUDGETS["adam_parameter_abs"],
                  retained_trace_hashes=trace_hashes)
    final_parameters = read_npz(directory/"final_parameters.npz")
    if set(final_parameters) != {block["name"] for block in layout}:
        raise ValueError("final parameter names do not match layout")
    if any(tuple(final_parameters[block["name"]].shape) != tuple(block["shape"]) for block in layout):
        raise ValueError("final parameter shapes do not match layout")
    flat_final = np.concatenate([final_parameters[block["name"]].ravel() for block in layout])
    checks["final_parameter_trace_exact"] = bool(np.array_equal(flat_final, parameters[-1]))
    training_complete_positions = [i for i, row in enumerate(progress) if row["phase"] == "training_complete"]
    evaluation_positions = [i for i, row in enumerate(progress) if row["phase"] == "final_evaluation_start"]
    checks["heldout_after_training"] = not evaluation_positions or (
        len(training_complete_positions) == 1 and min(evaluation_positions) > training_complete_positions[0])
    emit({"phase": "optimizer_record_review", "model": name, "seed": seed,
          "updates": updates, "errors": errors, "checks": checks})

    train = read_npz(args.data_dir/"new_cal.npz")
    mean = train["x"].astype(np.float64).mean(axis=(0, 1))
    scale = np.maximum(train["x"].astype(np.float64).std(axis=(0, 1)), 1e-6)
    normalization = json.loads((directory/"normalization.json").read_text())
    normalization_error = max(maximum_error(mean, normalization["mean"]),
                              maximum_error(scale, normalization["scale"]))
    checks["training_only_normalization"] = (
        normalization_error <= BUDGETS["normalization_abs"]
        and normalization["fit_split"] == "new_cal"
        and normalization["fit_samples"] == len(train["y"])
        and normalization["fit_axes"] == [0, 1])

    encoder = NumpyEncoder(name, final_parameters, protocol["substeps_per_frame"])
    metrics, forward_reports = {}, {}
    for split_name in ("new_cal", "new_dev", "new_test"):
        prediction_path = directory/(split_name+"_predictions.npz")
        if not prediction_path.exists():
            continue
        split = train if split_name == "new_cal" else read_npz(args.data_dir/(split_name+".npz"))
        official = read_npz(prediction_path)
        for old_name, new_name in (("y", "labels"), ("speaker", "speaker"), ("record", "record")):
            if not np.array_equal(split[old_name], official[new_name]):
                raise ValueError("prediction/data identity mismatch")
        own_metrics, probability, predictions = independent_metrics(official)
        expected_metrics = summary.get("metrics", {}).get(split_name)
        if expected_metrics is None:
            completed_rows = [row for row in progress if row["phase"] == "final_evaluation_complete"
                              and row["split"] == split_name]
            if completed_rows:
                expected_metrics = completed_rows[-1]
        differences = metric_difference(expected_metrics, own_metrics) if expected_metrics is not None else {}
        checks[split_name+"_metrics"] = bool(differences) and max(differences.values()) <= BUDGETS["metric_abs"]
        checks[split_name+"_softmax"] = maximum_error(probability, official["probabilities"]) <= BUDGETS["metric_abs"]
        checks[split_name+"_argmax"] = bool(np.array_equal(predictions, official["predictions"]))
        metrics[split_name] = own_metrics
        forward_logits, forward_events = [], []
        emit({"phase": "independent_numpy_forward_start", "model": name, "seed": seed, "split": split_name})
        for start in range(0, len(split["y"]), args.batch_size):
            features = (split["x"][start:start+args.batch_size].astype(np.float64)-mean)/scale
            logits, events = encoder.forward(features)
            forward_logits.append(logits)
            if events is not None:
                forward_events.append(events)
        logits = np.concatenate(forward_logits)
        logit_error = maximum_error(logits, official["logits"])
        probability_error = maximum_error(softmax(logits), official["probabilities"])
        prediction_mismatches = int(np.count_nonzero(logits.argmax(axis=-1) != official["predictions"]))
        event_mismatches = (int(np.count_nonzero(np.concatenate(forward_events) != official["event_counts"]))
                            if forward_events else 0)
        checks[split_name+"_numpy_logits"] = logit_error <= BUDGETS["forward_logit_abs"]
        checks[split_name+"_numpy_probabilities"] = probability_error <= BUDGETS["forward_probability_abs"]
        checks[split_name+"_numpy_predictions"] = prediction_mismatches <= BUDGETS["prediction_mismatches"]
        checks[split_name+"_numpy_events"] = event_mismatches <= BUDGETS["event_count_mismatches"]
        forward_reports[split_name] = {"logit_max_abs": logit_error, "probability_max_abs": probability_error,
                                      "prediction_mismatches": prediction_mismatches,
                                      "event_count_mismatches": event_mismatches,
                                      "metric_errors": differences}
        emit({"phase": "independent_numpy_forward_complete", "model": name, "seed": seed,
              "split": split_name, **forward_reports[split_name]})
    complete = (summary["status"] == "complete" and summary.get("complete") is True
                and updates == protocol["updates"] and set(metrics) == {"new_cal", "new_dev", "new_test"})
    if "new_test" in metrics and "classification_gate_pass" in summary:
        checks["classification_gate_recomputed"] = (
            summary["classification_gate_pass"] == (metrics["new_test"]["accuracy"] >= protocol["test_accuracy_gate"]))
    return {"schema": "hcsn-speech-independent-case-review-v1", "model": name, "seed": seed,
            "identities": identities, "official_case_directory": str(directory), "official_file_sha256": files,
            "completion_manifest": completion, "original_configuration_complete": complete,
            "original_classification_gate": summary.get("classification_gate_pass"),
            "budgets": BUDGETS, "checks": checks, "record_and_forward_checks_pass": all(checks.values()),
            "optimizer_errors": errors, "normalization_max_abs": normalization_error,
            "metrics": metrics, "forward": forward_reports, "reference_diagnostics": encoder.diagnostics(),
            "training_executed": False, "official_torch_model_imported": False,
            "scope": "Given retained raw gradients: independent clip and Adam replay. Metrics and complete final forward independently recomputed; this does not rederive all training gradients or repeat optimization."}


def math_sqrt(value):
    # Python's correctly rounded scalar sqrt avoids a new Torch dependency.
    import math
    return math.sqrt(value)


def review_aggregate(args, emit):
    protocol, identities = source_record(args.protocol)
    reviews = [json.loads(path.read_text()) for path in args.case_reviews]
    expected = {(name, seed) for name in protocol["models"] for seed in protocol["seeds"]}
    by_case = {(row["model"], row["seed"]): row for row in reviews}
    if len(by_case) != len(reviews) or set(by_case) != expected:
        raise ValueError("exactly all declared distinct case reviews required")
    if not all(row["original_configuration_complete"] and row["record_and_forward_checks_pass"]
               for row in reviews):
        raise ValueError("incomplete or inconsistent cases prevent a complete comparison")
    scores, accuracy = {}, {}
    speakers = None
    for name in protocol["models"]:
        score_rows, accuracy_rows = [], []
        for seed in protocol["seeds"]:
            row = by_case[name, seed]
            if row["identities"]["official_protocol_sha256"] != sha(args.protocol):
                raise ValueError("case review protocol mismatch")
            directory = Path(row["official_case_directory"])
            path = directory/"new_test_predictions.npz"
            if sha(path) != row["official_file_sha256"][path.name]:
                raise ValueError("official predictions changed after case review")
            arrays = read_npz(path)
            own, _, _ = independent_metrics(arrays)
            current_speakers = sorted(own["speaker_accuracy"])
            if speakers is None:
                speakers = current_speakers
            if speakers != current_speakers:
                raise ValueError("paired speaker sets differ")
            counts = [int(np.sum(arrays["speaker"] == speaker)) for speaker in speakers]
            if len(set(counts)) != 1:
                raise ValueError("frozen equal-weight speaker/global-average identity no longer holds")
            score_rows.append([own["speaker_accuracy"][speaker] for speaker in speakers])
            accuracy_rows.append(own["accuracy"])
        scores[name] = np.asarray(score_rows)
        accuracy[name] = np.asarray(accuracy_rows)
    uncertainty = protocol["uncertainty"]
    generator = np.random.Generator(np.random.PCG64(uncertainty["seed"]))
    indices = generator.integers(0, len(speakers),
                                (uncertainty["speaker_bootstrap_replicates"], len(speakers)))
    comparisons = {}
    for other in ("linearized_hcsn", "lif", "sdpa"):
        per_speaker = scores["hcsn"].mean(axis=0)-scores[other].mean(axis=0)
        draws = per_speaker[indices].mean(axis=1)
        interval = np.quantile(draws, [.025, .975], method="linear")
        seed_mean_difference = float(np.mean(accuracy["hcsn"]-accuracy[other]))
        comparison = {"seed_mean_accuracy_difference": seed_mean_difference,
                      "speaker_mean_accuracy_difference": float(per_speaker.mean()),
                      "speaker_differences": per_speaker.tolist(),
                      "paired_speaker_interval_95": interval.tolist(),
                      "bootstrap_differences": draws.tolist()}
        if other == "linearized_hcsn":
            gate = protocol["financial_ablation_gate"]
            comparison["predeclared_financial_gate_pass"] = bool(
                seed_mean_difference >= gate["minimum_seed_mean_accuracy_difference"]
                and interval[0] > gate["paired_speaker_interval_lower_min"])
        comparisons["hcsn_minus_"+other] = comparison
    emit({"phase": "paired_speaker_bootstrap_complete", "speakers": speakers,
          "replicates": len(indices), "cases": len(reviews)})
    return {"schema": "hcsn-speech-independent-aggregate-review-v1", "identities": identities,
            "case_review_sha256": {str(path): sha(path) for path in args.case_reviews},
            "all_declared_cases_complete_and_reviewed": True,
            "speakers": speakers, "seed_by_speaker_accuracy": {name: value.tolist() for name, value in scores.items()},
            "seed_accuracy": {name: value.tolist() for name, value in accuracy.items()},
            "bootstrap_speaker_indices": indices.tolist(), "comparisons": comparisons,
            "bootstrap_method": {"generator": "PCG64", "seed": uncertainty["seed"],
                                 "quantile_method": "linear", "quantiles": [.025, .975]},
            "classification_gates_by_model": {name: [
                by_case[name, seed]["original_classification_gate"] for seed in protocol["seeds"]]
                for name in protocol["models"]},
            "all_hcsn_classification_gates_pass": all(
                by_case["hcsn", seed]["original_classification_gate"] for seed in protocol["seeds"]),
            "training_executed": False,
            "scope": "Paired speaker uncertainty conditional on the three fixed seeds and historical panel. No probability ensembling, tuning or independent-utterance assumption."}


def main():
    parser = argparse.ArgumentParser()
    subparsers = parser.add_subparsers(dest="command", required=True)
    case = subparsers.add_parser("case")
    case.add_argument("--case-dir", type=Path, required=True)
    case.add_argument("--data-dir", type=Path, required=True)
    case.add_argument("--batch-size", type=int, default=64)
    case.add_argument("--completion-manifest", type=Path)
    aggregate = subparsers.add_parser("aggregate")
    aggregate.add_argument("--case-reviews", nargs="+", type=Path, required=True)
    for subparser in (case, aggregate):
        subparser.add_argument("--protocol", type=Path, required=True)
        subparser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists() or (args.command == "case" and args.output.resolve().is_relative_to(args.case_dir.resolve())):
        raise FileExistsError("fresh review output outside immutable original case required")
    if args.command == "case" and args.batch_size < 1:
        raise ValueError("positive independent replay batch size required")
    progress_path = args.output.with_suffix(".progress.jsonl")
    if progress_path.exists():
        raise FileExistsError("fresh review progress path required")
    started = time.perf_counter()

    def emit(record):
        row = {"elapsed_seconds": time.perf_counter()-started, **record}
        with progress_path.open("a") as stream:
            stream.write(json.dumps(row, allow_nan=False)+"\n")
        print(json.dumps(row, allow_nan=False), flush=True)

    try:
        result = review_case(args, emit) if args.command == "case" else review_aggregate(args, emit)
    except BaseException as error:
        result = {"schema": "hcsn-speech-independent-review-error-v1", "training_executed": False,
                  "record_and_forward_checks_pass": False,
                  "error": {"type": type(error).__name__, "message": str(error),
                            "traceback": traceback.format_exc()}}
    result.update(wall_seconds=time.perf_counter()-started, independent_review_sha256=sha(__file__))
    if progress_path.exists():
        result["progress_sha256"] = sha(progress_path)
    with args.output.open("x") as stream:
        json.dump(result, stream, indent=2, allow_nan=False)
        stream.write("\n")
    print(json.dumps({"output": str(args.output),
                      "record_and_forward_checks_pass": result.get("record_and_forward_checks_pass"),
                      "wall_seconds": result["wall_seconds"], "error": result.get("error")}, indent=2), flush=True)
    if "error" in result or result.get("record_and_forward_checks_pass") is False:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
