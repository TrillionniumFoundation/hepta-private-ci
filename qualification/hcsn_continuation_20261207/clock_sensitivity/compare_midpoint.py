"""Development-only all-arm clock comparison; no head fitting or promotion."""
import argparse
import hashlib
import json
from pathlib import Path
import sys
import time

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from evaluate_raw_norm import ARMS, DT, PRIOR
from midpoint import forward
from probe_mesh import INDICES, SEEDS, promoted_model


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write(path, value):
    path.write_text(json.dumps(value, indent=2, allow_nan=False) + "\n")


def compare(source, out):
    manifest = json.loads((HERE.parent / "TABLES.json").read_text())
    table_path = HERE.parent / "frozen_tables.npz"
    population = source / "population_870701.npz"
    evidence = json.loads((source / "EVALUATION.json").read_text())
    if sha(table_path) != manifest["sha256"] or sha(population) != evidence["artifacts"][population.name]:
        raise ValueError("changed archived input")
    tables = np.load(table_path, allow_pickle=False)
    heads = np.load(PRIOR / "robustness_results/candidates.npz", allow_pickle=False)
    x = np.load(population, allow_pickle=False)["id__x"][list(INDICES)].astype(np.float64)
    out.mkdir(parents=True, exist_ok=False)
    write(out / "PROTOCOL.json", {
        "purpose": "development mechanism check, not new holdout qualification",
        "source_sha256": {p.name: sha(p) for p in (Path(__file__), HERE / "midpoint.py", HERE / "probe_mesh.py")},
        "population_sha256": sha(population), "tables_sha256": manifest["sha256"],
        "arms": ARMS, "model_seeds": SEEDS, "indices": INDICES, "meshes": DT,
        "numeric_profiles": ["original_integrator_fp64", "symmetric_midpoint_fp64"],
        "head": "frozen original ridge, FP64 accumulation, no refit or selection",
        "equal_input_duration_and_parameters": True,
        "equal_compute_claimed": False, "timing_reported": True,
        "packet_adapter": False, "continuous_model_convergence_claimed": False,
    })
    rows, arrays = [], {}
    for seed in SEEDS:
        params = {k: heads[f"{seed}__hidden__{k}"].astype(np.float64)
                  for k in ("input", "bias", "recurrent")}
        for arm in ARMS:
            weights, center, scale = (heads[f"{seed}_{arm}__{n}"].astype(np.float64)
                                      for n in ("weights", "center", "scale"))
            features, predictions = {}, {}
            for profile in ("original_integrator_fp64", "symmetric_midpoint_fp64"):
                features[profile], predictions[profile] = [], []
                for dt in DT:
                    model = promoted_model(arm, dt, tables, manifest)
                    signal = np.repeat(x, round(.025 / dt), axis=1)
                    began = time.perf_counter()
                    run = (model.forward(params, signal) if profile == "original_integrator_fp64" else
                           forward(model, params, signal))
                    elapsed = time.perf_counter() - began
                    feature = run["features"]
                    pred = ((feature-center)/scale) @ weights[:-1] + weights[-1]
                    features[profile].append(feature)
                    predictions[profile].append(pred)
                    rows.append({"seed": seed, "arm": arm, "profile": profile, "dt": dt,
                                 "seconds": elapsed, "mass_error": run["mass_error"],
                                 "minimum_state": run["minimum_state"],
                                 "max_semigroup_tail_bound": run.get("max_single_semigroup_tail_bound"),
                                 "stencil_terms": run.get("stencil_terms")})
                arrays[f"{seed}_{arm}_{profile}__features"] = np.asarray(features[profile])
                arrays[f"{seed}_{arm}_{profile}__predictions"] = np.asarray(predictions[profile])
        print(json.dumps({"seed": seed, "encoder_calls": len(rows)}), flush=True)
    pairs = []
    for seed in SEEDS:
        for arm in ARMS:
            for profile in ("original_integrator_fp64", "symmetric_midpoint_fp64"):
                feature = arrays[f"{seed}_{arm}_{profile}__features"]
                prediction = arrays[f"{seed}_{arm}_{profile}__predictions"]
                for i, dt in enumerate(DT[:-1]):
                    pairs.append({"seed": seed, "arm": arm, "profile": profile, "dt": dt,
                                  "mean_feature_difference": float(np.linalg.norm(feature[i]-feature[i+1], axis=1).mean()),
                                  "max_feature_difference": float(np.linalg.norm(feature[i]-feature[i+1], axis=1).max()),
                                  "mean_output_difference": float(abs(prediction[i]-prediction[i+1]).mean()),
                                  "max_output_difference": float(abs(prediction[i]-prediction[i+1]).max())})
    np.savez_compressed(out / "features_predictions.npz", **arrays)
    write(out / "RESULTS.json", {"rows": rows, "pairs": pairs})
    write(out / "MANIFEST.json", {p.name: sha(p) for p in sorted(out.glob("*")) if p.is_file()})


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    compare(args.source, args.output)
