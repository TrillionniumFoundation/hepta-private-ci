"""Export target-blind generated outputs, then score frozen outputs separately."""

import argparse
import hashlib
import io
import json
import math
import time
import warnings
from pathlib import Path

import numpy as np
from PIL import Image
import sklearn
from sklearn.linear_model import LogisticRegression
import torch

from model import JointDigitsModel


ROUTES = ("", "T", "TI", "I", "IT")


def read_npz(path):
    raw = Path(path).read_bytes()
    with np.load(io.BytesIO(raw), allow_pickle=False) as data:
        arrays = {name: data[name].copy() for name in data.files}
    return arrays, hashlib.sha256(raw).hexdigest()


def write_npz(path, arrays):
    with path.open("xb") as handle:
        np.savez_compressed(handle, **arrays)


def write_json(path, data):
    with path.open("x", encoding="utf-8") as handle:
        json.dump(data, handle, sort_keys=True, indent=2, allow_nan=False)
        handle.write("\n")


def evaluator(path, train_path):
    """Fit once using clean training images; reuse exactly those saved bytes."""
    train, train_sha = read_npz(train_path)
    if set(train) != {"x", "target", "label", "id"} or train["target"].shape != (1078, 64):
        raise ValueError("evaluator requires the frozen training archive")
    if train["label"].shape != (1078,) or train["id"].shape != (1078,):
        raise ValueError("unexpected evaluator training label or identifier shape")
    path = Path(path)
    if not path.exists():
        classifier = LogisticRegression(C=10, max_iter=1000, random_state=20261220)
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always")
            classifier.fit(train["target"], train["label"])
        arrays = {"coef": classifier.coef_, "intercept": classifier.intercept_,
                  "classes": classifier.classes_, "n_iter": classifier.n_iter_,
                  "train_sha256": np.asarray(train_sha), "C": np.asarray(10.0),
                  "max_iter": np.asarray(1000), "random_state": np.asarray(20261220),
                  "sklearn_version": np.asarray(sklearn.__version__),
                  "warnings": np.asarray([str(item.message) for item in caught], dtype="U512")}
        path.parent.mkdir(parents=True, exist_ok=True)
        write_npz(path, arrays)
    saved, digest = read_npz(path)
    if str(saved["train_sha256"]) != train_sha:
        raise ValueError("evaluator was fitted to different training bytes")
    if (float(saved["C"]), int(saved["max_iter"]), int(saved["random_state"])) != (10.0, 1000, 20261220):
        raise ValueError("evaluator hyperparameters differ from the fixed protocol")
    if saved["coef"].shape != (10, 64) or not np.array_equal(saved["classes"], np.arange(10)):
        raise ValueError("unexpected evaluator shape or classes")
    return saved, digest, train_sha, train["id"]


def export_outputs(args):
    started = time.perf_counter()
    destination = Path(args.output_dir)
    if destination.exists():
        raise FileExistsError(destination)
    inputs, input_sha = read_npz(args.inputs)
    state, checkpoint_sha = read_npz(args.checkpoint)
    if set(inputs) != {"x", "id"} or inputs["x"].shape != (len(inputs["id"]), 128):
        raise ValueError("export accepts only matching x and id input arrays")
    if len(inputs["id"]) == 0 or inputs["id"].dtype != np.int64 or (inputs["id"] < 0).any():
        raise ValueError("input identifiers must be nonempty nonnegative int64")
    if inputs["x"].dtype != np.float32 or not np.isfinite(inputs["x"]).all():
        raise ValueError("invalid observed input features")
    if len(np.unique(inputs["id"])) != len(inputs["id"]):
        raise ValueError("duplicate input identifiers")
    if any(array.dtype != np.float32 for array in state.values()):
        raise ValueError("checkpoint must contain float32 model state only")
    torch.set_num_threads(2)
    model = JointDigitsModel()
    model.load_state_dict({name: torch.from_numpy(value) for name, value in state.items()}, strict=True)
    model.eval()
    evaluator_started = time.perf_counter()
    saved_evaluator, evaluator_sha, train_sha, train_ids = evaluator(args.evaluator, args.train)
    evaluator_seconds = time.perf_counter() - evaluator_started
    if np.intersect1d(inputs["id"], train_ids).size:
        raise ValueError("held-out export identifiers overlap the training set")
    source_dir = Path(__file__).resolve().parent
    source_sha = {name: hashlib.sha256((source_dir / name).read_bytes()).hexdigest()
                  for name in ("data.py", "model.py", "train.py", "test_joint.py", "evaluate.py")}
    destination.mkdir(parents=True, exist_ok=False)
    with (destination / "evaluator.npz").open("xb") as handle:
        handle.write(Path(args.evaluator).read_bytes())
    chunks = {name: [] for name in ("mass", "base_mass", "token", "image")}
    metadata = None
    enumeration_started = time.perf_counter()
    with torch.no_grad():
        for offset in range(0, len(inputs["id"]), 16):
            outputs = model.outcomes(torch.from_numpy(inputs["x"][offset:offset + 16]))
            if tuple(item["route"] for item in outputs) != ROUTES:
                raise ValueError("unexpected terminal route order")
            for name in chunks:
                chunks[name].append(np.concatenate([item[name].cpu().numpy() for item in outputs], axis=1))
            current = {
                name: np.concatenate([np.full(item["mass"].shape[1], item[name], dtype=dtype)
                                      for item in outputs])
                for name, dtype in (("route", "U2"), ("macs", np.int64), ("static_macs", np.int64))
            }
            if metadata is not None and any(not np.array_equal(current[k], metadata[k]) for k in current):
                raise ValueError("terminal layout changed between input batches")
            metadata = current
    law = {name: np.concatenate(values, axis=0) for name, values in chunks.items()}
    law.update(metadata)
    law["id"] = inputs["id"]
    law["observed_pixels"] = inputs["x"][:, :64].copy()
    write_npz(destination / "terminal_law.npz", law)
    enumeration_seconds = time.perf_counter() - enumeration_started
    samples = {"id": inputs["id"]}
    mode_seconds = {}
    with (destination / "traces.jsonl").open("x", encoding="utf-8") as trace_file:
        for mode in ("stochastic", "greedy_actor"):
            mode_started = time.perf_counter()
            records = {name: [] for name in ("token", "image_uint8", "macs", "route", "forced_stop")}
            for index, sample_id in enumerate(inputs["id"]):
                sample_seed = int(np.random.SeedSequence([20261220, args.seed, int(sample_id)]).
                                  generate_state(1, dtype=np.uint64)[0])
                generator = torch.Generator().manual_seed(sample_seed)
                output = model.sampled_rollout(torch.from_numpy(inputs["x"][index:index + 1]),
                                               generator, greedy=mode == "greedy_actor")
                pixels = np.rint(output["image"].cpu().numpy() * 255.0).clip(0, 255).astype(np.uint8)
                for name in records:
                    records[name].append(pixels if name == "image_uint8" else output[name])
                trace_file.write(json.dumps({"id": int(sample_id), "mode": mode,
                                             "seed": sample_seed, "trace": output["trace"]},
                                            sort_keys=True, allow_nan=False) + "\n")
            for name, values in records.items():
                samples[f"{mode}_{name}"] = np.asarray(values)
            grid = np.full((math.ceil(len(inputs["id"]) / 20) * 8, 20 * 8), 255, dtype=np.uint8)
            for index, pixels in enumerate(records["image_uint8"]):
                row, column = divmod(index, 20)
                grid[row * 8:(row + 1) * 8, column * 8:(column + 1) * 8] = pixels.reshape(8, 8)
            Image.fromarray(grid).save(destination / f"{mode}.png")
            mode_seconds[mode] = time.perf_counter() - mode_started
    write_npz(destination / "sampled_outputs.npz", samples)
    files = {path.name: {"sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
                         "bytes": path.stat().st_size}
             for path in sorted(destination.iterdir()) if path.is_file()}
    manifest = {"schema": "hepta.ndu.joint-digits.exports.v1", "inputs_sha256": input_sha,
                "checkpoint_sha256": checkpoint_sha, "training_seed": args.seed,
                "train_sha256": train_sha, "evaluator_sha256": evaluator_sha,
                "evaluator_iterations": saved_evaluator["n_iter"].tolist(),
                "evaluator_warnings": saved_evaluator["warnings"].tolist(),
                "source_sha256": source_sha, "files": files, "input_count": len(inputs["id"]),
                "evaluation_targets_read": False, "grid_columns": 20,
                "grid_order": "input id array order; unfilled final cells are white",
                "sample_seed": "SeedSequence([20261220, training_seed, id]); reused across modes/arms",
                "uint8_encoding": "round-to-nearest-even(255*sigmoid_image), clipped to [0,255]",
                "timings_seconds": {"total": time.perf_counter() - started,
                                    "evaluator_setup": evaluator_seconds,
                                    "enumeration_and_save": enumeration_seconds, **mode_seconds},
                "timing_scope": "all component durations are included in total; includes Python and IO",
                "mac_scope": "registered linear-layer MACs, excluding activations, sampling and IO"}
    write_json(destination / "manifest.json", manifest)
    return {"status": "exported", "inputs": len(inputs["id"]), "files": len(files)}


def independent_metrics(image, token, macs, target, label, classifier):
    """NumPy scoring; does not call the model's loss or pixel-error function."""
    image = image.astype(np.float64)
    if any(not np.isfinite(value).all() or ((value < 0) | (value > 1)).any()
           for value in (image, target)):
        raise ValueError("images and targets must be finite and lie in [0,1]")
    weights = 1.0 + 3.0 * target[:, None, :]
    mse = ((image - target[:, None, :]) ** 2 * weights).sum(-1) / weights.sum(-1)
    correct_text = token == label[:, None]
    image_class = classifier["classes"][(image @ classifier["coef"].T + classifier["intercept"]).argmax(-1)]
    correct_image = image_class == label[:, None]
    reward = correct_text * (1.0 - mse)
    costs = np.broadcast_to(macs, reward.shape)
    return {"utility": reward - 0.05 * costs / 10000.0, "G": reward,
            "text_accuracy": correct_text.astype(np.float64), "weighted_mse": mse,
            "image_classifier_accuracy": correct_image.astype(np.float64),
            "text_image_consistency": (token == image_class).astype(np.float64),
            "joint_success": (correct_text & correct_image & (mse <= 0.08)).astype(np.float64),
            "expected_macs": costs}


def score_outputs(args):
    source = Path(args.export_dir)
    destination = Path(args.output_dir)
    if destination.exists():
        raise FileExistsError(destination)
    manifest = json.loads((source / "manifest.json").read_text())
    scorer_sha = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    if scorer_sha != manifest["source_sha256"]["evaluate.py"]:
        raise ValueError("scoring source differs from the source fixed before export")
    for name, entry in manifest["files"].items():
        if Path(name).name != name or hashlib.sha256((source / name).read_bytes()).hexdigest() != entry["sha256"]:
            raise ValueError(f"export identity mismatch: {name}")
    law, _ = read_npz(source / "terminal_law.npz")
    samples, _ = read_npz(source / "sampled_outputs.npz")
    classifier, classifier_sha = read_npz(source / "evaluator.npz")
    targets, target_sha = read_npz(args.targets)
    if set(targets) != {"target", "label", "id"}:
        raise ValueError("targets must contain target, label and id")
    count = len(law["id"])
    if targets["target"].shape != (count, 64) or targets["label"].shape != (count,):
        raise ValueError("unexpected target shapes")
    if not np.array_equal(law["id"], targets["id"]) or not np.array_equal(samples["id"], law["id"]):
        raise ValueError("target and output identifiers or order differ")
    if not np.isfinite(targets["target"]).all() or not np.isin(targets["label"], np.arange(10)).all():
        raise ValueError("invalid independent target values")
    if classifier_sha != manifest["evaluator_sha256"]:
        raise ValueError("scoring evaluator differs from the frozen export evaluator")
    for name in ("mass", "base_mass", "image"):
        if not np.isfinite(law[name]).all():
            raise ValueError(f"nonfinite terminal data: {name}")
    if (law["mass"] < 0).any() or (law["base_mass"] < 0).any():
        raise ValueError("negative outcome mass")
    mass_error = float(np.abs(law["mass"].sum(1, dtype=np.float64) - 1).max())
    if mass_error > 2e-6:
        raise ValueError("controlled outcome law is not normalized")
    leaf = independent_metrics(law["image"], law["token"], law["macs"],
                               targets["target"], targets["label"], classifier)
    observed = law["observed_pixels"]
    if observed.shape != (count, 64) or not np.isfinite(observed).all() or ((observed < 0) | (observed > 1)).any():
        raise ValueError("invalid exported observed pixels")
    reference_correct = {}
    for name, pixels in (("clean_target", targets["target"]), ("corrupted_input", observed)):
        prediction = classifier["classes"][(pixels @ classifier["coef"].T + classifier["intercept"]).argmax(-1)]
        reference_correct[name] = (prediction == targets["label"]).astype(np.float64)
    rows = {"learned_expected": {name: (law["mass"] * values).sum(1)
                                 for name, values in leaf.items()}}
    for route in ROUTES:
        selected = law["route"] == route
        route_name = route or "STOP"
        rows["learned_expected"][f"route_probability_{route_name}"] = law["mass"][:, selected].sum(1)
        base = law["base_mass"][:, selected]
        if not np.allclose(base.sum(1), 1, atol=2e-6, rtol=0):
            raise ValueError("fixed-route base law is not normalized")
        fixed = {name: values[:, selected] for name, values in leaf.items()}
        fixed["expected_macs"] = np.broadcast_to(law["static_macs"][selected], base.shape)
        fixed["utility"] = fixed["G"] - 0.05 * fixed["expected_macs"] / 10000.0
        policy = f"static_{route_name}"
        rows[policy] = {name: (base * values).sum(1) for name, values in fixed.items()}
        for other in ROUTES:
            rows[policy][f"route_probability_{other or 'STOP'}"] = np.full(count, float(route == other))
    for mode in ("stochastic", "greedy_actor"):
        image = samples[f"{mode}_image_uint8"].astype(np.float64)[:, None, :] / 255.0
        metrics = independent_metrics(image, samples[f"{mode}_token"][:, None],
                                      samples[f"{mode}_macs"][:, None],
                                      targets["target"], targets["label"], classifier)
        rows[f"sampled_{mode}"] = {name: value[:, 0] for name, value in metrics.items()}
        for route in ROUTES:
            rows[f"sampled_{mode}"][f"route_probability_{route or 'STOP'}"] = (
                samples[f"{mode}_route"] == route).astype(np.float64)
    destination.mkdir(parents=True, exist_ok=False)
    per_input = {"id": law["id"], "label": targets["label"]}
    per_input.update({f"evaluator::{name}_correct": value for name, value in reference_correct.items()})
    per_input.update({f"{policy}::{name}": values
                      for policy, metrics in rows.items() for name, values in metrics.items()})
    write_npz(destination / "per_input_metrics.npz", per_input)
    summary = {"schema": "hepta.ndu.joint-digits.scores.v1", "input_count": count,
               "targets_sha256": target_sha, "evaluator_sha256": classifier_sha,
               "export_manifest_sha256": hashlib.sha256((source / "manifest.json").read_bytes()).hexdigest(),
               "score_source_sha256": scorer_sha,
               "per_input_metrics_sha256": hashlib.sha256((destination / "per_input_metrics.npz").read_bytes()).hexdigest(),
               "controlled_mass_max_error": mass_error,
               "evaluator_checks": {f"{name}_accuracy": float(value.mean())
                                    for name, value in reference_correct.items()},
               "image_metric": "train-only external logistic classifier; no writer-independent claim",
               "sample_metric": "one generated uint8 image/token per input per mode",
               "static_selection": "none here; choose on validation and freeze before test comparison",
               "policies": {policy: {name: float(np.mean(value)) for name, value in metrics.items()}
                            for policy, metrics in rows.items()}}
    write_json(destination / "summary.json", summary)
    return {"status": "scored", "inputs": count, "policies": list(rows)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    subparsers = parser.add_subparsers(dest="command", required=True)
    export = subparsers.add_parser("export")
    for name in ("checkpoint", "inputs", "train", "evaluator", "output-dir"):
        export.add_argument(f"--{name}", type=Path, required=True)
    export.add_argument("--seed", type=int, choices=(1103, 2207, 3301), required=True)
    score = subparsers.add_parser("score")
    for name in ("export-dir", "targets", "output-dir"):
        score.add_argument(f"--{name}", type=Path, required=True)
    args = parser.parse_args()
    result = export_outputs(args) if args.command == "export" else score_outputs(args)
    print(json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    main()
