"""Read only TRAIN to separate coefficient compression, covariance, and refitting."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import resource
import sys
import time

import numpy as np

BASE = Path("/home/qian-qi/hepta-cells-ca1a-clock-20261207-audit/v2")
PINS = {
    "train": ("observability_train_controlled_v2/results", "95588bed00dcd3b54ec8bb4a9832e85a068cc4e7a22c76bc3093023d51d1c37e"),
    "heads": ("supervised_coefficient_basis_fit_v1/results", "514b2cafbbba0769d1623c50495d914e8ef1f1da77ce73be60d495331e830f5d"),
    "old_cv": ("conditional_cv_readout_fit_v1/results", "bd547e7f06f3602e97669cd7cdfe7f5d8d2fcbda2149131a544800d2b1bf35f1"),
}
MODELS = ("860201__hcsn", "860201__ordinary_linear", "860203__hcsn", "860203__ordinary_linear")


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
            raise ValueError("source_manifest")
        for name, sha in json.loads((root / "MANIFEST.json").read_text()).items():
            p = root / name
            if not p.resolve().is_relative_to(root.resolve()) or digest(p) != sha:
                raise ValueError("complete_original_bytes")
        roots[label] = root
    return roots


def read(data, key, label, reads):
    start = time.perf_counter()
    array = data[key]
    reads.append({"archive": label, "key": key, "bytes": array.nbytes,
        "shape": list(array.shape), "seconds": time.perf_counter() - start})
    return array


def output_record(value):
    return {"per_output": value.tolist(), "per_family": value.reshape(2, 2).mean(-1).tolist()}


def mean_output(value):
    return np.mean(value.reshape(-1, 4), axis=0)


def close(actual, expected, label):
    error = float(abs(actual - expected).max())
    if error > 2e-10 * (1 + float(abs(expected).max())):
        raise ArithmeticError(label)
    return error


def run(args, cost):
    started = time.perf_counter()
    args.output.mkdir(parents=True, exist_ok=False)
    if (BASE / "observability_train_v1").exists():
        raise RuntimeError("original_unknown_artifact_appeared")
    roots = checked()
    rows, reads, arrays = [], [], {}
    with np.load(roots["train"] / "TRAIN.npz", allow_pickle=False) as train, np.load(
            roots["heads"] / "BASIS_HEADS.npz", allow_pickle=False) as heads, np.load(
            roots["old_cv"] / "CV_HEADS.npz", allow_pickle=False) as old:
        for seed in (930823, 930827):
            target = read(train, f"{seed}__target_10", "TRAIN", reads)
            for model in MODELS:
                prefix = f"{seed}__{model}"
                native = np.asarray([read(train, prefix + f"__{dt}__aligned", "TRAIN", reads) for dt in ("0.025", "0.0125")])
                fields = ("output_scale", "orthogonal_basis", "channel_scale", "provisional_coefficients_common_units",
                    "provisional_weights", "provisional_scale", "provisional_target_scale",
                    "provisional_train_prediction", "provisional_initial_prediction", "train_prediction")
                values = {name: read(heads, prefix + "__" + name, "HEADS", reads) for name in fields}
                old_scale = read(old, prefix + "__output_scale", "OLD_CV", reads)
                if not np.array_equal(old_scale, values["output_scale"]):
                    raise ValueError("original_output_scale_changed")
                output_scale, q, channel = values["output_scale"], values["orthogonal_basis"], values["channel_scale"]
                weight, scale, target_scale = values["provisional_weights"], values["provisional_scale"], values["provisional_target_scale"]
                fast = native[..., :224].reshape(2, 64, 4, 8, 28)
                if not np.array_equal(channel, np.maximum(np.sqrt(np.mean(fast ** 2, axis=(0, 1, 2, 3))), 1e-12)):
                    raise ArithmeticError("exact_common_channel_units")
                if not np.array_equal(target_scale, np.maximum(np.sqrt(np.mean(target ** 2, axis=(0, 1))), 1e-12)):
                    raise ArithmeticError("exact_TRAIN_target_units")
                physical = weight / scale[:, None]
                m = (physical[:224].reshape(8, 28, 4) * channel[None, :, None]).transpose(1, 0, 2).reshape(28, 32)
                if not np.array_equal(m, values["provisional_coefficients_common_units"]):
                    raise ArithmeticError("exact_common_coefficient_units")
                residual_coefficient = m - q @ (q.T @ m)
                blocks = residual_coefficient.reshape(28, 8, 4).transpose(1, 0, 2)
                z = fast / channel
                component_normalized = np.einsum("...ij,ijo->...io", z, blocks)
                component = component_normalized * target_scale / output_scale
                full_reconstructed = (native / scale) @ weight * target_scale
                compressed_weight = (q.T @ m).reshape(3, 8, 4).transpose(1, 0, 2)
                initial_reconstructed = (np.einsum("...ij,ijo->...o", z @ q, compressed_weight)
                    + native[..., -2:] @ physical[-2:]) * target_scale
                cost["diagnostic_linear_evaluations"] += 2
                predictions = {"full": values["provisional_train_prediction"], "initial": values["provisional_initial_prediction"],
                    "refit": values["train_prediction"], "old_cv": read(old, prefix + "__train_prediction", "OLD_CV", reads)}
                checks = {"full_reconstruction_linf": close(full_reconstructed, predictions["full"], "full_prediction_reconstruction"),
                    "initial_reconstruction_linf": close(initial_reconstructed, predictions["initial"], "initial_prediction_reconstruction")}
                truth = np.broadcast_to(target, predictions["full"].shape) / output_scale
                residuals = {name: truth - value / output_scale for name, value in predictions.items()}
                risk = {name: mean_output(value ** 2) for name, value in residuals.items()}
                delta = (predictions["full"] - predictions["initial"]) / output_scale
                checks["component_sum_linf"] = close(component.sum(-2), delta, "population_residual_sum")
                squared, cross = mean_output(delta ** 2), 2 * mean_output(residuals["full"] * delta)
                checks["risk_identity_linf"] = close(risk["initial"] - risk["full"], squared + cross, "risk_decomposition")
                flat = component.reshape(-1, 8, 4)
                pair = np.einsum("nio,njo->ijo", flat, flat) / len(flat)
                within = pair[np.arange(8), np.arange(8)].sum(0)
                checks["pair_sum_linf"] = close(pair.sum((0, 1)), squared, "population_pair_identity")
                tail = float(np.sum(residual_coefficient ** 2))
                mean_state_norm = float(np.mean(np.sum(z ** 2, axis=(-2, -1))))
                actual = float(np.mean(np.sum(component_normalized.sum(-2) ** 2, axis=-1)))
                isotropic = mean_state_norm * tail / 224
                for name, value in residuals.items():
                    arrays[prefix + "__residual_" + name] = value
                    cost["target_scalar_residual_terms"] += value.size
                    cost["target_residual_arrays"] += 1
                arrays[prefix + "__population_delta"] = component
                arrays[prefix + "__population_pair_matrix"] = pair
                rows.append({"seed": seed, "model": model, "risk": {k: output_record(v) for k, v in risk.items()},
                    "compression_squared": output_record(squared), "full_residual_twice_cross": output_record(cross),
                    "initial_minus_full_risk": output_record(risk["initial"] - risk["full"]),
                    "refit_minus_initial_risk": output_record(risk["refit"] - risk["initial"]),
                    "refit_to_old_cv_risk": {"per_output": (risk["refit"] / np.maximum(risk["old_cv"], 1e-300)).tolist(),
                        "per_family": (risk["refit"].reshape(2, 2).mean(-1) / np.maximum(risk["old_cv"].reshape(2, 2).mean(-1), 1e-300)).tolist()},
                    "population_within": output_record(within), "population_cross": output_record(squared - within),
                    "coefficient_tail_squared": tail, "coefficient_tail_fraction": tail / float(np.sum(m ** 2)),
                    "provisional_normalized_target_metric": {"actual_prediction_delta_vector_mse": actual,
                        "isotropic_reference": isotropic, "actual_to_isotropic": actual / isotropic if isotropic else None,
                        "mean_state_norm_squared": mean_state_norm, "mean_norm_bound_squared": mean_state_norm * tail},
                    "checks": checks})
    if len(rows) != 8 or cost != {"diagnostic_linear_evaluations": 16, "target_scalar_residual_terms": 65536, "target_residual_arrays": 32}:
        raise ValueError("fixed_complete_diagnostic_budget")
    checked()
    np.savez_compressed(args.output / "DIAGNOSTIC_ARRAYS.npz", **arrays)
    result = {"schema": "hepta.supervised-coefficient-TRAIN-risk-diagnostic.v1",
        "rows": rows, "array_reads": reads, "cost": cost, "future_arrays_read": 0,
        "new_fits": 0, "new_svd": 0, "new_encoder_steps": 0, "new_teacher_calls": 0,
        "new_future_prediction_passes": 0, "new_predictive_candidates": 0,
        "authority": "UNANCHORED", "adoption": "HOLD", "retention": "NOT_ASSESSED",
        "old_clock_observed": 5, "old_clock_unknown": 1, "original_unknown_execution_cost": "UNKNOWN",
        "source_commit": args.source_commit, "source_pins": PINS, "pid": os.getpid(), "python": sys.version,
        "numpy": np.__version__, "seconds": time.perf_counter() - started,
        "maxrss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}
    write(args.output / "RESULTS.json", result)
    write(args.output / "MANIFEST.json", {p.name: digest(p) for p in args.output.iterdir() if p.is_file()})
    print(json.dumps({"cost": cost, "seconds": result["seconds"], "pid": os.getpid(), "rows": rows}))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--source-commit", required=True)
    args = parser.parse_args()
    cost = {"diagnostic_linear_evaluations": 0, "target_scalar_residual_terms": 0, "target_residual_arrays": 0}
    try:
        run(args, cost)
    except BaseException as error:
        if args.output.exists():
            write(args.output / "FAILURE_COST.json", {"error": repr(error), "cost": cost,
                "new_encoder_steps": 0, "future_arrays_read": 0, "pid": os.getpid()})
        raise

