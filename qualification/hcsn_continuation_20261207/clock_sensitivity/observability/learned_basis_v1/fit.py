"""Consume sealed unlabelled PCA features, then fit eight fixed-rule heads."""
import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import resource
import sys
import time

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from basis import MANIFEST, TRAIN, SEEDS, MODELS, digest, write

BASIS_MANIFEST = "8c70c07354d36a526f93fedfcb3051bd829494817de13be1b5c36d8e02f18e33"
OLD_HEAD_MANIFEST = "95dfff48f3881f06302a7fa06479f962335148212f6e100a50f0bd24bd595e1b"
ORIGINAL_RULES = {
    "fit_heads.py": "38fdad934d55f116664d863d7bf2d381e933e867c3d0fdacfa173872c2cb3e0b",
    "observation.py": "9f0d4ac9e8c7f0f586fc29c336f7db71eb298b00b4d0ee37bb18a1091df2b9fd",
    "diagnose_train.py": "7edd7d76b9e0be9a9bc749a46ee949e1340e713977d7b901f518cf4c87967003",
}


def checked(folder, expected):
    if digest(folder / "MANIFEST.json") != expected:
        raise ValueError("frozen_artifact_manifest")
    manifest = json.loads((folder / "MANIFEST.json").read_text())
    for name, value in manifest.items():
        path = folder / name
        if not path.resolve().is_relative_to(folder.resolve()) or digest(path) != value:
            raise ValueError("complete_original_artifact:" + name)
    return manifest


def module(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    result = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(result)
    return result


def run(args):
    began = time.perf_counter()
    args.output.mkdir(parents=True, exist_ok=False)
    checked(args.bases, BASIS_MANIFEST)
    checked(args.original_heads, OLD_HEAD_MANIFEST)
    if digest(args.training / "MANIFEST.json") != MANIFEST or digest(args.training / "TRAIN.npz") != TRAIN:
        raise ValueError("original_TRAIN_bytes")
    basis_seal = json.loads((args.bases / "BASIS_SEAL.json").read_text())
    old_seal = json.loads((args.original_heads / "HEAD_SEAL.json").read_text())
    if (basis_seal["training_manifest_sha256"] != MANIFEST or
            basis_seal["fit_pid"] == os.getpid() or basis_seal["target_arrays_decoded"] != 0 or
            basis_seal["future_exposed"] or old_seal["source_manifest_sha256"] != MANIFEST):
        raise ValueError("independent_sealed_unlabelled_basis_required")
    for name, expected in basis_seal["source_sha256"].items():
        if digest(Path(__file__).with_name(name)) != expected:
            raise ValueError("frozen_basis_rule_changed:" + name)
    for name, expected in ORIGINAL_RULES.items():
        if digest(args.original_rules / name) != expected:
            raise ValueError("unchanged_original_fit_rule:" + name)
    original_fit = module(args.original_rules / "fit_heads.py", "frozen_observation_head_rule")
    diagnostic = module(args.original_rules / "diagnose_train.py", "frozen_observation_target_projection")
    arrays, rows, diagnostics = {}, [], []
    with np.load(args.training / "TRAIN.npz", allow_pickle=False) as train, np.load(
            args.bases / "BASES.npz", allow_pickle=False) as bases, np.load(
            args.original_heads / "HEADS.npz", allow_pickle=False) as old:
        for seed in SEEDS:
            for model in MODELS:
                prefix = f"{seed}__{model}"
                feature = bases[prefix + "__feature"]
                output_scale = train[prefix + "__0.025__output_scale"]
                if (not np.array_equal(output_scale, train[prefix + "__0.0125__output_scale"]) or
                        not np.array_equal(output_scale, old[prefix + "__output_scale"])):
                    raise ValueError("original_output_scale_changed")
                target = train[f"{seed}__target_10"] / output_scale
                weight, scale, predictions, fit_record = original_fit.fit(feature, target)
                projection, oracle, _ = diagnostic.project(feature, np.concatenate((target, target), axis=0))
                arrays[prefix + "__weights"] = weight
                arrays[prefix + "__scale"] = scale
                arrays[prefix + "__output_scale"] = output_scale.copy()
                arrays[prefix + "__train_prediction"] = predictions
                arrays[prefix + "__target_projection"] = oracle
                rows.append({"seed": seed, "model": model, **fit_record})
                diagnostics.append({"seed": seed, "model": model, **projection})
    np.savez_compressed(args.output / "PCA_HEADS.npz", **arrays)
    result = {"schema": "hepta.fixed-rule-learned-observation-heads.v1", "rows": rows,
              "target_informed_diagnostics": diagnostics,
              "new_predictive_head_fits": len(rows), "new_target_informed_svd_projections": len(diagnostics),
              "new_basis_fits": 0, "old_heads_refitted": 0, "new_model_steps": 0, "future_arrays_read": 0,
              "inner_fit_seconds": sum(r["seconds"] for r in rows),
              "inner_target_projection_seconds": sum(r["seconds"] for r in diagnostics),
              "seconds": time.perf_counter() - began, "pid": os.getpid(),
              "basis_fit_pid": basis_seal["fit_pid"], "maxrss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
              "authority": "UNANCHORED", "adoption": "HOLD", "old_retention": "NOT_ASSESSED",
              "prior_unknown_execution_cost": "UNKNOWN"}
    write(args.output / "RESULTS.json", result)
    write(args.output / "HEAD_SEAL.json", {
        "head_artifact_sha256": digest(args.output / "PCA_HEADS.npz"),
        "basis_manifest_sha256": BASIS_MANIFEST, "basis_seal_sha256": digest(args.bases / "BASIS_SEAL.json"),
        "bases_sha256": basis_seal["bases_sha256"], "training_manifest_sha256": MANIFEST,
        "old_head_manifest_sha256": OLD_HEAD_MANIFEST,
        "old_head_artifact_sha256": digest(args.original_heads / "HEADS.npz"),
        "old_head_seal_sha256": digest(args.original_heads / "HEAD_SEAL.json"),
        "source_state_checkpoints": old_seal["source_state_checkpoints"],
        "future_exposed": False, "fit_pid": os.getpid(), "basis_fit_pid": basis_seal["fit_pid"],
        "original_rule_sha256": ORIGINAL_RULES,
        "source_sha256": {name: digest(Path(__file__).with_name(name))
            for name in ("fit.py", "basis.py", "PROTOCOL.md", "FUTURE_PROTOCOL.md", "PROOF.md")}})
    write(args.output / "MANIFEST.json", {p.name: digest(p) for p in sorted(args.output.iterdir()) if p.is_file()})
    print(json.dumps({"fits": len(rows), "diagnostics": len(diagnostics), "pid": os.getpid(),
        "seconds": result["seconds"], "rows": [
            {"seed": r["seed"], "model": r["model"], "train_mse": r["train_mse_by_view_output"]}
            for r in rows], "oracle": [
                {"seed": r["seed"], "model": r["model"], "rank": r["rank"], "nmse": r["nmse_per_family"]}
                for r in diagnostics]}))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for name in ("training", "bases", "original-heads", "original-rules", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    run(parser.parse_args())
