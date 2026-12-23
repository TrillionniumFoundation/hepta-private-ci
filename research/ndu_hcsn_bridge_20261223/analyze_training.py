"""Predeclared independent analysis of saved three-arm development outputs.

Read an already extracted trainer output directory with its direct file
manifest. Transport/archive verification remains a separate receipt. Never
import or execute the trainer, bridge, optimizer, or neural generator.

Usage: python analyze_training.py --results <trainer-output-directory>
  --original-archive <confirmation_results.zip>
  --training-protocol <TRAINING_PROTOCOL.json> --output <new-audit-directory>
"""
import argparse
import csv
import hashlib
import io
import json
import math
from pathlib import Path, PurePosixPath
import zipfile

import numpy as np

ANALYSIS_SHA = "ee95552d923304809a06aa087d1c8ca97a35420cddf503879ef661c21ee97407"
TRAINING_SHA = "91729152650dce04a93568daddd61e5cd0fd258534186042b9d9e546adee8aa9"
SEEDS = (1103, 2207, 3301)
ARMS = ("plain_mlp", "phase_fixed", "phase_trainable")
METRICS = ("expected_joint_quality", "expected_correct_label_probability", "argmax_accuracy", "weighted_pixel_mse")
PAIRS = ((2, 1), (2, 0), (1, 0))
WEIGHTS = {"encoder.0.weight": (32, 128), "encoder.0.bias": (32,),
    "encoder.2.weight": (16, 32), "encoder.2.bias": (16,),
    "text_head.weight": (10, 16), "text_head.bias": (10,),
    "image_head.weight": (64, 16), "image_head.bias": (64,)}
BODY = {"body/U_0": (4, 1), "body/bias_0": (4,), "body/U_1": (4, 4), "body/bias_1": (4,)}
ABS_TOL = REL_TOL = 1e-12


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def close(actual, expected, label):
    require(np.isfinite(actual).all() and np.isfinite(expected).all(), label+": nonfinite")
    np.testing.assert_allclose(actual, expected, rtol=REL_TOL, atol=ABS_TOL, equal_nan=False, err_msg=label)


def arrays(raw):
    with np.load(io.BytesIO(raw), allow_pickle=False) as loaded:
        return {name: loaded[name].copy() for name in loaded.files}


def load_results(root):
    root = root.resolve()
    raw = (root/"FILE_MANIFEST.json").read_bytes()
    manifest, files = json.loads(raw), {}
    for name, identity in manifest.items():
        path = PurePosixPath(name)
        require(not path.is_absolute() and ".." not in path.parts and "\\" not in name and ":" not in name,
                "Unsafe result member")
        resolved = (root/Path(*path.parts)).resolve()
        require(root in resolved.parents, "Result member escapes its root")
        value = resolved.read_bytes()
        require(len(value) == identity["bytes"] and sha(value) == identity["sha256"], "Result manifest mismatch: "+name)
        files[name] = value
    actual = {path.relative_to(root).as_posix() for path in root.rglob("*") if path.is_file()}
    require(actual == set(files) | {"FILE_MANIFEST.json"}, "Result manifest coverage mismatch")
    return files, sha(raw)


def derive_metrics(probabilities, image, target, label):
    n = len(label)
    require(probabilities.shape == (n, 10) and image.shape == target.shape == (n, 64), "Prediction shape mismatch")
    require(np.isfinite(probabilities).all() and np.isfinite(image).all(), "Nonfinite predictions")
    require(np.all((probabilities >= 0) & (probabilities <= 1)) and np.all((image >= 0) & (image <= 1)), "Prediction domain mismatch")
    require(np.max(np.abs(probabilities.sum(1)-1)) <= ABS_TOL, "Probability normalization mismatch")
    weight = 1+3*target
    mse = ((image-target)**2*weight).sum(1)/weight.sum(1)
    correct = probabilities[np.arange(n), label]
    return dict(expected_joint_quality=correct*(1-mse), expected_correct_label_probability=correct,
                argmax_accuracy=(probabilities.argmax(1) == label).astype(float), weighted_pixel_mse=mse)


def describe(values):
    values = np.asarray(values, float)
    return dict(mean=float(values.mean()), population_standard_deviation=float(values.std()),
        minimum=float(values.min()), maximum=float(values.max()), positive_count=int((values > 0).sum()),
        zero_count=int((values == 0).sum()), negative_count=int((values < 0).sum()))


def work_for(arm, rows, steps, training_rows=None):
    phase = arm != "plain_mlp"
    result = dict(cell_rhs_evaluations=64*steps*rows if phase else 0,
        scalar_channel_evaluations=72*steps*rows if phase else 0,
        rk4_cell_substeps=16*steps*rows if phase else 0,
        registered_dense_forward_macs=rows*(5792+20*steps if phase else 5792),
        phase_forward_calls=rows if phase else 0)
    if training_rows is not None:
        result.update(cell_jacobian_transposes=64*steps*training_rows if phase else 0,
                      affine_pullbacks=2*steps*training_rows if phase else 0)
    return result


def verify_evaluation(metrics, arm, rows, config):
    require(metrics["rows"] == rows and metrics["work"] == work_for(arm, rows, config["phase_steps"]), "Evaluation rows/work mismatch")
    require(metrics["batched_forward_calls"] == math.ceil(rows/config["evaluation_batch_size"]), "Evaluation batches mismatch")
    forward, total = metrics["model_forward_wall_seconds"], metrics["wall_seconds"]
    require(np.isfinite([forward, total]).all() and 0 < forward <= total, "Evaluation timing interval mismatch")
    close(metrics["model_forward_seconds_per_row"], forward/rows, "Forward time per row")
    for name in ("expected_joint_quality", "expected_accuracy", "weighted_pixel_mse", "argmax_accuracy"):
        require(np.isfinite(metrics[name]) and 0 <= metrics[name] <= 1, "Evaluation score domain mismatch")
    extent = metrics["phase_state_extent"]
    if arm == "plain_mlp":
        require(extent is None, "Plain MLP unexpectedly has phase states")
        return
    for prefix, count in (("endpoint", 8*(config["phase_steps"]+1)*rows), ("stage", 64*config["phase_steps"]*rows)):
        low, high = extent[prefix+"_x_min"], extent[prefix+"_x_max"]
        extension = extent[prefix+"_extension_count"]
        require(np.isfinite([low, high]).all() and low <= high, "Invalid phase range")
        require(extent[prefix+"_x_count"] == count and type(extension) is int and 0 <= extension <= count, "Phase range count mismatch")
        require((extension == 0) == (low > -.5 and high < 1.75), "Phase range/extension inconsistency")


def checkpoint(raw, arm):
    value = arrays(raw)
    shapes = WEIGHTS if arm == "plain_mlp" else {**WEIGHTS, **BODY}
    require(set(value) == set(shapes), "Checkpoint parameter set mismatch")
    for name, shape in shapes.items():
        require(value[name].shape == shape and value[name].dtype == np.float64
                and np.isfinite(value[name]).all(), "Checkpoint shape/dtype/domain mismatch: "+name)
    if arm != "plain_mlp":
        require(not value["body/U_0"].any() and np.max(np.abs(value["body/U_1"])) <= 1,
                "Frozen input weights or coupling box mismatch")
        require(all(np.max(np.abs(value[name])) <= 4 for name in ("body/bias_0", "body/bias_1")), "Body bias box mismatch")
    return value


def distance(left, right, keys):
    return float(np.sqrt(sum(np.sum((left[name]-right[name])**2) for name in keys)))


def parameter_changes(value, initial):
    result = {name: distance(value, initial, (name,)) for name in value}
    for label, keys in (("encoder_l2", [name for name in value if name.startswith("encoder.")]),
                        ("readout_l2", [name for name in value if "_head." in name]),
                        ("body_l2", [name for name in value if name.startswith("body/")]),
                        ("encoder_head_l2", list(WEIGHTS))):
        result[label] = distance(value, initial, keys)
    return result


def verify_arm(files, result, original, test, config):
    seed, arm, epochs = result["generator_seed"], result["arm"], config["epochs"]
    directory = f"models/seed_{seed}/{arm}"
    require(json.loads(files[directory+"/summary.json"]) == result, "Arm and top-level summaries differ")
    records = result["checkpoints"]
    require([item["epoch"] for item in records] == list(range(epochs+1)), "Incomplete epoch sequence")
    updates = math.ceil(1078/config["batch_size"])
    initial, snapshots, ranges = None, [], []
    training_wall, validation_wall = 0.0, 0.0
    for epoch, item in enumerate(records):
        count = updates if epoch else 0
        require(item["optimizer_updates"] == count and item["training_rows"] == (1078 if epoch else 0), "Epoch exposure differs")
        require(type(item["clipped_updates"]) is int and 0 <= item["clipped_updates"] <= count, "Invalid clipping count")
        projected = item["body_projection_coordinates"]
        require(type(projected) is int and 0 <= projected <= 24*count and (arm == "phase_trainable" or projected == 0), "Invalid body projection count")
        require(np.isfinite(item["gradient_norm_max"]) and item["gradient_norm_max"] >= 0, "Invalid gradient norm")
        require(np.isfinite(item["training_wall_seconds"]) and item["training_wall_seconds"] >= 0, "Invalid training timer")
        if not epoch:
            require(item["training_wall_seconds"] == item["gradient_norm_max"] == 0, "Epoch zero has updates")
        else:
            require(-1 <= item["online_preupdate_mean_loss"] <= 0, "Invalid online training objective")
        path = directory+f"/epoch_{epoch}.npz"
        require(item["checkpoint"] == path and sha(files[path]) == item["checkpoint_sha256"], "Checkpoint identity differs")
        require(json.loads(files[directory+f"/epoch_{epoch}.json"]) == item, "Epoch record differs")
        current = checkpoint(files[path], arm)
        if initial is None:
            initial = current
            for name in WEIGHTS:
                require(initial[name].tobytes() == original[name].astype(np.float64).tobytes(), "Initial encoder/readout differs")
        if arm == "phase_fixed":
            require(all(current[name].tobytes() == initial[name].tobytes() for name in BODY), "Fixed phase body changed")
        snapshots.append(current)
        verify_evaluation(item["validation"], arm, 359, config)
        training_wall += item["training_wall_seconds"]
        validation_wall += item["validation"]["wall_seconds"]
        if arm != "plain_mlp":
            ranges.append(dict(seed=seed, arm=arm, evaluation="validation", epoch=epoch,
                               **item["validation"]["phase_state_extent"]))
    chosen = max(range(epochs+1), key=lambda e: records[e]["validation"]["expected_joint_quality"])
    require(result["selected_epoch"] == chosen, "Validation-selected epoch differs")
    for name in ("checkpoint", "checkpoint_sha256"):
        require(result["selected_"+name] == records[chosen][name], "Selected checkpoint identity differs")
    require(result["selected_validation"] == records[chosen]["validation"], "Selected validation differs")
    require(result["total_optimizer_updates"] == epochs*updates and result["training_rows"] == epochs*1078, "Full exposure differs")
    require(result["trainable_parameters"] == 5914+(24 if arm == "phase_trainable" else 0), "Trainable count differs")
    require(result["held_phase_body_parameters"] == (24 if arm == "phase_fixed" else 0)
            and result["phase_frozen_U0_parameters"] == (0 if arm == "plain_mlp" else 4), "Held-parameter counts differ")
    require(result["computed_body_adjoint_even_when_not_updated"] == (arm == "phase_fixed"), "Fixed-body adjoint scope differs")
    parameters = {"selected": parameter_changes(snapshots[chosen], initial),
                  "last_update": parameter_changes(snapshots[-1], initial)}
    for prefix, name in (("selected", "selected"), ("final_update", "last_update")):
        close(result[prefix+"_encoder_head_parameter_delta_l2"], parameters[name]["encoder_head_l2"], "Encoder/readout change")
        close(result[prefix+"_body_parameter_delta_l2"], parameters[name]["body_l2"], "Body change")
    evaluations = result["selected_evaluation"]
    require(set(evaluations) == {"train", "test"}, "Selected evaluation splits differ")
    for split, rows in (("train", 1078), ("test", 360)):
        verify_evaluation(evaluations[split], arm, rows, config)
        if arm != "plain_mlp":
            ranges.append(dict(seed=seed, arm=arm, evaluation="selected_"+split, epoch=chosen,
                               **evaluations[split]["phase_state_extent"]))
    all_rows = epochs*1078+(epochs+1)*359+1078+360
    require(result["total_measured_work"] == work_for(arm, all_rows, config["phase_steps"], epochs*1078), "Total executed work differs")
    predictions = arrays(files[directory+"/test_predictions.npz"])
    require(set(predictions) == {"id", "probabilities", "image", "quality", "mse", "correct_probability"}, "Prediction fields differ")
    require(np.array_equal(predictions["id"], test["id"]), "Test image ordering differs")
    require(predictions["probabilities"].dtype == predictions["image"].dtype == np.float64, "Prediction precision differs")
    derived = derive_metrics(predictions["probabilities"], predictions["image"], test["target"], test["label"])
    saved = {"quality": "expected_joint_quality", "mse": "weighted_pixel_mse", "correct_probability": "expected_correct_label_probability"}
    errors = {}
    for name, metric in saved.items():
        require(predictions[name].shape == (360,), "Saved per-row metric shape differs")
        close(predictions[name], derived[metric], "Saved per-row "+name)
        errors[name] = float(np.max(np.abs(predictions[name]-derived[metric])))
    summary_names = {"expected_correct_label_probability": "expected_accuracy"}
    for metric, values in derived.items():
        close(evaluations["test"][summary_names.get(metric, metric)], values.mean(), "Test summary "+metric)
    metric_row = dict(seed=seed, arm=arm, selected_epoch=chosen, distinct_image_ids=360,
                     generator_initializations=1, **{name: float(value.mean()) for name, value in derived.items()})
    cost = dict(seed=seed, arm=arm, selected_epoch=chosen, epochs=epochs, updates=epochs*updates,
        training_row_exposure=epochs*1078, training_wall_seconds=training_wall,
        all_validation_wall_seconds=validation_wall,
        selected_train_total_evaluation_seconds=evaluations["train"]["wall_seconds"],
        selected_test_total_evaluation_seconds=evaluations["test"]["wall_seconds"],
        selected_test_model_forward_seconds=evaluations["test"]["model_forward_wall_seconds"],
        selected_test_model_forward_seconds_per_row=evaluations["test"]["model_forward_seconds_per_row"],
        clipped_updates=sum(item["clipped_updates"] for item in records),
        projected_coordinates=sum(item["body_projection_coordinates"] for item in records),
        **{"all_"+name: value for name, value in result["total_measured_work"].items()},
        **{"selected_test_"+name: value for name, value in evaluations["test"]["work"].items()})
    selection = dict(seed=seed, arm=arm, selected_epoch=chosen,
        validation_quality_by_epoch=[item["validation"]["expected_joint_quality"] for item in records],
        selected_checkpoint_sha256=result["selected_checkpoint_sha256"],
        selected_train_summary_from_producer=evaluations["train"], parameter_changes=parameters,
        maximum_prediction_metric_recompute_error=errors)
    return derived, metric_row, cost, selection, ranges


def load_inputs(files, archive_path, protocol_path, analysis, here):
    protocol_raw = protocol_path.read_bytes()
    protocol = json.loads(protocol_raw)
    execution = json.loads(files["execution_inputs.json"])
    require(sha(protocol_raw) == TRAINING_SHA and protocol["status"] == "frozen" and protocol == execution["protocol"]
            and sha(protocol_raw) == execution["protocol_sha256"], "Training protocol is not the sealed frozen object")
    require(protocol["generator_seeds"] == list(SEEDS) and protocol["arms"] == list(ARMS)
            and protocol["rows"] == analysis["rows"], "Training design differs")
    config = protocol["training"]
    require(all(type(config[key]) is int and config[key] >= 1 for key in
                ("epochs", "batch_size", "evaluation_batch_size")) and config["phase_steps"] == 4, "Training integer profile differs")
    require(protocol["objective"]["resource_fee_in_loss"] == 0, "Unexpected resource-priced objective")
    sources = execution["source_sha256"]
    require(set(sources) == {"bridge.py", "source_loader.py", "qualify_bridge.py", "train_three_arm.py",
                            "SOURCE_MANIFEST.json", "QUALIFICATION_PROTOCOL.json"}, "Source identity coverage differs")
    require(sources["train_three_arm.py"] == analysis["trainer_sha256"]
            and sources["bridge.py"] == analysis["bridge_sha256"], "Predeclared source identity differs")
    for name, expected in sources.items():
        require(name in ("bridge.py", "source_loader.py", "qualify_bridge.py", "train_three_arm.py",
                         "SOURCE_MANIFEST.json", "QUALIFICATION_PROTOCOL.json"), "Unexpected source identity path")
        require(sha((here/name).read_bytes()) == expected, "Qualified local source differs: "+name)
    qualification = json.loads(files["runtime_bridge_qualification.json"])
    require(sha((here/"evidence"/"qualification.json").read_bytes()) == protocol["qualification_sha256"],
            "Original qualification identity differs")
    require(qualification["passed"] and qualification["source_ref"] == protocol["source_ref"], "Runtime bridge qualification failed")
    for name, expected in qualification["local_source_sha256"].items():
        require(sources[name] == expected, "Runtime qualification source differs")
    plain = json.loads(files["plain_qualification.json"])
    require(plain["passed"] and plain["qualification_only"] and plain["training_rows"] == 2
            and {entry["name"] for entry in plain["directions"]} == set(WEIGHTS), "Plain runtime qualification differs")
    require(plain["zero_step_max_absolute"] <= 2e-13
            and max(entry["scaled_error"] for entry in plain["directions"]) <= 2e-7, "Plain runtime qualification tolerance failed")
    raw = archive_path.read_bytes()
    require(sha(raw) == analysis["original_archive_sha256"] == protocol["archive_sha256"]
            == execution["archive_sha256"], "Original input archive identity differs")
    read_identities = json.loads(files["read_members.json"])
    expected_members = {"old_bundle/data/"+name+".npz" for name in
                        ("train", "validation_inputs", "validation_targets", "test_inputs", "test_targets")}
    expected_members.update(f"old_bundle/run/training/seed_{seed}/joint.npz" for seed in SEEDS)
    require(set(read_identities) == expected_members, "Input member coverage differs")
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        for name, identity in read_identities.items():
            value = archive.read(name)
            require(len(value) == identity["bytes"] and sha(value) == identity["sha256"], "Read input member differs")
        test = arrays(archive.read("old_bundle/data/test_targets.npz"))
        observed = arrays(archive.read("old_bundle/data/test_inputs.npz"))
        require(np.array_equal(test["id"], observed["id"]) and len(np.unique(test["id"])) == 360, "Test input/target image IDs differ")
        weights = {seed: arrays(archive.read(f"old_bundle/run/training/seed_{seed}/joint.npz")) for seed in SEEDS}
    test["target"] = test["target"].astype(float)
    require(test["label"].shape == (360,) and np.issubdtype(test["label"].dtype, np.integer)
            and np.isin(test["label"], np.arange(10)).all(), "Target labels differ")
    require(test["target"].shape == (360, 64) and np.isfinite(test["target"]).all()
            and np.all((test["target"] >= 0) & (test["target"] <= 1)), "Target pixel domain differs")
    return protocol, sha(protocol_raw), test, weights, sources


def analyze(files, archive_path, protocol_path, output, manifest_sha):
    here = Path(__file__).resolve().parent
    analysis_raw = (here/"ANALYSIS_PROTOCOL.json").read_bytes()
    require(sha(analysis_raw) == ANALYSIS_SHA, "Predeclared analysis protocol changed")
    analysis = json.loads(analysis_raw)
    summary = json.loads(files["summary.json"])
    require(summary.get("completed") is True, "Training incomplete: "+str(summary.get("error_type", "unknown")))
    protocol, protocol_sha, test, weights, sources = load_inputs(files, archive_path, protocol_path, analysis, here)
    config = protocol["training"]
    require(summary["completed"] and summary["protocol_sha256"] == protocol_sha, "Training incomplete or protocol differs")
    require(0 < summary["workload_wall_seconds"] <= protocol["workload_wall_cap_seconds"], "Workload cap exceeded")
    lookup = {(item["generator_seed"], item["arm"]): item for item in summary["results"]}
    require(len(summary["results"]) == len(lookup) == 9
            and set(lookup) == {(seed, arm) for seed in SEEDS for arm in ARMS}, "Missing/duplicate seed-arm result")
    metrics = {name: np.empty((3, 3, 360), float) for name in METRICS}
    rows, costs, selections, ranges = [], [], [], []
    for si, seed in enumerate(SEEDS):
        phase_initial = [checkpoint(files[f"models/seed_{seed}/{arm}/epoch_0.npz"], arm) for arm in ARMS[1:]]
        require(all(phase_initial[0][name].tobytes() == phase_initial[1][name].tobytes() for name in BODY),
                "Fixed/trainable phase bodies have different initial bytes")
        for ai, arm in enumerate(ARMS):
            values, row, cost, selection, extent = verify_arm(files, lookup[seed, arm], weights[seed], test, config)
            for name, value in values.items():
                metrics[name][si, ai] = value
            rows.append(row); costs.append(cost); selections.append(selection); ranges.extend(extent)
    combined_wall = sum(row["training_wall_seconds"]+row["all_validation_wall_seconds"]
        +row["selected_train_total_evaluation_seconds"]+row["selected_test_total_evaluation_seconds"] for row in costs)
    require(combined_wall <= summary["workload_wall_seconds"], "Disjoint arm timers exceed workload wall time")
    for ai, arm in enumerate(ARMS):
        rows.append(dict(seed="pooled", arm=arm, selected_epoch=None, distinct_image_ids=360,
            generator_initializations=3, **{name: float(value[:, ai].mean()) for name, value in metrics.items()}))
    comparisons, cost_comparisons, saved = [], [], dict(id=test["id"], label=test["label"],
        seed=np.asarray(SEEDS), arm=np.asarray(ARMS), pair=np.asarray([[ARMS[a], ARMS[b]] for a, b in PAIRS]))
    for name, value in metrics.items():
        differences = np.stack([value[:, left]-value[:, right] for left, right in PAIRS])
        saved[name] = value
        saved[name+"_paired_difference"] = differences
        saved[name+"_paired_seed_average"] = differences.mean(1)
        for pi, (left, right) in enumerate(PAIRS):
            for si, seed in enumerate(SEEDS):
                comparisons.append(dict(left=ARMS[left], right=ARMS[right], seed=seed, metric=name,
                    image_ids=360, **describe(differences[pi, si])))
            comparisons.append(dict(left=ARMS[left], right=ARMS[right], seed="pooled", metric=name,
                image_ids=360, **describe(differences[pi].mean(0))))
    existing_names = {"expected_joint_quality": "expected_joint_quality",
                      "expected_correct_label_probability": "expected_accuracy", "weighted_pixel_mse": "weighted_pixel_mse"}
    for left, right in PAIRS:
        reported = summary["comparisons"][ARMS[left]+"_minus_"+ARMS[right]]
        require([entry["seed"] for entry in reported["seeds"]] == list(SEEDS), "Comparison seed order differs")
        for metric, reported_name in existing_names.items():
            delta = (metrics[metric][:, left]-metrics[metric][:, right]).mean(1)
            close([entry[reported_name] for entry in reported["seeds"]], delta, "Reported per-seed comparison")
            close(reported["mean"][reported_name], delta.mean(), "Reported pooled comparison")
        for si, seed in enumerate(SEEDS):
            a, b = costs[si*3+left], costs[si*3+right]
            require(a["training_wall_seconds"] > 0 and b["training_wall_seconds"] > 0, "Nonpositive training timer")
            cost_comparisons.append(dict(seed=seed, left=ARMS[left], right=ARMS[right],
                training_time_ratio_left_over_right=a["training_wall_seconds"]/b["training_wall_seconds"],
                selected_test_forward_time_ratio_left_over_right=a["selected_test_model_forward_seconds"]/b["selected_test_model_forward_seconds"]))
    for name, table in (("selected_metrics.csv", rows), ("paired_comparisons.csv", comparisons), ("costs_and_updates.csv", costs)):
        with (output/name).open("x", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=list(table[0]), lineterminator="\n")
            writer.writeheader(); writer.writerows(table)
    np.savez_compressed(output/"paired_test_metrics.npz", **saved)
    return dict(schema="hepta.ndu.hcsn-bridge.training-analysis.v1", passed=True,
        analysis_protocol_sha256=ANALYSIS_SHA, training_protocol_sha256=protocol_sha,
        original_archive_sha256=analysis["original_archive_sha256"], result_manifest_sha256=manifest_sha,
        source_sha256=sources, checker_sha256=sha(Path(__file__).read_bytes()),
        epochs=config["epochs"], selected_seed_arm_checkpoints=9,
        verified_epoch_checkpoints=9*(config["epochs"]+1), distinct_test_image_ids=360,
        fixed_and_trainable_initial_body_bytes_equal=True,
        seed_predictions_per_arm=1080, total_seed_arm_predictions=3240,
        seed_predictions_are_independent_samples=False,
        workload_wall_seconds=summary["workload_wall_seconds"], summed_disjoint_arm_wall_seconds=combined_wall,
        selected_metrics=rows, paired_comparisons=comparisons, cost_comparisons=cost_comparisons,
        checkpoint_selection_and_parameter_changes=selections, evaluation_state_ranges=ranges,
        output_sha256={path.name: sha(path.read_bytes()) for path in sorted(output.iterdir()) if path.is_file()},
        limitations=[analysis["scope"], analysis["independence"], analysis["costs_and_dynamics"]["state_range_limits"],
                     analysis["costs_and_dynamics"]["work_counter_limits"], analysis["costs_and_dynamics"]["timing_limits"],
                     "Validation selection is independently reconstructed from recorded validation scalars; validation generator outputs and Adam steps are not replayed.",
                     "State range aggregates and runtime qualification receipts are checked for consistency, not independently regenerated.",
                     "No confidence interval or significance test is added; pooled paired differences average seeds within each image."])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--results", type=Path, required=True, help="Extracted trainer output containing its direct FILE_MANIFEST.json")
    parser.add_argument("--original-archive", type=Path, required=True)
    parser.add_argument("--training-protocol", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    require(args.results.resolve() not in args.output.resolve().parents and args.results.resolve() != args.output.resolve(),
            "Audit output must not overlap the immutable input result tree")
    args.output.mkdir(parents=True, exist_ok=False)
    try:
        files, manifest_sha = load_results(args.results)
        result = analyze(files, args.original_archive, args.training_protocol, args.output, manifest_sha)
    except Exception as error:
        message = str(error)
        for name in ("results", "original_archive", "training_protocol", "output"):
            message = message.replace(str(getattr(args, name).resolve()), "<"+name+">")
            message = message.replace(str(getattr(args, name)), "<"+name+">")
        message = message.replace(str(Path(__file__).resolve().parent), "<analysis_source>")
        result = dict(schema="hepta.ndu.hcsn-bridge.training-analysis.v1", passed=False,
            analysis_protocol_sha256=ANALYSIS_SHA, checker_sha256=sha(Path(__file__).read_bytes()),
            error_type=type(error).__name__, error=message)
    with (args.output/"AUDIT_SUMMARY.json").open("x") as stream:
        json.dump(result, stream, indent=2, sort_keys=True, allow_nan=False)
        stream.write("\n")
    print(json.dumps(dict(passed=result["passed"], audit_summary_sha256=sha((args.output/"AUDIT_SUMMARY.json").read_bytes()))))
    if not result["passed"]:
        raise SystemExit(1)
