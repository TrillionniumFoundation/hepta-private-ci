"""Learn every supervised observation basis inside its own TRAIN fold."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import resource
import sys
import time

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "cv_readout_v1"))
from basis_math import compress, observe, provisional
import cv_math
from cv_math import GRID, MESH, fit as head_fit, folds, subset, validate

BASE = Path("/home/qian-qi/hepta-cells-ca1a-clock-20261207-audit/v2")
PINS = {
    "train": ("observability_train_controlled_v2/results", "95588bed00dcd3b54ec8bb4a9832e85a068cc4e7a22c76bc3093023d51d1c37e"),
    "bases": ("learned_observation_basis_v1/results", "8c70c07354d36a526f93fedfcb3051bd829494817de13be1b5c36d8e02f18e33"),
    "old_pca": ("learned_observation_heads_v1/results", "6a8a0d85ad0770006cf6c09f8388520d2d8e07075faa5ef9ede865db6a08b550"),
    "old": ("observability_analysis_v1/heads", "95dfff48f3881f06302a7fa06479f962335148212f6e100a50f0bd24bd595e1b"),
    "old_cv": ("conditional_cv_readout_fit_v1/results", "bd547e7f06f3602e97669cd7cdfe7f5d8d2fcbda2149131a544800d2b1bf35f1"),
}
SEEDS = (930823, 930827)
MODELS = ("860201__hcsn", "860201__ordinary_linear", "860203__hcsn", "860203__ordinary_linear")
DTS = ("0.025", "0.0125")


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write(path, value):
    with path.open("x") as output:
        json.dump(value, output, indent=2, allow_nan=False)
        output.write("\n")
        output.flush()
        os.fsync(output.fileno())


def checked():
    roots = {}
    for label, (relative, expected) in PINS.items():
        root = BASE / relative
        if digest(root / "MANIFEST.json") != expected:
            raise ValueError("source_manifest:" + label)
        for name, sha in json.loads((root / "MANIFEST.json").read_text()).items():
            p = root / name
            if not p.resolve().is_relative_to(root.resolve()) or digest(p) != sha:
                raise ValueError("complete_original_bytes:" + label + ":" + name)
        roots[label] = root
    return roots


def read(data, key, label, records):
    start = time.perf_counter()
    value = data[key]
    records.append({"archive": label, "key": key, "bytes": value.nbytes,
        "shape": list(value.shape), "seconds": time.perf_counter() - start})
    return value


def learned_basis(feature, target, cost):
    cost["attempted_provisional_fits"] += 1
    weight, scale, target_scale, predicted, record = provisional(feature, target)
    cost["completed_provisional_fits"] += 1
    count_fit(record, cost)
    cost["provisional_seconds"] += record["seconds"]
    cost["attempted_basis_svd"] += 1
    arrays, basis_record = compress(feature, weight, scale, target_scale)
    cost["completed_basis_svd"] += 1
    cost["basis_svd_seconds"] += basis_record["svd_seconds"]
    cost["basis_and_projection_seconds"] += basis_record["seconds"]
    cost["basis_projection_scalar_multiplies"] += basis_record["projection_scalar_multiplies"]
    arrays.update(provisional_weights=weight, provisional_scale=scale,
        provisional_target_scale=target_scale, provisional_train_prediction=predicted)
    return arrays, {"provisional": record, "basis": basis_record}


def count_fit(record, cost):
    terms = record["training_scalar_label_equations"]
    cost["training_scalar_label_equations"] += terms
    cost["training_residual_scalar_comparisons"] += terms
    cost["target_rms_scalar_values"] += terms // 2
    cost["all_lstsq_seconds"] += record["lstsq_seconds"]


def selected_fit(feature, target, ridge, cost):
    cost["attempted_head_fits"] += 1
    weight, scale, target_scale, prediction, record = head_fit(feature, target, ridge)
    cost["completed_head_fits"] += 1
    count_fit(record, cost)
    cost["head_seconds"] += record["seconds"]
    return weight, scale, target_scale, prediction, record


def run(args, cost):
    began = time.perf_counter()
    args.output.mkdir(parents=True, exist_ok=False)
    if (BASE / "observability_train_v1").exists():
        raise RuntimeError("original_unknown_artifact_appeared")
    roots = checked()
    if json.loads((roots["train"] / "RESULTS.json").read_text())["future_generated"]:
        raise ValueError("TRAIN_only")
    old_seal = json.loads((roots["old_pca"] / "HEAD_SEAL.json").read_text())
    final, search, rows, selections, reads = {}, {}, [], [], []
    with np.load(roots["train"] / "TRAIN.npz", allow_pickle=False) as train, np.load(
            roots["old"] / "HEADS.npz", allow_pickle=False) as old:
        for seed in SEEDS:
            target = read(train, f"{seed}__target_10", "TRAIN", reads)
            for model in MODELS:
                prefix = f"{seed}__{model}"
                native = np.asarray([read(train, prefix + f"__{dt}__aligned", "TRAIN", reads) for dt in DTS])
                output_scale = read(old, prefix + "__output_scale", "HEADS", reads)
                candidates, bases = {ridge: [] for ridge in GRID}, []
                for name, tt, tm, vt, vm in folds():
                    train_x, train_y = subset(native, target, tt, tm)
                    val_x, val_y = subset(native, target, vt, vm)
                    learned, basis_record = learned_basis(train_x, train_y, cost)
                    start = time.perf_counter()
                    validation_feature = observe(val_x, learned["basis"])
                    cost["validation_basis_projection_seconds"] += time.perf_counter() - start
                    cost["basis_projection_scalar_multiplies"] += int(np.prod(val_x.shape[:-1]) * 8 * 28 * 3)
                    for field, value in learned.items():
                        search[prefix + "__" + name + "__" + field] = value
                    search[prefix + "__" + name + "__validation_feature"] = validation_feature
                    bases.append({"fold": name, "train_times": tt.tolist(), "train_members": tm.tolist(),
                        "validation_times": vt.tolist(), "validation_members": vm.tolist(), **basis_record})
                    for ridge in GRID:
                        weight, scale, target_scale, prediction, record = selected_fit(learned["train_feature"], train_y, ridge, cost)
                        predicted, validation = validate(validation_feature, val_y, weight, scale, target_scale)
                        cost["validation_scalar_label_equations"] += validation["validation_scalar_label_equations"]
                        cost["validation_seconds"] += validation["seconds"]
                        key = prefix + f"__ridge-{ridge}__{name}"
                        for field, value in (("weights", weight), ("scale", scale), ("target_scale", target_scale),
                                             ("train_prediction", prediction), ("validation_prediction", predicted)):
                            search[key + "__" + field] = value
                        candidates[ridge].append({"fold": name, "fit": record, "validation": validation})
                scores = [{"ridge": ridge, "selection_score": float(np.mean([r["validation"]["score"] for r in records])),
                    "folds": records} for ridge, records in candidates.items()]
                winner = min(scores, key=lambda r: (r["selection_score"], -r["ridge"]))
                learned, basis_record = learned_basis(native, target, cost)
                weight, scale, target_scale, prediction, record = selected_fit(learned["train_feature"], target, winner["ridge"], cost)
                stored = weight * (target_scale / output_scale)
                reproduced = (learned["train_feature"] / scale) @ stored * output_scale
                if abs(reproduced - prediction).max() > 2e-12 * (1 + abs(prediction).max()):
                    raise ArithmeticError("same_physical_output_ABI")
                for field, value in learned.items():
                    final[prefix + "__" + field] = value
                for field, value in (("weights", stored), ("scale", scale), ("output_scale", output_scale.copy()),
                                     ("train_target_scale", target_scale), ("train_prediction", prediction)):
                    final[prefix + "__" + field] = value
                rows.append({"seed": seed, "model": model, "chosen_ridge": winner["ridge"],
                    "selection_score": winner["selection_score"], "final_head": record, **basis_record})
                selections.append({"seed": seed, "model": model, "candidates": scores, "fold_bases": bases,
                    "selected_ridge": winner["ridge"], "provisional_fits": 6, "basis_svd": 6, "head_fits": 21})
    expected = {"completed_provisional_fits": 48, "completed_basis_svd": 48, "completed_head_fits": 168,
        "training_scalar_label_equations": 319488, "validation_scalar_label_equations": 98304,
        "target_rms_scalar_values": 159744, "training_residual_scalar_comparisons": 319488}
    if any(cost[k] != value for k, value in expected.items()):
        raise ValueError("complete_supervision_and_search_budget")
    checked()
    np.savez_compressed(args.output / "BASIS_HEADS.npz", **final)
    np.savez_compressed(args.output / "ALL_FOLD_PARAMETERS_AND_PREDICTIONS.npz", **search)
    result = {"schema": "hepta.fold-isolated-coefficient-observation.v1", "rows": rows,
        "selections": selections, "cost": cost, "array_reads": reads, "provisional_ridge": 1e-4,
        "grid": GRID, "mesh": MESH, "basis_fit_inside_every_fold": True,
        "future_arrays_read": 0, "target_oracle_arrays_read": 0, "new_encoder_steps": 0,
        "new_teacher_calls": 0, "old_heads_refitted": 0, "new_primary_heads": 8, "auxiliary_full_state_heads": 8,
        "unique_physical_TRAIN_target_rows": 512, "independent_samples_claimed": False,
        "authority": "UNANCHORED", "adoption": "HOLD", "retention": "NOT_ASSESSED",
        "old_clock_observed": 5, "old_clock_unknown": 1, "original_unknown_execution_cost": "UNKNOWN",
        "source_commit": args.source_commit, "pid": os.getpid(), "seconds": time.perf_counter() - began,
        "python": sys.version, "numpy": np.__version__, "maxrss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}
    write(args.output / "RESULTS.json", result)
    write(args.output / "HEAD_SEAL.json", {"source_manifests": {k: sha for k, (_, sha) in PINS.items()},
        "heads_sha256": digest(args.output / "BASIS_HEADS.npz"),
        "all_search_sha256": digest(args.output / "ALL_FOLD_PARAMETERS_AND_PREDICTIONS.npz"),
        "source_state_checkpoints": old_seal["source_state_checkpoints"],
        "fit_pid": os.getpid(), "old_basis_fit_pid": old_seal["basis_fit_pid"],
        "old_pca_fit_pid": old_seal["fit_pid"], "future_exposed": False,
        "source_sha256": {**{name: digest(HERE / name) for name in ("PROTOCOL.md", "PROOF.md", "fit.py", "basis_math.py")},
            "cv_math.py": digest(Path(cv_math.__file__))}})
    write(args.output / "MANIFEST.json", {p.name: digest(p) for p in args.output.iterdir() if p.is_file()})
    print(json.dumps({"rows": [{k: r[k] for k in ("seed", "model", "chosen_ridge", "selection_score")} for r in rows],
        "cost": cost, "pid": os.getpid(), "seconds": result["seconds"]}))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--source-commit", required=True)
    args = parser.parse_args()
    cost = {k: 0 for k in ("attempted_provisional_fits", "completed_provisional_fits", "attempted_basis_svd",
        "completed_basis_svd", "attempted_head_fits", "completed_head_fits", "training_scalar_label_equations",
        "validation_scalar_label_equations", "training_residual_scalar_comparisons", "target_rms_scalar_values",
        "basis_projection_scalar_multiplies")}
    cost.update({k: 0.0 for k in ("all_lstsq_seconds", "provisional_seconds", "head_seconds", "basis_svd_seconds",
        "basis_and_projection_seconds", "validation_basis_projection_seconds", "validation_seconds")})
    try:
        run(args, cost)
    except BaseException as error:
        if args.output.exists():
            write(args.output / "FAILURE_COST.json", {"error": repr(error), "cost": cost,
                "new_encoder_steps": 0, "future_arrays_read": 0, "pid": os.getpid()})
        raise

