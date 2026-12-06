"""Reproduce source features, freeze seven learner arms, then evaluate new rows."""

import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import platform
import sys
import time

import numpy as np
import scipy
from scipy.optimize import minimize
from scipy.linalg.lapack import get_lapack_funcs

from square_root_stats import SquareRootStats, coordinate_id


HERE = Path(__file__).resolve().parent
PREFIX = Path("qualification/hcsn_continuation_20261205/dynamic_network")
SOURCE_COMMIT = "951e6f06b6b5a0595a3714df7767426f8e71c546"
ARMS = ("hcsn", "generic_rewards", "generic_force", "tanh_state_matched")
SEEDS = (65201, 65203, 65209)
FRESH = (87601, 87603, 87609)
LAMBDAS = (0.0, 1e-12, 1e-10, 1e-8, 1e-6, 1e-4, 1e-2, 1.0)
METHODS = (
    "svd64",
    "gram32",
    "gram64",
    "qr32",
    "qr64",
    "local_head_average",
    "lbfgs_head",
)
RCUT = np.finfo(np.float64).eps * 153


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write(path, value):
    path.write_text(json.dumps(value, indent=2, allow_nan=False) + "\n")


def now():
    return datetime.now(timezone.utc).isoformat()


def identity(arrays):
    h = hashlib.sha256(b"hepta.numeric-arrays.v1\0")
    for name, value in sorted(arrays.items()):
        a = np.ascontiguousarray(value)
        header = json.dumps(
            [name, a.dtype.str, list(a.shape)], separators=(",", ":")
        ).encode()
        h.update(len(header).to_bytes(8, "little"))
        h.update(header)
        h.update(a.tobytes())
    return h.hexdigest()


def setup(root):
    for name in (
        "OPENBLAS_NUM_THREADS",
        "OMP_NUM_THREADS",
        "MKL_NUM_THREADS",
        "NUMEXPR_NUM_THREADS",
    ):
        if os.environ.get(name) != "1":
            raise RuntimeError("all declared numeric thread limits must equal one")
    fetch = json.loads((root / "FETCH_RECEIPT.json").read_text())
    if fetch["commit"] != SOURCE_COMMIT:
        raise ValueError("wrong source commit")
    for entry in fetch["files"]:
        if digest(root / entry["path"]) != entry["sha256"]:
            raise ValueError("downloaded input changed: " + entry["path"])
    base = root / PREFIX
    source = json.loads(
        (base / "standardized_fp32_readout/fp32_run/SOURCE_SEAL.json").read_text()
    )
    for name, sha in source["sha256"].items():
        if digest(root / name) != sha:
            raise ValueError("original source seal mismatch: " + name)
    sys.path.insert(0, str(base))
    sys.path.insert(0, str(base / "deployment_precision"))
    from backend import Network32
    from experiment import data

    return base, Network32, data


def mse(z, w, y):
    prediction = z @ w[:-1] + w[-1]
    if prediction.dtype != np.float32:
        raise TypeError("prediction left FP32")
    if not np.isfinite(prediction).all():
        raise ArithmeticError("nonfinite prediction")
    return float(np.mean((prediction.astype(np.float64) - y) ** 2))


def build_statistics(x, y, coord, ids, groups):
    stats, timings, numeric_payload, packed_payload = {}, {}, {}, {}
    for name, dtype in (("gram32", np.float32), ("gram64", np.float64)):
        start = time.perf_counter()
        local = [
            (
                x[g].astype(dtype).T @ x[g].astype(dtype),
                x[g].astype(dtype).T @ y[g].astype(dtype),
            )
            for g in groups
        ]
        stats[name] = (
            sum((a for a, _ in local), np.zeros_like(local[0][0])),
            sum((b for _, b in local), np.zeros_like(local[0][1])),
        )
        timings[name] = time.perf_counter() - start
        numeric_payload[name] = sum(a.nbytes + b.nbytes for a, b in local)
        d = x.shape[1]
        packed_payload[name] = (
            len(groups) * (d * (d + 1) // 2 + d) * np.dtype(dtype).itemsize
        )
    for name, dtype in (("qr32", np.float32), ("qr64", np.float64)):
        start = time.perf_counter()
        local = [
            SquareRootStats.from_rows(x[g], y[g], coord, [ids[i] for i in g], dtype)
            for g in groups
        ]
        merged = local[0]
        for item in local[1:]:
            merged = merged.merge(item)
        stats[name] = merged
        timings[name] = time.perf_counter() - start
        numeric_payload[name] = sum(item.factor.nbytes for item in local)
        packed_payload[name] = sum(
            (
                item.factor.shape[0] * item.factor.shape[1]
                - item.factor.shape[0] * (item.factor.shape[0] - 1) // 2
            )
            * item.factor.dtype.itemsize
            for item in local
        )
    return stats, timings, numeric_payload, packed_payload


def solve(method, x, y, lam, stats, groups):
    d, n = x.shape[1], len(x)
    penalty = np.diag(np.r_[np.ones(d - 1), 0.0])
    info = {}
    if method == "svd64":
        w, _, rank, _ = np.linalg.lstsq(
            np.vstack((x, np.sqrt(n * lam) * penalty)),
            np.r_[y, np.zeros(d)],
            rcond=RCUT,
        )
        info["rank"] = int(rank)
    elif method.startswith("gram"):
        gram, rhs = stats[method]
        matrix = gram + (n * lam * penalty).astype(gram.dtype)
        gesv = get_lapack_funcs("gesv", (matrix, rhs))
        expected = "s" if gram.dtype == np.float32 else "d"
        if gesv.typecode != expected:
            raise TypeError("LAPACK solve silently changed arithmetic")
        _, _, w, status = gesv(matrix, rhs, overwrite_a=False, overwrite_b=False)
        if status != 0:
            raise np.linalg.LinAlgError(f"LAPACK solve failed with info={status}")
        info["lapack_typecode"] = gesv.typecode
    elif method.startswith("qr"):
        w, rank, _ = stats[method].solve(lam, RCUT)
        info["rank"] = rank
    elif method == "local_head_average":
        local = [
            np.linalg.lstsq(
                np.vstack((x[g], np.sqrt(len(g) * lam) * penalty)),
                np.r_[y[g], np.zeros(d)],
                rcond=RCUT,
            )[0]
            for g in groups
        ]
        w = np.mean(local, axis=0)
    elif method == "lbfgs_head":

        def objective(w):
            residual = x @ w - y
            value = float(residual @ residual / n + lam * (w[:-1] @ w[:-1]))
            gradient = 2 * (x.T @ residual / n + lam * penalty @ w)
            return value, gradient

        result = minimize(
            objective,
            np.zeros(d),
            jac=True,
            method="L-BFGS-B",
            options={
                "maxiter": 1000,
                "ftol": 1e-14,
                "gtol": 1e-10,
                "maxcor": 25,
                "maxls": 30,
            },
        )
        w = result.x
        info.update(
            success=bool(result.success),
            message=str(result.message),
            nit=int(result.nit),
            nfev=int(result.nfev),
            gradient_inf=float(np.max(abs(result.jac))),
        )
    else:
        raise ValueError("unknown method")
    w = np.asarray(w, dtype=np.float64)
    if not np.isfinite(w).all():
        raise ArithmeticError("nonfinite weights")
    info["training_objective64"] = float(
        np.mean((x @ w - y) ** 2) + lam * np.sum(w[:-1] ** 2)
    )
    return w, info


def fit(root, output):
    start, cpu_start = time.perf_counter(), time.process_time()
    base, Network32, _ = setup(root)
    verification_seconds = time.perf_counter() - start
    output.mkdir(parents=True, exist_ok=False)
    original = base / "standardized_fp32_readout/fp32_run"
    rows, seals = [], {}
    for seed in SEEDS:
        with np.load(base / f"task_run/data_{seed}.npz", allow_pickle=False) as saved:
            xt, y, xv, yv = [
                saved[k] for k in ("train_x", "train_y", "validation_x", "validation_y")
            ]
        groups = np.array_split(np.argsort(y, kind="stable"), 4)
        ids = [
            hashlib.sha256(f"{SOURCE_COMMIT}:{seed}:train:{i}".encode()).hexdigest()
            for i in range(len(y))
        ]
        for arm in ARMS:
            with np.load(
                original / f"{seed}_{arm}_standardized_fp32.npz", allow_pickle=False
            ) as saved:
                parameters = {
                    k: saved[k].copy() for k in ("input", "bias", "recurrent")
                }
                center, scale = saved["center32"], saved["scale32"]
            parameters.update(
                readout=np.zeros(24, dtype=np.float32),
                offset=np.zeros(1, dtype=np.float32),
            )
            encoder = hashlib.sha256(
                json.dumps(
                    {
                        "source_commit": SOURCE_COMMIT,
                        "arm": arm,
                        "feature_schema": "network32-final-state-features24-intercept-last-v1",
                        "backend_sha256": digest(
                            base / "deployment_precision/backend.py"
                        ),
                        "model_sha256": digest(base / "model.py"),
                        "source_seal_sha256": digest(original / "SOURCE_SEAL.json"),
                        "parameter_identity": identity(parameters),
                    },
                    sort_keys=True,
                    separators=(",", ":"),
                ).encode()
            ).hexdigest()
            coord = coordinate_id(
                encoder,
                identity({"center": center, "scale": scale}),
                hashlib.sha256(b"hcsn-query-a-or-b-scalar-v1").hexdigest(),
            )
            t = time.perf_counter()
            network = Network32(arm)
            train = network.forward(parameters, xt.astype(np.float32))
            valid = network.forward(parameters, xv.astype(np.float32))
            feature_seconds = time.perf_counter() - t
            for result in (train, valid):
                if not np.isfinite(result["features"]).all() or (
                    arm != "tanh_state_matched"
                    and (result["mass_error"] > 1e-4 or result["minimum_state"] < -1e-7)
                ):
                    raise ArithmeticError("source hidden recurrence failed")
            with np.load(
                original / f"{seed}_{arm}_fit_arrays.npz", allow_pickle=False
            ) as saved:
                if not (
                    np.array_equal(train["features"], saved["raw_train_features32"])
                    and np.array_equal(
                        valid["features"], saved["raw_validation_features32"]
                    )
                ):
                    raise ValueError("original feature replay was not bitwise equal")
            t = time.perf_counter()
            ft = train["features"].astype(np.float64)
            calculated_center = ft.mean(0).astype(np.float32)
            sd = ft.std(0)
            calculated_scale = np.where(sd == 0, 1.0, sd).astype(np.float32)
            if not (
                np.array_equal(center, calculated_center)
                and np.array_equal(scale, calculated_scale)
            ):
                raise ValueError("normalizer is not the original train-only statistics")
            z, zv = (
                (train["features"] - center) / scale,
                (valid["features"] - center) / scale,
            )
            x = np.column_stack((z.astype(np.float64), np.ones(len(y))))
            normalizer_seconds = time.perf_counter() - t
            stats, build_times, payload, packed = build_statistics(
                x, y, coord, ids, groups
            )
            grids, candidates, all_weights = {}, {}, {}
            references = [
                solve("svd64", x, y, lam, stats, groups)[0] for lam in LAMBDAS
            ]
            for method in METHODS:
                grid, best = [], None
                for index, lam in enumerate(LAMBDAS):
                    t = time.perf_counter()
                    record = {"lambda": lam, "eligible": False}
                    try:
                        w, details = solve(method, x, y, lam, stats, groups)
                        solve_seconds = time.perf_counter() - t
                        with np.errstate(over="raise", invalid="raise"):
                            w32 = w.astype(np.float32)
                        t = time.perf_counter()
                        loss = mse(zv, w32, yv)
                        val_seconds = time.perf_counter() - t
                        record.update(
                            details,
                            eligible=True,
                            solve_seconds=solve_seconds,
                            validation_seconds=val_seconds,
                            validation_mse32=loss,
                            training_mse32=mse(z, w32, y),
                            weight_max_error_vs_svd64=float(
                                np.max(abs(w - references[index]))
                            ),
                            train_prediction_rmse_vs_svd64=float(
                                np.sqrt(np.mean((x @ (w - references[index])) ** 2))
                            ),
                        )
                        all_weights[f"{method}_{index}"] = w32
                        all_weights[f"{method}_{index}_precast64"] = w
                        if best is None or loss < best["validation_mse32"]:
                            best = {
                                "index": index,
                                "lambda": lam,
                                "validation_mse32": loss,
                                "weights32": w32.tolist(),
                            }
                    except (
                        np.linalg.LinAlgError,
                        ArithmeticError,
                        FloatingPointError,
                    ) as error:
                        record.update(
                            error=str(error), solve_seconds=time.perf_counter() - t
                        )
                    grid.append(record)
                grids[method], candidates[method] = grid, best
                if best is None:
                    raise ArithmeticError("all candidates failed for " + method)
            filename = f"{seed}_{arm}_candidates.npz"
            t = time.perf_counter()
            np.savez_compressed(
                output / filename,
                **parameters,
                center32=center,
                scale32=scale,
                **all_weights,
            )
            serialization_seconds = time.perf_counter() - t
            seals[filename] = digest(output / filename)
            row = {
                "seed": seed,
                "arm": arm,
                "coordinates": coord,
                "feature_replay_bitwise_equal": True,
                "normalizer_train_only_bitwise_equal": True,
                "feature_seconds_shared": feature_seconds,
                "normalizer_seconds_shared": normalizer_seconds,
                "statistics_seconds": build_times,
                "dense_numeric_payload_bytes": payload,
                "provenance_digest_bytes": len(ids) * 32,
                "packed_numeric_payload_bytes": packed,
                "condition_number64": float(np.linalg.cond(x)),
                "grids": grids,
                "candidates": candidates,
                "candidate_file": filename,
                "serialization_seconds": serialization_seconds,
                "fp32_state_mass_error": max(train["mass_error"], valid["mass_error"]),
            }
            rows.append(row)
            print(
                json.dumps(
                    {
                        "fit": [seed, arm],
                        "validation": {
                            m: candidates[m]["validation_mse32"] for m in METHODS
                        },
                    }
                ),
                flush=True,
            )
    report = {
        "rows": rows,
        "source_commit": SOURCE_COMMIT,
        "source_verification_seconds": verification_seconds,
        "wall_seconds_after_imports": time.perf_counter() - start,
        "cpu_seconds_after_imports": time.process_time() - cpu_start,
        "python": platform.python_version(),
        "numpy": np.__version__,
        "scipy": scipy.__version__,
        "fresh_data_generated": False,
        "protocol_revision": "explicit-lapack-v2",
        "qr32_local_and_merge": "sgeqrf",
        "qr64_local_and_merge": "dgeqrf",
        "gram32_solve": "sgesv",
        "gram64_solve": "dgesv",
        "qr_final_solve": "FP64 augmented SVD",
    }
    write(output / "FIT.json", report)
    write(
        output / "CANDIDATES_SEAL.json",
        {
            "sealed_at_utc": now(),
            "candidates": seals,
            "fit_sha256": digest(output / "FIT.json"),
            "input_receipt_sha256": digest(root / "FETCH_RECEIPT.json"),
            "source_files": {
                name: digest(HERE / name)
                for name in ("run.py", "square_root_stats.py", "PROTOCOL.md")
            },
            "fresh_seeds": list(FRESH),
            "fresh_ood_offset": 10000,
            "episodes": 512,
        },
    )


def evaluate(root, output):
    if (output / "FRESH_DATA_ACCESS_STARTED.json").exists() or (
        output / "EVALUATION.json"
    ).exists():
        raise ValueError(
            "evaluation already started; preserve its evidence instead of overwriting"
        )
    start, cpu_start = time.perf_counter(), time.process_time()
    _, Network32, data = setup(root)
    seal = json.loads((output / "CANDIDATES_SEAL.json").read_text())
    for name, sha in seal["source_files"].items():
        if digest(HERE / name) != sha:
            raise ValueError("experiment source changed after freeze")
    if (
        digest(output / "FIT.json") != seal["fit_sha256"]
        or digest(root / "FETCH_RECEIPT.json") != seal["input_receipt_sha256"]
    ):
        raise ValueError("fit/input identity changed")
    for name, sha in seal["candidates"].items():
        if digest(output / name) != sha:
            raise ValueError("candidate changed after freeze")
    fit_report = json.loads((output / "FIT.json").read_text())
    write(
        output / "FRESH_DATA_ACCESS_STARTED.json",
        {
            "started_at_utc": now(),
            "candidates_seal_sha256": digest(output / "CANDIDATES_SEAL.json"),
        },
    )
    rows, data_seals = [], {}
    for seed, data_seed in zip(SEEDS, FRESH, strict=True):
        for population in ("id", "ood"):
            actual_seed = data_seed + (10000 if population == "ood" else 0)
            x, y = data(actual_seed, 512)
            if population == "ood":
                x[:, :, 0] *= 1.5
                x[:, :, 2] *= 1.5
                y *= 1.5
            data_file = f"fresh_{population}_{actual_seed}.npz"
            np.savez_compressed(output / data_file, x=x, y=y)
            data_seals[data_file] = digest(output / data_file)
            for arm in ARMS:
                fit_row = next(
                    r
                    for r in fit_report["rows"]
                    if r["seed"] == seed and r["arm"] == arm
                )
                with np.load(
                    output / fit_row["candidate_file"], allow_pickle=False
                ) as saved:
                    params = {
                        k: saved[k]
                        for k in ("input", "bias", "recurrent", "readout", "offset")
                    }
                    t = time.perf_counter()
                    result = Network32(arm).forward(params, x.astype(np.float32))
                    z = (result["features"] - saved["center32"]) / saved["scale32"]
                    forward_seconds = time.perf_counter() - t
                    if not np.isfinite(z).all() or (
                        arm != "tanh_state_matched"
                        and (
                            result["mass_error"] > 1e-4
                            or result["minimum_state"] < -1e-7
                        )
                    ):
                        raise ArithmeticError("new-data hidden recurrence failed")
                    scores, scores_fixed_lambda = {}, {}
                    fixed_index = fit_row["candidates"]["svd64"]["index"]
                    for method in METHODS:
                        index = fit_row["candidates"][method]["index"]
                        w = saved[f"{method}_{index}"]
                        scores[method] = mse(z, w, y)
                        key = f"{method}_{fixed_index}"
                        scores_fixed_lambda[method] = (
                            mse(z, saved[key], y) if key in saved.files else None
                        )
                    feature_file = f"{seed}_{arm}_{population}_features.npz"
                    np.savez_compressed(output / feature_file, normalized_features32=z)
                    data_seals[feature_file] = digest(output / feature_file)
                rows.append(
                    {
                        "seed": seed,
                        "arm": arm,
                        "population": population,
                        "episodes": len(y),
                        "forward_seconds_shared": forward_seconds,
                        "mse": scores,
                        "mse_at_svd_selected_lambda": scores_fixed_lambda,
                        "mass_error": result["mass_error"],
                        "minimum_state": result["minimum_state"],
                    }
                )
                print(
                    json.dumps({"evaluate": [seed, arm, population], "mse": scores}),
                    flush=True,
                )
    write(
        output / "EVALUATION.json",
        {
            "rows": rows,
            "data_artifacts": data_seals,
            "candidate_seal_sha256": digest(output / "CANDIDATES_SEAL.json"),
            "wall_seconds_after_imports": time.perf_counter() - start,
            "cpu_seconds_after_imports": time.process_time() - cpu_start,
            "completed_at_utc": now(),
        },
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("phase", choices=("fit", "evaluate"))
    parser.add_argument("--inputs", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    (fit if args.phase == "fit" else evaluate)(
        args.inputs.resolve(), args.output.resolve()
    )
