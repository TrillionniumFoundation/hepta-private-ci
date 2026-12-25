"""Frozen generic readout diagnosis with separate fit/seal and fresh evaluation."""

import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import platform
import sys
import time

import numpy as np
import scipy

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path.insert(0, str(HERE.parent))
from model import CELLS, Network, initialize
from experiment import ARMS, SEEDS, checked, data

GENERIC_ARMS = ("generic_rewards", "generic_force")
KEYS = ("input", "bias", "recurrent", "readout", "offset")
HIDDEN = KEYS[:3]
LAMBDAS = (0., 1e-5, 1e-3, .01, 1.)
FRESH_SEEDS = {65201: 65321, 65203: 65323, 65209: 65329}


def now():
    return datetime.now(timezone.utc).isoformat()


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def array_identity(value):
    return {"shape": list(value.shape), "dtype": str(value.dtype),
            "contiguous_bytes_sha256": hashlib.sha256(np.ascontiguousarray(value).tobytes()).hexdigest()}


def read(path):
    return json.loads(path.read_text())


def write(path, value):
    with path.open("x") as stream:
        stream.write(json.dumps(value, indent=2, allow_nan=False)+"\n")


def archive(path, **arrays):
    with path.open("xb") as stream:
        np.savez_compressed(stream, **arrays)


def primary_evidence(primary):
    summary, source = read(primary/"SUMMARY.json"), read(primary/"SOURCE_SEAL.json")
    identities = {(r["seed"], r["arm"]) for r in summary["records"]}
    if len(summary["records"]) != 15 or identities != {(s, a) for s in SEEDS for a in ARMS}:
        raise ValueError("all 15 original primary arms are required")
    for name, sha in source["sha256"].items():
        if digest(ROOT/name) != sha:
            raise ValueError("primary source changed: "+name)
    for name, sha in summary["data_sha256"].items():
        if digest(primary/name) != sha:
            raise ValueError("primary data changed: "+name)
    for row in summary["records"]:
        name = f'{row["seed"]}_{row["arm"]}.npz'
        if digest(primary/name) != row["artifact_sha256"]:
            raise ValueError("primary artifact changed: "+name)
    return summary, source


def parameters(saved, prefix=""):
    result = {k: saved[prefix+k].copy() for k in KEYS}
    if any(v.dtype != np.float64 or not np.all(np.isfinite(v)) for v in result.values()):
        raise ValueError("expected finite FP64 parameters")
    return result


def spectral(singular, shape):
    cutoff = np.finfo(np.float64).eps*max(shape)*singular[0]
    condition = None if singular[-1] == 0 else float(singular[0]/singular[-1])
    if condition is not None and not np.isfinite(condition):
        condition = None
    return {"shape": list(shape), "singular_values": singular.tolist(),
            "numerical_cutoff": float(cutoff),
            "effective_rank": int(np.sum(singular > cutoff)),
            "condition_2": condition, "condition_infinite": condition is None}


def fit_grid(features, target, validation, labels):
    design = np.column_stack([features, np.ones(len(target))])
    penalty = np.diag(np.r_[np.ones(features.shape[1]), 0.])
    if design.shape != (128, 25) or validation.shape != (64, 24):
        raise ValueError("unexpected feature budget")
    spectral_start = time.perf_counter()
    spectrum = spectral(np.linalg.svd(design, compute_uv=False), design.shape)
    spectrum_seconds = time.perf_counter()-spectral_start
    records, weights_all, train_all, validation_all = [], [], [], []
    best_loss, selected = float("inf"), None
    for index, lam in enumerate(LAMBDAS):
        started = time.perf_counter()
        augmented = np.vstack([design, np.sqrt(lam)*penalty])
        values = np.r_[target, np.zeros(design.shape[1])]
        weights, _, rank, singular = np.linalg.lstsq(augmented, values, rcond=None)
        prediction = features@weights[:-1]+weights[-1]
        error = prediction-target
        normal = design.T@(design@weights-target)+lam*penalty@weights
        fit_seconds = time.perf_counter()-started
        started = time.perf_counter()
        validation_prediction = validation@weights[:-1]+weights[-1]
        validation_error = validation_prediction-labels
        loss = .5*float(validation_error@validation_error)/len(labels)
        validation_seconds = time.perf_counter()-started
        if not all(np.all(np.isfinite(v)) for v in (weights, prediction, validation_prediction, singular)):
            raise ArithmeticError("nonfinite grid solution")
        records.append({"lambda": lam, "training_half_mse": .5*float(error@error)/len(target),
                        "validation_half_mse": loss,
                        "training_objective_sum_sse_plus_penalty": float(error@error+lam*(weights[:-1]@weights[:-1])),
                        "augmented_rank": int(rank), "augmented_spectrum": spectral(singular, augmented.shape),
                        "normal_residual_inf": float(np.max(abs(normal))),
                        "max_abs_head_coefficient": float(np.max(abs(weights))),
                        "head_coefficient_l2": float(np.linalg.norm(weights)),
                        "fit_seconds": fit_seconds, "validation_seconds": validation_seconds})
        weights_all.append(weights)
        train_all.append(prediction)
        validation_all.append(validation_prediction)
        if loss < best_loss:
            selected, best_loss = index, loss
    if selected is None:
        raise ArithmeticError("no finite validation candidate")
    arrays = {"lambda_grid": np.asarray(LAMBDAS), "grid_weights": np.asarray(weights_all),
              "grid_train_prediction": np.asarray(train_all),
              "grid_validation_prediction": np.asarray(validation_all),
              "train_features": features, "validation_features": validation,
              "training_design_singular_values": np.asarray(spectrum["singular_values"]),
              "selected_grid_index": np.asarray(selected, dtype=np.int64)}
    return weights_all[selected].copy(), {"selected_grid_index": selected,
            "selected_lambda": LAMBDAS[selected], "validation_half_mse": best_loss,
            "grid": records, "training_design": spectrum,
            "spectrum_seconds": spectrum_seconds}, arrays


def fit(primary, output):
    started = time.perf_counter()
    summary, source = primary_evidence(primary)
    output.mkdir(parents=True, exist_ok=False)
    pins = dict(source["sha256"])
    pins.update({str((HERE/name).relative_to(ROOT)): digest(HERE/name)
                 for name in ("run.py", "PROTOCOL.md")})
    write(output/"SOURCE_SEAL.json", {"created_at_utc": now(), "sha256": pins,
          "primary_summary_sha256": digest(primary/"SUMMARY.json"),
          "primary_source_seal_sha256": digest(primary/"SOURCE_SEAL.json"),
          "python": platform.python_version(), "numpy": np.__version__, "scipy": scipy.__version__,
          "device": "current_executor_cpu", "arithmetic": "float64", "post_primary_followup": True})
    records, artifacts = [], {}
    for seed in SEEDS:
        with np.load(primary/f"data_{seed}.npz", allow_pickle=False) as saved:
            x, y, xv, yv = (saved[k] for k in ("train_x", "train_y", "validation_x", "validation_y"))
        for arm in GENERIC_ARMS:
            row_start = time.perf_counter()
            with np.load(primary/f"{seed}_{arm}.npz", allow_pickle=False) as saved:
                original = parameters(saved, "initial_")
            expected = initialize(seed)
            if not all(np.array_equal(original[k], expected[k]) for k in KEYS):
                raise ValueError("saved initial arrays differ from pinned initialization")
            t = time.perf_counter()
            model = Network(arm)
            setup_seconds = time.perf_counter()-t
            t = time.perf_counter()
            train = checked(model.forward(original, x), arm)
            train_feature_seconds = time.perf_counter()-t
            t = time.perf_counter()
            valid = checked(model.forward(original, xv), arm)
            validation_feature_seconds = time.perf_counter()-t
            weights, selection, arrays = fit_grid(train["features"], y, valid["features"], yv)
            candidate = {k: v.copy() for k, v in original.items()}
            candidate["readout"], candidate["offset"] = weights[:-1].copy(), weights[-1:].copy()
            if not all(np.array_equal(candidate[k], original[k]) for k in HIDDEN):
                raise AssertionError("hidden parameters changed")
            filename = f"{seed}_{arm}_frozen_ridge_selected.npz"
            gridname = f"{seed}_{arm}_fit_arrays.npz"
            t = time.perf_counter()
            archive(output/filename, **candidate)
            archive(output/gridname, **arrays)
            serialization_seconds = time.perf_counter()-t
            artifacts.update({filename: digest(output/filename), gridname: digest(output/gridname)})
            row = {"seed": seed, "arm": arm, "candidate": filename,
                   "candidate_sha256": artifacts[filename], "fit_arrays": gridname,
                   "fit_arrays_sha256": artifacts[gridname], "selection": selection,
                   "hidden_source": f"task_run/{seed}_{arm}.npz initial_*",
                   "initialization_bitwise_verified": True, "hidden_weight_delta_l2": 0.,
                   "trainable_scalars": 25, "fixed_hidden_scalars": 240,
                   "stored_state_scalars": CELLS*model.state_size,
                   "state_degrees_of_freedom": CELLS*(model.state_size-1),
                   "training_steps": 0, "ridge_solutions": len(LAMBDAS),
                   "max_abs_selected_head": float(np.max(abs(weights))),
                   "selected_head_l2": float(np.linalg.norm(weights)),
                   "mass_error": max(train["mass_error"], valid["mass_error"]),
                   "minimum_state": min(train["minimum_state"], valid["minimum_state"]),
                   "setup_seconds": setup_seconds, "train_feature_seconds": train_feature_seconds,
                   "validation_feature_seconds": validation_feature_seconds,
                   "serialization_seconds": serialization_seconds,
                   "whole_candidate_seconds": time.perf_counter()-row_start}
            records.append(row)
            print(json.dumps({"fit_seed": seed, "arm": arm,
                              "selected_lambda": selection["selected_lambda"],
                              "validation_mse": 2*selection["validation_half_mse"]}), flush=True)
    write(output/"FIT.json", {"records": records, "post_primary_followup": True,
          "primary_test_arrays_accessed": False, "fresh_data_generated": False,
          "hidden_optimizer_steps": 0, "selected_candidates": len(records),
          "ridge_solutions": len(records)*len(LAMBDAS),
          "wall_seconds_after_imports": time.perf_counter()-started, "finished_at_utc": now()})
    write(output/"CANDIDATES_SEAL.json", {"sealed_at_utc": now(), "artifacts": artifacts,
          "fit_sha256": digest(output/"FIT.json"), "source_seal_sha256": digest(output/"SOURCE_SEAL.json"),
          "primary_data_sha256": summary["data_sha256"], "selected_candidates": len(records),
          "fresh_id_seeds": FRESH_SEEDS, "episodes_per_population": 1024,
          "fresh_ood_seed_offset": 10000, "fresh_data_generated_before_seal": False})


def evaluate(primary, output):
    started = time.perf_counter()
    summary, _ = primary_evidence(primary)
    seal, source = read(output/"CANDIDATES_SEAL.json"), read(output/"SOURCE_SEAL.json")
    if digest(output/"FIT.json") != seal["fit_sha256"] or digest(output/"SOURCE_SEAL.json") != seal["source_seal_sha256"]:
        raise ValueError("fit/source seal mismatch")
    if digest(primary/"SUMMARY.json") != source["primary_summary_sha256"] or digest(primary/"SOURCE_SEAL.json") != source["primary_source_seal_sha256"]:
        raise ValueError("primary evidence changed")
    if seal["primary_data_sha256"] != summary["data_sha256"]:
        raise ValueError("primary data identities changed")
    for name, sha in source["sha256"].items():
        if digest(ROOT/name) != sha:
            raise ValueError("source changed: "+name)
    for name, sha in seal["artifacts"].items():
        if digest(output/name) != sha:
            raise ValueError("sealed artifact changed: "+name)
    fit_report = read(output/"FIT.json")
    identities = {(r["seed"], r["arm"]) for r in fit_report["records"]}
    if len(fit_report["records"]) != 6 or identities != {(s, a) for s in SEEDS for a in GENERIC_ARMS}:
        raise ValueError("all six fixed candidates are required before fresh access")
    write(output/"FRESH_DATA_ACCESS_STARTED.json", {"started_at_utc": now(),
          "candidates_seal_sha256": digest(output/"CANDIDATES_SEAL.json"),
          "source_seal_sha256": digest(output/"SOURCE_SEAL.json")})
    datasets, records = [], []
    for seed in SEEDS:
        for population in ("id", "ood"):
            data_seed = FRESH_SEEDS[seed]+(10000 if population == "ood" else 0)
            t = time.perf_counter()
            x, target = data(data_seed, 1024)
            if population == "ood":
                x[:, :, 0] *= 1.5
                x[:, :, 2] *= 1.5
                target *= 1.5
            generation_seconds = time.perf_counter()-t
            name = f"fresh_{population}_{data_seed}.npz"
            t = time.perf_counter()
            archive(output/name, x=x, target=target)
            serialization_seconds = time.perf_counter()-t
            datasets.append({"model_seed": seed, "population": population, "data_seed": data_seed,
                             "episodes": len(target), "artifact": name, "sha256": digest(output/name),
                             "x": array_identity(x), "target": array_identity(target),
                             "generation_seconds": generation_seconds,
                             "serialization_seconds": serialization_seconds})
            for item in (r for r in fit_report["records"] if r["seed"] == seed):
                row_start = time.perf_counter()
                with np.load(output/item["candidate"], allow_pickle=False) as saved:
                    params = parameters(saved)
                t = time.perf_counter()
                model = Network(item["arm"])
                setup_seconds = time.perf_counter()-t
                t = time.perf_counter()
                result = checked(model.forward(params, x, target), item["arm"])
                forward_seconds = time.perf_counter()-t
                if result["features"].dtype != np.float64 or result["prediction"].dtype != np.float64:
                    raise TypeError("FP64 inference contract failed")
                name = f'{seed}_{item["arm"]}_{population}_prediction.npz'
                t = time.perf_counter()
                archive(output/name, prediction=result["prediction"], features=result["features"],
                        first_four_final_states=result["final_state"][:4])
                serialization_seconds = time.perf_counter()-t
                row = {"seed": seed, "arm": item["arm"], "population": population,
                       "data_seed": data_seed, "episodes": len(target), "arithmetic": "float64",
                       "candidate": item["candidate"], "candidate_sha256": item["candidate_sha256"],
                       "selected_lambda": item["selection"]["selected_lambda"],
                       "mse": 2*result["loss"], "zero_predictor_mse": float(np.mean(target**2)),
                       "mass_error": result["mass_error"], "minimum_state": result["minimum_state"],
                       "prediction_artifact": name, "prediction_sha256": digest(output/name),
                       "setup_seconds": setup_seconds, "forward_seconds": forward_seconds,
                       "serialization_seconds": serialization_seconds,
                       "whole_candidate_seconds": time.perf_counter()-row_start}
                records.append(row)
                print(json.dumps({k: row[k] for k in ("seed", "arm", "population", "mse")}), flush=True)
    write(output/"EVALUATION.json", {"records": records, "datasets": datasets,
          "post_primary_followup": True, "fresh_populations": 6,
          "selected_candidates": 6, "fp64_model_forwards": len(records),
          "primary_test_arrays_accessed": False, "fresh_data_used_for_selection": False,
          "candidates_seal_sha256": digest(output/"CANDIDATES_SEAL.json"),
          "wall_seconds_after_imports": time.perf_counter()-started, "finished_at_utc": now()})


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("phase", choices=("fit", "evaluate"))
    parser.add_argument("--primary", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    (fit if args.phase == "fit" else evaluate)(args.primary.resolve(), args.output.resolve())


if __name__ == "__main__":
    main()

