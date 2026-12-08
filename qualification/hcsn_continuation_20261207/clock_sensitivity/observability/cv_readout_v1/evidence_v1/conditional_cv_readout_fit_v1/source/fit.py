"""Select eight fixed-basis heads by a frozen TRAIN-only blocked-CV program."""
import argparse
from contextlib import ExitStack
import hashlib
import json
import os
from pathlib import Path
import resource
import sys
import time

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from cv_math import GRID, MESH, fit, folds, subset, validate

BASE = Path("/home/qian-qi/hepta-cells-ca1a-clock-20261207-audit/v2")
PINS = {
    "train": ("observability_train_controlled_v2/results", "95588bed00dcd3b54ec8bb4a9832e85a068cc4e7a22c76bc3093023d51d1c37e"),
    "bases": ("learned_observation_basis_v1/results", "8c70c07354d36a526f93fedfcb3051bd829494817de13be1b5c36d8e02f18e33"),
    "old_pca": ("learned_observation_heads_v1/results", "6a8a0d85ad0770006cf6c09f8388520d2d8e07075faa5ef9ede865db6a08b550"),
    "old": ("observability_analysis_v1/heads", "95dfff48f3881f06302a7fa06479f962335148212f6e100a50f0bd24bd595e1b"),
}
MODELS = ("860201__hcsn", "860201__ordinary_linear", "860203__hcsn", "860203__ordinary_linear")
SEEDS = (930823, 930827)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write(path, value):
    with path.open("x") as output:
        json.dump(value, output, indent=2, allow_nan=False)
        output.write("\n")
        output.flush()
        os.fsync(output.fileno())


def checked():
    folders = {}
    for name, (relative, expected) in PINS.items():
        root = BASE / relative
        if digest(root / "MANIFEST.json") != expected:
            raise ValueError("frozen_manifest:" + name)
        for file, sha in json.loads((root / "MANIFEST.json").read_text()).items():
            p = root / file
            if not p.resolve().is_relative_to(root.resolve()) or digest(p) != sha:
                raise ValueError("frozen_complete_file:" + name + ":" + file)
        folders[name] = root
    return folders


def run(args, progress):
    began = time.perf_counter()
    args.output.mkdir(parents=True, exist_ok=False)
    if (BASE / "observability_train_v1").exists():
        raise RuntimeError("original_unknown_artifact_appeared")
    roots = checked()
    if json.loads((roots["train"] / "RESULTS.json").read_text())["future_generated"]:
        raise ValueError("TRAIN_only_labels")
    old_seal = json.loads((roots["old_pca"] / "HEAD_SEAL.json").read_text())
    final, search, rows, selections, decoded = {}, {}, [], [], []
    with ExitStack() as stack:
        archives = {name: stack.enter_context(np.load(roots[name] / file, allow_pickle=False))
                    for name, file in (("train", "TRAIN.npz"), ("bases", "BASES.npz"), ("old", "HEADS.npz"))}
        for seed in SEEDS:
            target = archives["train"][f"{seed}__target_10"]
            decoded.append(f"TRAIN:{seed}__target_10")
            for model in MODELS:
                prefix = f"{seed}__{model}"
                feature = archives["bases"][prefix + "__feature"]
                output_scale = archives["old"][prefix + "__output_scale"]
                decoded.extend(("BASES:" + prefix + "__feature", "HEADS:" + prefix + "__output_scale"))
                candidates = []
                for ridge in GRID:
                    records = []
                    for name, tt, tm, vt, vm in folds():
                        train_x, train_y = subset(feature, target, tt, tm)
                        val_x, val_y = subset(feature, target, vt, vm)
                        progress["attempted_fits"] += 1
                        weight, scale, target_scale, fitted, record = fit(train_x, train_y, ridge)
                        progress["completed_fits"] += 1
                        progress["fit_seconds"] += record["seconds"]
                        progress["lstsq_seconds"] += record["lstsq_seconds"]
                        progress["training_scalar_label_equations"] += record["training_scalar_label_equations"]
                        predicted, validation = validate(val_x, val_y, weight, scale, target_scale)
                        progress["validation_scalar_label_equations"] += validation["validation_scalar_label_equations"]
                        progress["validation_seconds"] += validation["seconds"]
                        key = prefix + f"__ridge-{ridge}__{name}"
                        for field, value in (("weights", weight), ("scale", scale), ("target_scale", target_scale),
                                             ("train_prediction", fitted), ("validation_prediction", predicted)):
                            search[key + "__" + field] = value
                        records.append({"fold": name, "train_times": tt.tolist(), "train_members": tm.tolist(),
                            "validation_times": vt.tolist(), "validation_members": vm.tolist(),
                            "fit": record, "validation": validation})
                    score = float(np.mean([r["validation"]["score"] for r in records]))
                    candidates.append({"ridge": ridge, "selection_score": score, "folds": records})
                winner = min(candidates, key=lambda r: (r["selection_score"], -r["ridge"]))
                progress["attempted_fits"] += 1
                weight, scale, target_scale, prediction, record = fit(feature, target, winner["ridge"])
                progress["completed_fits"] += 1
                progress["fit_seconds"] += record["seconds"]
                progress["lstsq_seconds"] += record["lstsq_seconds"]
                progress["training_scalar_label_equations"] += record["training_scalar_label_equations"]
                stored = weight * (target_scale / output_scale)
                reproduced = (feature / scale) @ stored * output_scale
                if abs(reproduced - prediction).max() > 2e-12 * (1 + abs(prediction).max()):
                    raise ArithmeticError("physical_prediction_preserved_by_output_ABI")
                for field, value in (("weights", stored), ("scale", scale), ("output_scale", output_scale.copy()),
                                     ("train_target_scale", target_scale), ("train_prediction", prediction)):
                    final[prefix + "__" + field] = value
                rows.append({"seed": seed, "model": model, "chosen_ridge": winner["ridge"],
                    "selection_score": winner["selection_score"], "fit": record})
                selections.append({"seed": seed, "model": model, "candidates": candidates,
                    "selected_ridge": winner["ridge"], "fixed_basis_coefficients": 84,
                    "final_head_coefficients": 104, "feature_rms_statistics": 26,
                    "train_target_rms_statistics": 4, "search_fits": 20, "final_fits": 1})
    if progress["completed_fits"] != 168 or progress["training_scalar_label_equations"] != 245760 or progress["validation_scalar_label_equations"] != 98304:
        raise ValueError("complete_search_and_supervision_budget")
    checked()
    np.savez_compressed(args.output / "CV_HEADS.npz", **final)
    np.savez_compressed(args.output / "ALL_FOLD_HEADS_AND_PREDICTIONS.npz", **search)
    result = {"schema": "hepta.conditional-fixed-PCA-blocked-ridge.v1", "rows": rows,
        "selections": selections, "cost": progress, "grid": GRID, "mesh": MESH,
        "conditional_fixed_representation_cv": True, "independent_samples_claimed": False,
        "decoded_original_arrays": decoded, "new_basis_fits": 0, "new_encoder_steps": 0,
        "new_teacher_calls": 0, "future_arrays_read": 0, "old_heads_refitted": 0,
        "new_final_heads": len(rows), "unique_physical_TRAIN_target_rows": 512,
        "authority": "UNANCHORED", "adoption": "HOLD", "retention": "NOT_ASSESSED",
        "old_clock_observed": 5, "old_clock_unknown": 1, "original_unknown_execution_cost": "UNKNOWN",
        "source_commit": args.source_commit, "pid": os.getpid(), "seconds": time.perf_counter() - began,
        "python": sys.version, "numpy": np.__version__, "maxrss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}
    write(args.output / "RESULTS.json", result)
    write(args.output / "HEAD_SEAL.json", {"source_manifests": {k: sha for k, (_, sha) in PINS.items()},
        "heads_sha256": digest(args.output / "CV_HEADS.npz"),
        "all_search_sha256": digest(args.output / "ALL_FOLD_HEADS_AND_PREDICTIONS.npz"),
        "source_state_checkpoints": old_seal["source_state_checkpoints"],
        "fit_pid": os.getpid(), "basis_fit_pid": old_seal["basis_fit_pid"],
        "old_pca_fit_pid": old_seal["fit_pid"], "future_exposed": False,
        "source_sha256": {name: digest(Path(__file__).with_name(name)) for name in ("PROTOCOL.md", "fit.py", "cv_math.py")}})
    write(args.output / "MANIFEST.json", {p.name: digest(p) for p in args.output.iterdir() if p.is_file()})
    print(json.dumps({"rows": [{k: r[k] for k in ("seed", "model", "chosen_ridge", "selection_score")} for r in rows],
        "cost": progress, "pid": os.getpid(), "seconds": result["seconds"]}))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--source-commit", required=True)
    args = parser.parse_args()
    progress = {"attempted_fits": 0, "completed_fits": 0, "fit_seconds": 0.0, "lstsq_seconds": 0.0,
        "training_scalar_label_equations": 0, "validation_scalar_label_equations": 0, "validation_seconds": 0.0}
    try:
        run(args, progress)
    except BaseException as error:
        if args.output.exists():
            write(args.output / "FAILURE_COST.json", {"error": repr(error), "cost": progress,
                "new_encoder_steps": 0, "future_arrays_read": 0, "pid": os.getpid()})
        raise
