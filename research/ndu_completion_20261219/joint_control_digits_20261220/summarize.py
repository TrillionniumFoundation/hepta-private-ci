"""Freeze validation static choices, then summarize paired held-out image metrics."""

import argparse
import hashlib
import io
import json
from pathlib import Path

import numpy as np

SEEDS = (1103, 2207, 3301)
ARMS = ("controller_only", "supervised_controller", "joint", "joint_frozen_encoder")
STATICS = tuple("static_" + route for route in ("STOP", "T", "TI", "I", "IT"))


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8") as handle:
        json.dump(value, handle, indent=2, sort_keys=True, allow_nan=False)
        handle.write("\n")


def read_score(root, split, seed, arm, count):
    directory = root / split / str(seed) / arm
    raw = (directory / "summary.json").read_bytes()
    summary = json.loads(raw)
    payload = (directory / "per_input_metrics.npz").read_bytes()
    if summary["input_count"] != count or hashlib.sha256(payload).hexdigest() != summary["per_input_metrics_sha256"]:
        raise ValueError(f"score count or metric identity mismatch: {directory}")
    with np.load(io.BytesIO(payload), allow_pickle=False) as archive:
        metrics = {key: archive[key].copy() for key in archive.files}
    if metrics["id"].shape != (count,) or len(np.unique(metrics["id"])) != count:
        raise ValueError(f"invalid input identifiers: {directory}")
    for policy, values in summary["policies"].items():
        for name, value in values.items():
            array = metrics[f"{policy}::{name}"]
            if array.shape != (count,) or not np.isfinite(array).all() or not np.isclose(array.mean(), value, rtol=1e-8, atol=1e-10):
                raise ValueError(f"summary and per-input metric disagree: {directory}/{policy}/{name}")
    for name, value in summary["evaluator_checks"].items():
        array = metrics["evaluator::" + name.replace("_accuracy", "_correct")]
        if array.shape != (count,) or not np.isclose(array.mean(), value, rtol=1e-8, atol=1e-10):
            raise ValueError(f"evaluator reference metric mismatch: {directory}")
    return summary, metrics, hashlib.sha256(raw).hexdigest()


def select(args):
    selected, reference_ids, evaluator_sha = {}, None, None
    for seed in SEEDS:
        selected[str(seed)] = {}
        for arm in ARMS:
            summary, metrics, summary_sha = read_score(args.scores_root, "validation", seed, arm, 359)
            if reference_ids is None:
                reference_ids, evaluator_sha = metrics["id"], summary["evaluator_sha256"]
            if not np.array_equal(reference_ids, metrics["id"]) or evaluator_sha != summary["evaluator_sha256"]:
                raise ValueError("validation inputs or external evaluator differ across arms/seeds")
            utilities = {policy: summary["policies"][policy]["utility"] for policy in STATICS}
            chosen = max(STATICS, key=utilities.__getitem__)
            selected[str(seed)][arm] = {"selected_policy": chosen, "all_validation_utilities": utilities,
                                       "validation_summary_sha256": summary_sha}
    result = {"schema": "hepta.ndu.joint-digits.static-selection.v1", "selections": selected,
              "validation_input_count": 359, "tie_order": list(STATICS), "tie_rule": "first exact numeric tie",
              "evaluator_sha256": evaluator_sha, "source_sha256": sha(Path(__file__)),
              "test_scores_read": False}
    write_json(args.output_file, result)
    return {"status": "selected", "selection_sha256": sha(args.output_file), "test_scores_read": False}


def summarize(args):
    raw = args.selection.read_bytes()
    selection_sha = hashlib.sha256(raw).hexdigest()
    if selection_sha != args.selection_sha:
        raise ValueError("selection file differs from the explicitly fixed SHA-256")
    selection = json.loads(raw)
    if selection["source_sha256"] != sha(Path(__file__)) or selection["test_scores_read"] is not False:
        raise ValueError("selection source or validation-only phase declaration differs")
    if args.output_dir.exists():
        raise FileExistsError(args.output_dir)
    runs, raw_metrics, reference_ids = {}, {}, None
    for seed in SEEDS:
        runs[str(seed)] = {}
        for arm in ARMS:
            fixed = selection["selections"][str(seed)][arm]
            validation, _, val_sha = read_score(args.scores_root, "validation", seed, arm, 359)
            if val_sha != fixed["validation_summary_sha256"]:
                raise ValueError("validation score changed after static selection")
            utilities = {policy: validation["policies"][policy]["utility"] for policy in STATICS}
            policy = fixed["selected_policy"]
            if utilities != fixed["all_validation_utilities"] or policy != max(STATICS, key=utilities.__getitem__):
                raise ValueError("selected policy does not match the frozen validation choice")
            test, metrics, test_sha = read_score(args.scores_root, "test", seed, arm, 360)
            if reference_ids is None:
                reference_ids = metrics["id"]
            if not np.array_equal(reference_ids, metrics["id"]) or test["evaluator_sha256"] != selection["evaluator_sha256"]:
                raise ValueError("paired test identifiers or external evaluator differ")
            raw_metrics[(seed, arm)] = metrics
            learned = test["policies"]["learned_expected"]
            difference = {name: float((metrics[f"learned_expected::{name}"] -
                                      metrics[f"{policy}::{name}"]).mean()) for name in learned}
            runs[str(seed)][arm] = {"selected_policy": policy, "learned_expected": learned,
                                   "selected_static": test["policies"][policy], "difference": difference,
                                   "all_policies": test["policies"], "evaluator_checks": test["evaluator_checks"],
                                   "test_summary_sha256": test_sha, "validation_summary_sha256": val_sha}
    aggregates = {}
    for arm in ARMS:
        aggregates[arm] = {}
        for section in ("learned_expected", "selected_static", "difference"):
            aggregates[arm][section] = {}
            for metric in runs[str(SEEDS[0])][arm][section]:
                values = [runs[str(seed)][arm][section][metric] for seed in SEEDS]
                aggregates[arm][section][metric] = {"mean": float(np.mean(values)),
                                                   "min": float(np.min(values)), "max": float(np.max(values))}
    comparisons, paired = {}, {"id": reference_ids}
    for baseline in (arm for arm in ARMS if arm != "joint"):
        comparisons[baseline] = {}
        for seed in SEEDS:
            comparison = {}
            for metric in runs[str(seed)]["joint"]["learned_expected"]:
                key = "learned_expected::" + metric
                delta = raw_metrics[(seed, "joint")][key] - raw_metrics[(seed, baseline)][key]
                paired[f"{seed}::joint_vs_{baseline}::{metric}"] = delta
                comparison[metric] = {"mean_difference": float(delta.mean()),
                                      "positive_images": int((delta > 0).sum()),
                                      "negative_images": int((delta < 0).sum()),
                                      "equal_images": int((delta == 0).sum())}
            comparisons[baseline][str(seed)] = comparison
    args.output_dir.mkdir(parents=True, exist_ok=False)
    with (args.output_dir / "paired_differences.npz").open("xb") as handle:
        np.savez_compressed(handle, **paired)
    result = {"schema": "hepta.ndu.joint-digits.summary.v1", "selection_sha256": selection_sha,
              "source_sha256": sha(Path(__file__)), "runs": runs, "aggregates": aggregates,
              "joint_vs_other_learned_policies": comparisons,
              "test_unique_image_count": 360, "training_seed_count": 3,
              "inference_scope": "same 360 image IDs reused across seeds/arms; not 1080 independent tasks",
              "aggregation_scope": "three-seed descriptive mean/min/max, not confidence intervals",
              "paired_sign_scope": "exact floating-point sign, descriptive counts, not significance tests",
              "paired_differences_sha256": sha(args.output_dir / "paired_differences.npz")}
    write_json(args.output_dir / "summary.json", result)
    return {"status": "summarized", "summary_sha256": sha(args.output_dir / "summary.json")}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    subparsers = parser.add_subparsers(dest="mode", required=True)
    for mode in ("select", "summarize"):
        child = subparsers.add_parser(mode)
        child.add_argument("--scores-root", type=Path, required=True)
        if mode == "select":
            child.add_argument("--output-file", type=Path, required=True)
        else:
            child.add_argument("--selection", type=Path, required=True)
            child.add_argument("--selection-sha", required=True)
            child.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(select(args) if args.mode == "select" else summarize(args), sort_keys=True))


if __name__ == "__main__":
    main()
