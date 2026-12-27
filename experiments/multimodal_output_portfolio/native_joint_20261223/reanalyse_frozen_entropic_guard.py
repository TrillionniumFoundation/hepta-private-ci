"""Retrospective guard diagnostic on existing frozen joint-digits candidates.

No model fitting, test-set selection, new holdout or production promotion. The
three checkpoints and nine policies per checkpoint are read from immutable run
artifacts. Target labels/pixels enter scoring only, after target-blind decisions.
"""

import argparse
import hashlib
import importlib.util
import json
import math
import resource
import tempfile
import time
import zipfile
from pathlib import Path

import numpy as np

from paired_entropic_guard import compare_frozen_moment_candidates


SOURCE_COMMIT = "6e802aa9b714ecb400f4489b619693816728859d"
SEEDS = (1103, 2207, 3301)
PINS = {
    "RESTORED_INPUTS.zip": "8a442f04a64c857d8fc73f288a0a9c4b812ac18ce0f09dc58d453db4ff9cab78",
    "SOURCE.zip": "154df6603c724a17dbf5844c08784d3c2468ac3ea2f9f91897728416eb91be33",
    "all_candidate_coefficients.npz": "f8206af212abd2bf57da37257a759f3dcd6ddc4b785a1b9f6e14f9a7a571647f",
    "validation_menu.json": "496b005afb464d9b7b6712c8df74fadf6f8f70c6670c649da221063fb4d25781",
}
ETA, LOWER, UPPER, ALPHA = 2.0, -0.09, 1.0, 0.05


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def load_npz(path):
    with np.load(path, allow_pickle=False) as archive:
        return {key: archive[key] for key in archive.files}


def frozen_candidate(coefficients, seed, index, margin):
    prefix = f"seed{seed}_candidate{index}_"
    result = {"width": 100, "eta": ETA, "margin": margin}
    for head in ("root", "after_t", "after_i"):
        result[head] = {key: coefficients[prefix + head + "_" + key]
                        for key in ("weight", "bias")}
    return result


def run(frozen_run, output):
    started = time.monotonic()
    if output.exists() and any(output.iterdir()):
        raise ValueError("Output must be absent or empty; existing evidence is not overwritten")
    output.mkdir(parents=True, exist_ok=True)
    for name, expected in PINS.items():
        if digest(frozen_run / name) != expected:
            raise ValueError("Frozen input mismatch: " + name)
    original_menu = json.loads((frozen_run / "validation_menu.json").read_text())
    coefficients = load_npz(frozen_run / "all_candidate_coefficients.npz")
    records, moments_saved = {}, {}
    maximum_reproduction_difference = 0.0
    with tempfile.TemporaryDirectory(prefix="guard-inputs-", dir=output) as temporary:
        inputs = Path(temporary)
        members = ["source/numpy_model.py", "source/fit_policy.py", "v2_selection/policies.json",
                   "old_bundle/data/validation_inputs.npz", "old_bundle/data/validation_targets.npz"]
        members += [f"old_bundle/run/training/seed_{seed}/joint.npz" for seed in SEEDS]
        with zipfile.ZipFile(frozen_run / "RESTORED_INPUTS.zip") as archive:
            for name in members:
                path = inputs / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(archive.read(name))
        canonical_path = inputs / "canonical_generator.py"
        with zipfile.ZipFile(frozen_run / "SOURCE.zip") as archive:
            canonical_path.write_bytes(archive.read("canonical_generator.py"))
        spec = importlib.util.spec_from_file_location("frozen_guard_canonical", canonical_path)
        canonical = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(canonical)
        model, _helper = canonical.load_pinned(inputs)
        visible = load_npz(inputs / "old_bundle/data/validation_inputs.npz")
        targets = load_npz(inputs / "old_bundle/data/validation_targets.npz")
        if len(visible["id"]) != 359 or not np.array_equal(visible["id"], targets["id"]):
            raise ValueError("Original paired validation population changed")
        old = json.loads((inputs / "v2_selection/policies.json").read_text())
        moments_saved["validation_ids"] = visible["id"]
        for seed in SEEDS:
            weights = model.load_weights(inputs / f"old_bundle/run/training/seed_{seed}/joint.npz")
            tree = canonical.build_tree(model, weights, visible["x"])
            rewards = model.quality(tree, targets["target"], targets["label"])
            incumbent = old[str(seed)]["policies"]["100"]
            baseline_score = canonical.score(tree, rewards, policy=incumbent)
            normalization = math.exp(ETA * LOWER)
            baseline = baseline_score["moment"] * normalization
            candidates, summaries = [], []
            for row in original_menu[str(seed)]["candidates"]:
                index, margin = row["index"], row["margin"]
                policy = frozen_candidate(coefficients, seed, index, margin)
                score = canonical.score(tree, rewards, policy=policy)
                ce = float(canonical.global_ce(score["moment"]))
                difference = abs(ce - row["validation"]["global_ce"])
                maximum_reproduction_difference = max(maximum_reproduction_difference, difference)
                if difference > 1e-8:
                    raise ValueError("Frozen validation score did not reproduce within F64 tolerance")
                candidates.append(score["moment"] * normalization)
                summaries.append({"index": index, "ridge": row["ridge"], "margin": margin,
                                  "mean_net_utility": float(np.mean(score["utility"])),
                                  "mean_quality": float(np.mean(score["quality"])),
                                  "mean_macs": float(np.mean(score["macs"]))})
            result = compare_frozen_moment_candidates(
                baseline, candidates, eta=ETA, payoff_lower=LOWER, payoff_upper=UPPER,
                alpha=ALPHA, comparison_count=27,
            )
            result["checkpoint_seed"] = seed
            result["incumbent"] = "previous frozen width100 risk-neutral dynamic controller"
            result["candidate_metrics"] = summaries
            records[str(seed)] = result
            moments_saved[f"seed{seed}_incumbent"] = baseline
            moments_saved[f"seed{seed}_candidates"] = np.stack(candidates)
            print(f"seed={seed} selected={result['selection']} n=359 candidates=9", flush=True)
        work = canonical.WORK.copy()
    np.savez_compressed(output / "normalized_validation_moments.npz", **moments_saved)
    summary = {
        "schema": "hepta.ndu.historical-entropic-guard-diagnostic.v1",
        "complete": True,
        "historical_reanalysis": True,
        "new_independent_holdout": False,
        "generator_or_policy_refitted": False,
        "source_commit": SOURCE_COMMIT,
        "source_artifacts": PINS,
        "method": "paired conditional exponential moments; simultaneous family=3 checkpoints x 9 candidates",
        "payoff_bounds": "quality in [0,1]; all dense MACs including controller <=18000; fee=5e-6",
        "scope_of_cost": "frozen dense-MAC contract; not energy, elapsed latency or offline enumeration",
        "checkpoint_results": records,
        "maximum_original_candidate_ce_reproduction_error": maximum_reproduction_difference,
        "enumeration_work": work,
        "moments_sha256": digest(output / "normalized_validation_moments.npz"),
        "source_sha256": {path.name: digest(path) for path in
                          (Path(__file__), Path(__file__).with_name("paired_entropic_guard.py"))},
        "runtime": {"wall_seconds": time.monotonic() - started,
                    "cpu_seconds": resource.getrusage(resource.RUSAGE_SELF).ru_utime
                    + resource.getrusage(resource.RUSAGE_SELF).ru_stime,
                    "peak_rss_kib_linux": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss},
        "interpretation": [
            "The statistical theorem requires newly independent data for newly designed policies or rules.",
            "These validation rows were already used; this run diagnoses the old fallback rule, not a new guarantee.",
            "Retaining an incumbent does not demonstrate a better generator or a universal NDU optimum.",
            "The deterministic numerical calculations have no directed rounding enclosure.",
        ],
        "grants_execution_authority": False,
    }
    (output / "RESULTS.json").write_text(json.dumps(summary, indent=2) + "\n")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--frozen-run", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    run(args.frozen_run, args.output)


if __name__ == "__main__":
    main()
