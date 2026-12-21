"""Compute target-free adaptivity diagnostics from all 24 frozen export laws."""

import argparse
import hashlib
import io
import json
from pathlib import Path

import numpy as np

SEEDS = (1103, 2207, 3301)
ARMS = ("controller_only", "supervised_controller", "joint", "joint_frozen_encoder")
SPLITS = {"validation": 359, "test": 360}
ROUTES = ("", "T", "TI", "I", "IT")
WIDTHS = (10, 100, 100, 10, 100)
EXPECTED_ROUTES = np.repeat(np.asarray(ROUTES), WIDTHS)
EXPECTED_STATIC = np.repeat((5792, 8992, 13920, 10720, 13920), WIDTHS)
EXPECTED_ACTOR = np.repeat((1536, 3072, 3072, 3072, 3072), WIDTHS)
NORM_TOLERANCE = 2e-6


def digest(data):
    return hashlib.sha256(data).hexdigest()


def require(condition, message):
    if not condition:
        raise ValueError(message)


def inspect(directory, split, seed):
    manifest_path = directory / "manifest.json"
    manifest_raw = manifest_path.read_bytes()
    manifest_sha = digest(manifest_raw)
    manifest = json.loads(manifest_raw)
    count = SPLITS[split]
    require(manifest["schema"] == "hepta.ndu.joint-digits.exports.v1", "unexpected export schema")
    require(manifest["input_count"] == count and manifest["training_seed"] == seed, "export identity mismatch")
    payload = (directory / "terminal_law.npz").read_bytes()
    law_sha = digest(payload)
    identity = manifest["files"]["terminal_law.npz"]
    require(law_sha == identity["sha256"] and len(payload) == identity["bytes"], "terminal law hash/size mismatch")
    with np.load(io.BytesIO(payload), allow_pickle=False) as archive:
        ids, route = archive["id"].copy(), archive["route"].copy()
        mass = archive["mass"].astype(np.float64)
        base = archive["base_mass"].astype(np.float64)
        actual, static = archive["macs"].copy(), archive["static_macs"].copy()
    require(ids.shape == (count,) and ids.dtype == np.int64 and len(np.unique(ids)) == count, "invalid IDs")
    require(np.array_equal(route, EXPECTED_ROUTES), "route order or leaf counts differ from STOP,T,TI,I,IT")
    require(mass.shape == base.shape == (count, 320), "invalid probability shapes")
    require(actual.shape == static.shape == (320,), "invalid MAC shapes")
    require(all(np.isfinite(value).all() for value in (mass, base, actual, static)), "nonfinite probability/MAC")
    require((mass >= 0).all() and (base >= 0).all(), "negative probability")
    require(np.array_equal(static, EXPECTED_STATIC), "static generation MACs differ")
    require(np.array_equal(actual - static, EXPECTED_ACTOR), "actual-minus-static actor MACs differ")
    total_mass = mass.sum(1)
    mass_error = float(np.abs(total_mass - 1.0).max())
    masks = [route == value for value in ROUTES]
    base_errors = [float(np.abs(base[:, mask].sum(1) - 1.0).max()) for mask in masks]
    domination_error = float(max(0.0, (mass - base).max()))
    require(max([mass_error, domination_error, *base_errors]) <= NORM_TOLERANCE, "probability law checks failed")
    weights = np.asarray([mass[:, mask].sum(1).mean() for mask in masks])
    per_leaf_weights = np.repeat(weights, WIDTHS)
    distance = float(np.abs(mass - base * per_leaf_weights).sum(1).mean() / 2.0)
    actor_macs = float(1536.0 * (2.0 - weights[0]))
    actor_fee = float(0.00768 * (2.0 - weights[0]))
    actual_mean = float((mass * actual).sum(1).mean())
    static_mean = float((mass * static).sum(1).mean())
    actor_difference = actual_mean - static_mean
    residual = actor_difference - actor_macs
    explained = float(3072.0 * (total_mass.mean() - 1.0))
    require(abs(residual - explained) <= 1e-7, "independent actor cost identity failed")
    require(abs(residual) <= 3072.0 * mass_error + 1e-7, "actor formula mismatch beyond normalization tolerance")
    require(digest(manifest_path.read_bytes()) == manifest_sha, "manifest changed during law inspection")
    names = [route or "STOP" for route in ROUTES]
    result = {
        "manifest_sha256": manifest_sha, "terminal_law_sha256": law_sha,
        "inputs_sha256": manifest["inputs_sha256"], "checkpoint_sha256": manifest["checkpoint_sha256"],
        "input_count": count, "w_r": dict(zip(names, weights.tolist())),
        "D_pi": distance, "actor_macs": actor_macs, "actor_fee": actor_fee,
        "B_pi": distance - actor_fee, "frequency_bound": float(1.0 - np.square(weights).sum()),
        "normalization": {"dynamic_max_abs_error": mass_error, "dynamic_mean_mass": float(total_mass.mean()),
                          "static_max_abs_error_by_route": dict(zip(names, base_errors)),
                          "mass_exceeds_base_max": domination_error},
        "independent_cost_check": {"every_leaf_matches_registered_costs": True,
                                  "actual_expected_macs": actual_mean, "static_expected_macs": static_mean,
                                  "actor_macs_actual_minus_static": actor_difference,
                                  "actor_fee_actual_minus_static": actor_difference * 0.05 / 10000.0,
                                  "actor_formula_residual_macs": residual,
                                  "normalization_explained_residual_macs": explained},
    }
    return result, ids, manifest["source_sha256"]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--exports", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        raise FileExistsError(args.output)
    expected = {args.exports / split / str(seed) / arm / "manifest.json"
                for split in SPLITS for seed in SEEDS for arm in ARMS}
    require(set(args.exports.rglob("manifest.json")) == expected, "expected exactly the 24 split/seed/arm manifests")
    runs, reference_ids, input_hashes, checkpoints, manifest_hashes = {}, {}, {}, {}, {}
    common_source = None
    for split in SPLITS:
        runs[split] = {}
        for seed in SEEDS:
            runs[split][str(seed)] = {}
            for arm in ARMS:
                directory = args.exports / split / str(seed) / arm
                result, ids, source_hashes = inspect(directory, split, seed)
                if split not in reference_ids:
                    reference_ids[split], input_hashes[split] = ids, result["inputs_sha256"]
                require(np.array_equal(ids, reference_ids[split]) and
                        result["inputs_sha256"] == input_hashes[split], "split inputs differ across seeds/arms")
                key = (seed, arm)
                if key not in checkpoints:
                    checkpoints[key] = result["checkpoint_sha256"]
                require(checkpoints[key] == result["checkpoint_sha256"], "validation/test checkpoint mismatch")
                if common_source is None:
                    common_source = source_hashes
                require(source_hashes == common_source, "export source manifests differ")
                relative = (directory / "manifest.json").relative_to(args.exports).as_posix()
                manifest_hashes[relative] = result["manifest_sha256"]
                runs[split][str(seed)][arm] = result
    require(np.intersect1d(reference_ids["validation"], reference_ids["test"]).size == 0, "split IDs overlap")
    result = {
        "schema": "hepta.ndu.joint-digits.adaptivity-diagnostic.v1", "runs": runs,
        "manifest_sha256": manifest_hashes, "export_source_sha256": common_source,
        "manifest_count": len(manifest_hashes), "normalization_tolerance": NORM_TOLERANCE,
        "targets_read": False, "scores_read": False, "probabilities_renormalized": False,
        "manifest_hash_scope": "recorded and unchanged during inspection; no external expected manifest hash supplied",
        "law_hash_scope": "terminal_law.npz bytes verified against its export manifest",
        "numeric_scope": "float64 diagnostics from frozen exported laws; no rigorous interval enclosure",
        "comparison_scope": "B bounds a fixed policy versus same-generator best fixed route in exact arithmetic",
        "selection_scope": "does not compare B to the validation-selected route or choose any policy/checkpoint",
        "task_scope": "uniform weight within each split; same IDs reused across seeds/arms",
        "mac_scope": "registered linear-layer MACs; excludes activations, sampling, IO and wall time",
    }
    payload = (json.dumps(result, indent=2, sort_keys=True, allow_nan=False) + "\n").encode("utf-8")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("xb") as handle:
        handle.write(payload)
    print(json.dumps({"status": "diagnosed", "manifest_count": 24, "output_sha256": digest(payload)}))


if __name__ == "__main__":
    main()
