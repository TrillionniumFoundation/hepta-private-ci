"""Matched fixed-feature heads selected using actual FP32 validation arithmetic."""

import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import platform
import sys
import time

import numpy as np
import scipy

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE.parent/"deployment_precision"))
from backend import Network32, require32
from experiment import SEEDS, data
from generic_readout_controls import run as prior
from model import CELLS, initialize

ARMS = ("hcsn", "generic_rewards", "generic_force", "tanh_state_matched")
KEYS, HIDDEN = prior.KEYS, prior.HIDDEN
LAMBDAS = (0., 1e-12, 1e-10, 1e-8, 1e-6, 1e-4, 1e-2, 1.)
FRESH_SEEDS = {65201: 65421, 65203: 65423, 65209: 65429}
F32 = np.float32


def now():
    return datetime.now(timezone.utc).isoformat()


def arm_order(seed):
    index = SEEDS.index(seed)
    return ARMS[index:]+ARMS[:index]


def encoder_parameters(params):
    # The unused output head has no route to the hidden recurrence.
    return {**{k: params[k].astype(np.float32) for k in HIDDEN},
            "readout": np.zeros(24, dtype=np.float32), "offset": np.zeros(1, dtype=np.float32)}


def checked_forward(model, params, x):
    result = model.forward(encoder_parameters(params), x)
    require32(inputs=x, final_features=result["features"], final_state=result["final_state"])
    if not np.all(np.isfinite(result["features"])) or not np.all(np.isfinite(result["final_state"])):
        raise ArithmeticError("nonfinite FP32 hidden inference")
    if model.arm != "tanh_state_matched" and (result["mass_error"] > 1e-4 or result["minimum_state"] < -1e-7):
        raise ArithmeticError("FP32 probability invariant failed")
    return result


def normalize(features, center, scale):
    require32(raw_features=features, center=center, scale=scale)
    value = (features-center)/scale
    require32(normalized_features=value)
    if not np.all(np.isfinite(value)):
        raise ArithmeticError("nonfinite normalized features")
    return value


def predict(features, weights):
    require32(normalized_features=features, serialized_head=weights)
    value = features@weights[:-1]+weights[-1]
    require32(prediction=value)
    return value


def mse(prediction, target):
    error = prediction.astype(np.float64)-target
    value = float(np.mean(error*error))
    return value if np.isfinite(value) else None


def fit_grid(ft, y, fv, yv):
    if ft.shape != (128, 24) or fv.shape != (64, 24):
        raise ValueError("expected the fixed 24-feature train/validation budget")
    t = time.perf_counter()
    mean64 = ft.astype(np.float64).mean(axis=0)
    std64 = ft.astype(np.float64).std(axis=0, ddof=0)
    zero_variance = std64 == 0
    center = mean64.astype(np.float32)
    scale = np.where(zero_variance, 1., std64).astype(np.float32)
    if not np.all(np.isfinite(center)) or not np.all(np.isfinite(scale)) or not np.all(scale > 0):
        raise ArithmeticError("invalid serialized training statistics")
    statistics_seconds = time.perf_counter()-t
    t = time.perf_counter()
    train_z, val_z = normalize(ft, center, scale), normalize(fv, center, scale)
    normalization_seconds = time.perf_counter()-t
    design = np.column_stack([train_z.astype(np.float64), np.ones(len(y))])
    raw_design = np.column_stack([ft.astype(np.float64), np.ones(len(y))])
    t = time.perf_counter()
    spectrum = prior.spectral(np.linalg.svd(design, compute_uv=False), design.shape)
    raw_spectrum = prior.spectral(np.linalg.svd(raw_design, compute_uv=False), raw_design.shape)
    spectrum_seconds = time.perf_counter()-t
    penalty = np.diag(np.r_[np.ones(24), 0.])
    records, solutions, serialized, train_predictions, validation_predictions = [], [], [], [], []
    best_loss, selected = float("inf"), None
    for index, lam in enumerate(LAMBDAS):
        t = time.perf_counter()
        augmented = np.vstack([design, np.sqrt(len(y)*lam)*penalty])
        targets = np.r_[y, np.zeros(25)]
        weights64, _, rank, singular = np.linalg.lstsq(augmented, targets, rcond=None)
        if not np.all(np.isfinite(weights64)):
            raise ArithmeticError("nonfinite FP64 solver result")
        residual = design@weights64-y
        normal = design.T@residual/len(y)+lam*penalty@weights64
        fit_seconds = time.perf_counter()-t
        t = time.perf_counter()
        with np.errstate(over="ignore", invalid="ignore"):
            weights32 = weights64.astype(np.float32)
        serialization_seconds = time.perf_counter()-t
        t = time.perf_counter()
        with np.errstate(over="ignore", invalid="ignore"):
            train_prediction = predict(train_z, weights32)
        train_prediction_seconds = time.perf_counter()-t
        t = time.perf_counter()
        with np.errstate(over="ignore", invalid="ignore"):
            val_prediction = predict(val_z, weights32)
        val_loss = mse(val_prediction, yv)
        validation_seconds = time.perf_counter()-t
        eligible = bool(np.all(np.isfinite(weights32)) and np.all(np.isfinite(train_prediction))
                        and np.all(np.isfinite(val_prediction)) and val_loss is not None)
        records.append({"lambda": lam, "eligible": eligible,
                        "ineligible_reason": None if eligible else "nonfinite serialized head or actual prediction",
                        "fp64_surrogate_training_mse": float(np.mean(residual*residual)),
                        "fp64_surrogate_training_mean_objective": float(np.mean(residual*residual)+lam*(weights64[:-1]@weights64[:-1])),
                        "actual_fp32_training_mse": mse(train_prediction, y),
                        "actual_fp32_validation_mse": val_loss,
                        "augmented_rank": int(rank), "augmented_spectrum": prior.spectral(singular, augmented.shape),
                        "normal_residual_inf_for_mean_objective": float(np.max(abs(normal))),
                        "serialized_head_max_abs": float(np.max(abs(weights32))) if np.all(np.isfinite(weights32)) else None,
                        "head_quantization_max_error": float(np.max(abs(weights32.astype(np.float64)-weights64))) if np.all(np.isfinite(weights32)) else None,
                        "fit_seconds": fit_seconds, "coefficient_serialization_seconds": serialization_seconds,
                        "train_prediction_seconds": train_prediction_seconds, "validation_seconds": validation_seconds})
        solutions.append(weights64)
        serialized.append(weights32)
        train_predictions.append(train_prediction)
        validation_predictions.append(val_prediction)
        if eligible and val_loss < best_loss:
            selected, best_loss = index, val_loss
    arrays = {"raw_train_features32": ft, "raw_validation_features32": fv,
              "normalized_train_features32": train_z, "normalized_validation_features32": val_z,
              "training_mean64": mean64, "training_std64": std64, "center32": center, "scale32": scale,
              "zero_variance": zero_variance, "lambda_grid": np.asarray(LAMBDAS),
              "grid_weights64": np.asarray(solutions), "grid_weights32": np.asarray(serialized),
              "grid_train_prediction32": np.asarray(train_predictions),
              "grid_validation_prediction32": np.asarray(validation_predictions),
              "selected_grid_index": np.asarray(-1 if selected is None else selected, dtype=np.int64)}
    receipt = {"grid": records, "selected_grid_index": selected,
               "selected_lambda": None if selected is None else LAMBDAS[selected],
               "actual_fp32_validation_mse": None if selected is None else best_loss,
               "raw_training_design": raw_spectrum, "normalized_training_design": spectrum,
               "zero_variance_feature_count": int(zero_variance.sum()),
               "minimum_stored_scale": float(np.min(scale)), "maximum_stored_scale": float(np.max(scale)),
               "statistics_seconds": statistics_seconds, "normalization_seconds": normalization_seconds,
               "spectrum_seconds": spectrum_seconds}
    return None if selected is None else serialized[selected].copy(), center, scale, receipt, arrays


def thread_contract():
    names = ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS")
    values = {name: os.environ.get(name) for name in names}
    if any(value != "1" for value in values.values()):
        raise RuntimeError("launch must explicitly set all declared numerical thread limits to one")
    return values


def fit(primary, output):
    started = time.perf_counter()
    threads = thread_contract()
    summary, primary_source = prior.primary_evidence(primary)
    output.mkdir(parents=True, exist_ok=False)
    pins = dict(primary_source["sha256"])
    dependencies = [HERE/"run.py", HERE/"PROTOCOL.md", HERE.parent/"deployment_precision/backend.py",
                    HERE.parent/"generic_readout_controls/run.py"]
    pins.update({str(path.relative_to(ROOT)): prior.digest(path) for path in dependencies})
    prior.write(output/"SOURCE_SEAL.json", {"created_at_utc": now(), "sha256": pins,
                "primary_summary_sha256": prior.digest(primary/"SUMMARY.json"),
                "primary_source_seal_sha256": prior.digest(primary/"SOURCE_SEAL.json"),
                "python": platform.python_version(), "numpy": np.__version__, "scipy": scipy.__version__,
                "threads": threads, "device": "current_executor_cpu", "post_primary_new_prior": True,
                "objective": "mean_sse_plus_lambda_nonintercept_l2", "runtime_arithmetic": "float32"})
    records, artifacts = [], {}
    for seed in SEEDS:
        with np.load(primary/f"data_{seed}.npz", allow_pickle=False) as saved:
            x, y, xv, yv = (saved[k] for k in ("train_x", "train_y", "validation_x", "validation_y"))
        x32, xv32 = x.astype(np.float32), xv.astype(np.float32)
        for arm in arm_order(seed):
            row_start = time.perf_counter()
            with np.load(primary/f"{seed}_{arm}.npz", allow_pickle=False) as saved:
                original = prior.parameters(saved, "initial_")
            expected = initialize(seed)
            if not all(np.array_equal(original[key], expected[key]) for key in KEYS):
                raise ValueError("initial parameters differ from primary initializer")
            t = time.perf_counter()
            model = Network32(arm)
            setup_seconds = time.perf_counter()-t
            t = time.perf_counter()
            train = checked_forward(model, original, x32)
            train_feature_seconds = time.perf_counter()-t
            t = time.perf_counter()
            valid = checked_forward(model, original, xv32)
            validation_feature_seconds = time.perf_counter()-t
            weights, center, scale, selection, arrays = fit_grid(train["features"], y, valid["features"], yv)
            gridname = f"{seed}_{arm}_fit_arrays.npz"
            t = time.perf_counter()
            prior.archive(output/gridname, **arrays)
            if weights is None:
                prior.write(output/f"{seed}_{arm}_NO_FINITE_HEAD.json", selection)
                raise ArithmeticError("all predeclared heads were ineligible; no replacement candidate")
            candidate = {key: original[key].astype(np.float32) for key in HIDDEN}
            candidate.update(readout=weights[:-1].copy(), offset=weights[-1:].copy(),
                             center32=center, scale32=scale)
            require32(**candidate)
            if sum(a.size for a in candidate.values()) != 313:
                raise AssertionError("candidate storage budget changed")
            filename = f"{seed}_{arm}_standardized_fp32.npz"
            prior.archive(output/filename, **candidate)
            serialization_seconds = time.perf_counter()-t
            artifacts.update({filename: prior.digest(output/filename), gridname: prior.digest(output/gridname)})
            row = {"seed": seed, "arm": arm, "candidate": filename, "candidate_sha256": artifacts[filename],
                   "fit_arrays": gridname, "fit_arrays_sha256": artifacts[gridname], "selection": selection,
                   "hidden_source": f"task_run/{seed}_{arm}.npz initial_* rounded once to float32",
                   "original_initialization_bitwise_verified": True, "hidden_optimizer_steps": 0,
                   "supervised_head_scalars": 25, "stored_training_statistics": 48, "fixed_hidden_scalars": 240,
                   "candidate_array_scalars": 313, "stored_state_scalars": CELLS*model.state_size,
                   "state_degrees_of_freedom": CELLS*(model.state_size-(arm != "tanh_state_matched")),
                   "training_feature_dtype": str(train["features"].dtype),
                   "normalized_feature_dtype": str(arrays["normalized_train_features32"].dtype),
                   "serialized_head_dtype": str(weights.dtype), "head_prediction_dtype": str(arrays["grid_train_prediction32"].dtype),
                   "mass_error": max(train["mass_error"], valid["mass_error"]),
                   "minimum_state": min(train["minimum_state"], valid["minimum_state"]),
                   "setup_seconds": setup_seconds, "train_feature_seconds": train_feature_seconds,
                   "validation_feature_seconds": validation_feature_seconds,
                   "serialization_seconds": serialization_seconds, "whole_candidate_seconds": time.perf_counter()-row_start}
            records.append(row)
            print(json.dumps({"fit_seed": seed, "arm": arm, "selected_lambda": selection["selected_lambda"],
                              "validation_mse": selection["actual_fp32_validation_mse"]}), flush=True)
    prior.write(output/"FIT.json", {"records": records, "post_primary_new_prior": True,
                "primary_test_arrays_accessed": False, "fresh_data_generated": False,
                "hidden_optimizer_steps": 0, "selected_candidates": len(records),
                "ridge_solutions": len(records)*len(LAMBDAS),
                "wall_seconds_after_imports": time.perf_counter()-started, "finished_at_utc": now()})
    prior.write(output/"CANDIDATES_SEAL.json", {"sealed_at_utc": now(), "artifacts": artifacts,
                "fit_sha256": prior.digest(output/"FIT.json"), "source_seal_sha256": prior.digest(output/"SOURCE_SEAL.json"),
                "primary_data_sha256": summary["data_sha256"], "selected_candidates": len(records),
                "fresh_id_seeds": FRESH_SEEDS, "fresh_ood_seed_offset": 10000,
                "episodes_per_population": 1024, "fresh_data_generated_before_seal": False})


def evaluate(primary, output):
    started = time.perf_counter()
    threads = thread_contract()
    summary, _ = prior.primary_evidence(primary)
    seal, source = prior.read(output/"CANDIDATES_SEAL.json"), prior.read(output/"SOURCE_SEAL.json")
    if prior.digest(output/"FIT.json") != seal["fit_sha256"] or prior.digest(output/"SOURCE_SEAL.json") != seal["source_seal_sha256"]:
        raise ValueError("fit/source seal mismatch")
    if prior.digest(primary/"SUMMARY.json") != source["primary_summary_sha256"] or prior.digest(primary/"SOURCE_SEAL.json") != source["primary_source_seal_sha256"]:
        raise ValueError("primary evidence changed")
    if seal["primary_data_sha256"] != summary["data_sha256"] or source["threads"] != threads:
        raise ValueError("primary data or thread contract changed")
    for name, sha in source["sha256"].items():
        if prior.digest(ROOT/name) != sha:
            raise ValueError("source changed: "+name)
    for name, sha in seal["artifacts"].items():
        if prior.digest(output/name) != sha:
            raise ValueError("artifact changed: "+name)
    fit_report = prior.read(output/"FIT.json")
    expected = {(s, a) for s in SEEDS for a in ARMS}
    if len(fit_report["records"]) != 12 or {(r["seed"], r["arm"]) for r in fit_report["records"]} != expected:
        raise ValueError("all twelve candidates must be sealed before fresh data")
    prior.write(output/"FRESH_DATA_ACCESS_STARTED.json", {"started_at_utc": now(),
                "candidates_seal_sha256": prior.digest(output/"CANDIDATES_SEAL.json")})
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
            x32 = x.astype(np.float32)
            generation_seconds = time.perf_counter()-t
            filename = f"fresh_{population}_{data_seed}.npz"
            t = time.perf_counter()
            prior.archive(output/filename, x=x, x32=x32, target=target)
            serialization_seconds = time.perf_counter()-t
            datasets.append({"model_seed": seed, "population": population, "data_seed": data_seed,
                             "episodes": len(target), "artifact": filename, "sha256": prior.digest(output/filename),
                             "arrays": {name: prior.array_identity(a) for name, a in (("x", x), ("x32", x32), ("target", target))},
                             "generation_seconds": generation_seconds, "serialization_seconds": serialization_seconds})
            for arm in arm_order(seed):
                row_start = time.perf_counter()
                item = next(r for r in fit_report["records"] if r["seed"] == seed and r["arm"] == arm)
                with np.load(output/item["candidate"], allow_pickle=False) as saved:
                    candidate = {key: saved[key].copy() for key in (*KEYS, "center32", "scale32")}
                require32(**candidate)
                t = time.perf_counter()
                model = Network32(arm)
                setup_seconds = time.perf_counter()-t
                t = time.perf_counter()
                result = checked_forward(model, candidate, x32)
                forward_seconds = time.perf_counter()-t
                t = time.perf_counter()
                normalized = normalize(result["features"], candidate["center32"], candidate["scale32"])
                prediction = predict(normalized, np.r_[candidate["readout"], candidate["offset"]])
                normalization_and_head_seconds = time.perf_counter()-t
                score = mse(prediction, target)
                finite = bool(np.all(np.isfinite(prediction)) and score is not None)
                filename = f"{seed}_{arm}_{population}_prediction.npz"
                t = time.perf_counter()
                prior.archive(output/filename, prediction32=prediction, raw_features32=result["features"],
                              normalized_features32=normalized, first_four_final_states32=result["final_state"][:4])
                serialization_seconds = time.perf_counter()-t
                row = {"seed": seed, "arm": arm, "population": population, "data_seed": data_seed,
                       "candidate": item["candidate"], "candidate_sha256": item["candidate_sha256"],
                       "selected_lambda": item["selection"]["selected_lambda"], "finite": finite,
                       "mse": score, "zero_predictor_mse": float(np.mean(target**2)), "episodes": len(target),
                       "prediction_dtype": str(prediction.dtype), "normalized_features_dtype": str(normalized.dtype),
                       "hidden_dtype": result["dtype"], "mass_error": result["mass_error"], "minimum_state": result["minimum_state"],
                       "prediction_artifact": filename, "prediction_sha256": prior.digest(output/filename),
                       "setup_seconds": setup_seconds, "forward_seconds": forward_seconds,
                       "normalization_and_head_seconds": normalization_and_head_seconds,
                       "serialization_seconds": serialization_seconds, "whole_candidate_seconds": time.perf_counter()-row_start}
                records.append(row)
                print(json.dumps({k: row[k] for k in ("seed", "arm", "population", "mse", "finite")}), flush=True)
    prior.write(output/"EVALUATION.json", {"records": records, "datasets": datasets, "post_primary_new_prior": True,
                "candidate_count": 12, "fresh_population_count": 6, "fp32_hidden_forwards": len(records),
                "fresh_data_used_for_selection": False, "primary_test_arrays_accessed": False,
                "all_predictions_finite": all(r["finite"] for r in records),
                "candidates_seal_sha256": prior.digest(output/"CANDIDATES_SEAL.json"),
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

