"""Query-local decoders of fixed HCSN Circuit features; no hidden updates."""

import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import platform
import resource
import sys
import time
import traceback

import numpy as np
import scipy
from scipy.linalg import lstsq

START_WALL = time.perf_counter()
START_CPU = time.process_time()
SEEDS = (65201, 65203, 65209)
FRESH_ID = (131601, 131603, 131609)
FRESH_OOD = (141601, 141603, 141609)
GRAPHS = ("no_cross", "dense", "ring16", "cut_b")
DECODERS = ("affine4", "query5", "gated8", "gated8_centered")
LAMBDAS = (0.0, 1e-12, 1e-10, 1e-8, 1e-6, 1e-4, 0.01, 1.0)
F32 = np.float32
COUNTS = {"forward_calls": 0, "forward_episodes": 0, "head_fits": 0}
HERE = Path(__file__).resolve().parent


def now():
    return datetime.now(timezone.utc).isoformat()


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def write(path, value):
    Path(path).write_text(
        json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + "\n"
    )


def guard():
    if time.perf_counter() - START_WALL > 150:
        raise TimeoutError("150-second internal deadline")


def fp32(**arrays):
    for name, array in arrays.items():
        if array.dtype != np.float32 or not np.all(np.isfinite(array)):
            raise ValueError("nonfinite or non-FP32 array: " + name)


def same(a, b, name):
    if a.dtype != b.dtype or a.shape != b.shape or a.tobytes() != b.tobytes():
        raise AssertionError("bitwise check failed: " + name)


def load_backend(root):
    source = root / "qualification/hcsn_continuation_20261205/dynamic_network"
    sys.path[:0] = [str(source), str(source / "deployment_precision")]
    from backend import Network32
    from experiment import data
    from model import initialize

    return source, Network32("hcsn"), data, initialize


def source_seal(root):
    manifest_bytes = (root.parent / "UPSTREAM_INPUTS.json").read_bytes()
    blob = hashlib.sha1(
        b"blob " + str(len(manifest_bytes)).encode() + b"\0" + manifest_bytes
    ).hexdigest()
    if blob != "2c1622fd47a905f406c5dc0ab8422bfb805ddcdb":
        raise ValueError("published upstream manifest Git identity mismatch")
    manifest = json.loads(manifest_bytes)
    if (
        manifest["commit"] != "951e6f06b6b5a0595a3714df7767426f8e71c546"
        or len(manifest["files"]) != 120
    ):
        raise ValueError("unexpected declared upstream commit or file count")
    files = {}
    for row in manifest["files"]:
        path = root / row["path"]
        actual = sha(path)
        if actual != row["sha256"]:
            raise ValueError("upstream SHA mismatch: " + row["path"])
        files["upstream/" + row["path"]] = actual
    for name in (
        "query_decoder.py",
        "PROTOCOL.md",
        "INDEPENDENT_DESIGN_REVIEW.md",
        "run_bounded.py",
    ):
        files["study/" + name] = sha(HERE / name)
    return {
        "sealed_at_utc": now(),
        "upstream_commit": manifest["commit"],
        "files": files,
    }


def check_seal(root, seal):
    for name, expected in seal["files"].items():
        prefix, relative = name.split("/", 1)
        path = (root if prefix == "upstream" else HERE) / relative
        if sha(path) != expected:
            raise ValueError("sealed source changed: " + name)


def params_for(source, seed, initialize):
    path = (
        source
        / "standardized_fp32_readout/fp32_run"
        / (str(seed) + "_hcsn_standardized_fp32.npz")
    )
    with np.load(path, allow_pickle=False) as z:
        params = {key: z[key].copy() for key in ("input", "bias", "recurrent")}
    initial = initialize(seed)
    for key, value in params.items():
        same(value, initial[key].astype(np.float32), "random initializer " + key)
    params["readout"] = np.zeros(24, dtype=np.float32)
    params["offset"] = np.zeros(1, dtype=np.float32)
    return params


def masks():
    result = {
        "no_cross": np.eye(8, dtype=np.int8),
        "dense": np.ones((8, 8), dtype=np.int8),
    }
    ring = np.eye(8, dtype=np.int8)
    for receiver in range(8):
        ring[receiver, (receiver - 1) % 8] = 1
        ring[receiver, (receiver + 1) % 8] = 1
    result["ring16"] = ring
    cut = result["dense"].copy()
    cut[:, 1] = 0
    cut[1, 1] = 1
    result["cut_b"] = cut
    return result


def forward(model, params, x, mask):
    guard()
    COUNTS["forward_calls"] += 1
    COUNTS["forward_episodes"] += len(x)
    inputs = np.zeros((8, 5), dtype=np.float32)
    inputs[0, :2] = 1
    inputs[1, 2:4] = 1
    inputs[7, 4] = 1
    effective = {key: value.copy() for key, value in params.items()}
    effective["input"] *= inputs
    effective["recurrent"] *= np.repeat(mask, 3, axis=1).astype(np.float32)
    started = time.perf_counter()
    run = model.forward(effective, x)
    fp32(state=run["final_state"], features=run["features"])
    if run["mass_error"] > 1e-4 or run["minimum_state"] < -1e-7:
        raise ArithmeticError("probability invariant failed")
    return {
        "features": run["features"][:, 21:24].copy(),
        "mass_error": run["mass_error"],
        "minimum_state": run["minimum_state"],
        "wall_seconds": time.perf_counter() - started,
    }


def normalizer(features, query, name):
    if name == "gated8_centered":
        groups = [features[query == -1], features[query == 1]]
    else:
        groups = [features]
    if any(len(group) < 4 for group in groups):
        raise ValueError("insufficient training rows for a declared branch")
    center = np.asarray(
        [g.astype(np.float64).mean(0) for g in groups], dtype=np.float32
    )
    scale = np.asarray(
        [np.maximum(g.astype(np.float64).std(0), 1e-6) for g in groups],
        dtype=np.float32,
    )
    return center, scale


def design(features, query, name, center, scale):
    if not np.all((query == -1) | (query == 1)):
        raise ValueError("local query contract requires exactly -1 or +1")
    ones = np.ones((len(query), 1), dtype=np.float32)
    q = query.reshape(-1, 1)
    if name == "gated8_centered":
        result = np.zeros((len(query), 8), dtype=np.float32)
        for group, sign in enumerate((-1, 1)):
            selected = query == sign
            z = (features[selected] - center[group]) / scale[group]
            result[selected, group * 4 : group * 4 + 3] = z
            result[selected, group * 4 + 3] = 1
        penalty = np.asarray([1, 1, 1, 0, 1, 1, 1, 0], dtype=np.float64)
    else:
        z = (features - center[0]) / scale[0]
        if name == "affine4":
            result = np.column_stack([z, ones])
            penalty = np.asarray([1, 1, 1, 0], dtype=np.float64)
        elif name == "query5":
            result = np.column_stack([z, q, ones])
            penalty = np.asarray([1, 1, 1, 0, 0], dtype=np.float64)
        elif name == "gated8":
            result = np.column_stack([z, q * z, q, ones])
            penalty = np.asarray([1, 1, 1, 1, 1, 1, 0, 0], dtype=np.float64)
        else:
            raise ValueError(name)
    fp32(design=result)
    return result, penalty


def fit_head(x, target, penalty, lam):
    COUNTS["head_fits"] += 1
    a, b = x.astype(np.float64), target
    if lam:
        a = np.vstack([a, np.diag(np.sqrt(len(target) * lam * penalty))])
        b = np.r_[b, np.zeros(x.shape[1])]
    w64, _, rank, singular = lstsq(
        a, b, cond=np.finfo(np.float64).eps, lapack_driver="gelsd"
    )
    w32 = w64.astype(np.float32)
    fp32(weights=w32)
    return w64, w32, int(rank), singular


def mse(prediction, target):
    return float(np.mean((prediction.astype(np.float64) - target) ** 2))


def information_gates(model, params, x, graphs):
    x = x[:8].copy()
    changed_b = x.copy()
    changed_b[:, :, 2] *= F32(-1)
    changed_a = x.copy()
    changed_a[:, :, 0] *= F32(-1)
    arrays = {}
    for name in ("cut_b", "no_cross"):
        original = forward(model, params, x, graphs[name])["features"]
        modified = forward(model, params, changed_b, graphs[name])["features"]
        same(original, modified, name + " B exclusion")
        arrays[name + "_base32"] = original
        arrays[name + "_negate_b32"] = modified
        if name == "no_cross":
            modified_a = forward(model, params, changed_a, graphs[name])["features"]
            same(original, modified_a, "no_cross A exclusion")
            arrays[name + "_negate_a32"] = modified_a
    return arrays


def fit_all(root, output, source, model, initialize):
    records = []
    graphs = masks()
    for seed in SEEDS:
        params = params_for(source, seed, initialize)
        with np.load(source / f"task_run/data_{seed}.npz", allow_pickle=False) as z:
            x, y = z["train_x"].astype(np.float32), z["train_y"]
            xv, yv = z["validation_x"].astype(np.float32), z["validation_y"]
        q, qv = x[:, -1, 4].copy(), xv[:, -1, 4].copy()
        if len(y) != 128 or len(yv) != 64:
            raise ValueError("development split identity mismatch")
        gates = information_gates(model, params, xv, graphs)
        np.savez_compressed(output / f"{seed}_information_gates.npz", **gates)
        for graph in GRAPHS:
            train = forward(model, params, x, graphs[graph])
            valid = forward(model, params, xv, graphs[graph])
            np.savez_compressed(
                output / f"{seed}_{graph}_features.npz",
                train32=train["features"],
                validation32=valid["features"],
                train_y64=y,
                validation_y64=yv,
                train_q32=q,
                validation_q32=qv,
            )
            for name in DECODERS:
                guard()
                center, scale = normalizer(train["features"], q, name)
                tx, penalty = design(train["features"], q, name, center, scale)
                vx, vp = design(valid["features"], qv, name, center, scale)
                same(penalty, vp, "same train/validation penalty")
                grid = [fit_head(tx, y, penalty, lam) for lam in LAMBDAS]
                predictions = np.asarray([vx @ row[1] for row in grid])
                losses = [mse(pred, yv) for pred in predictions]
                selected = int(np.argmin(losses))
                prefix = f"{seed}_{graph}_{name}"
                np.savez_compressed(
                    output / (prefix + "_candidate.npz"),
                    mask=graphs[graph],
                    center32=center,
                    scale32=scale,
                    weights32=grid[selected][1],
                    weights64=grid[selected][0],
                    selected_lambda=np.asarray(LAMBDAS[selected]),
                    selected_index=np.asarray(selected),
                    penalty=penalty,
                )
                np.savez_compressed(
                    output / (prefix + "_grid.npz"),
                    weights32=np.asarray([r[1] for r in grid]),
                    weights64=np.asarray([r[0] for r in grid]),
                    ranks=np.asarray([r[2] for r in grid]),
                    singular64=np.asarray([r[3] for r in grid]),
                    validation_prediction32=predictions,
                    validation_mse64=np.asarray(losses),
                )
                row = {
                    "seed": seed,
                    "graph": graph,
                    "decoder": name,
                    "parameters": tx.shape[1],
                    "normalizer_scalars": center.size + scale.size,
                    "selected_index": selected,
                    "selected_lambda": LAMBDAS[selected],
                    "validation_mse": losses[selected],
                    "grid_validation_mse": losses,
                    "train_mse": mse(tx @ grid[selected][1], y),
                    "train_branch_counts": [int((q == sign).sum()) for sign in (-1, 1)],
                    "validation_branch_counts": [
                        int((qv == sign).sum()) for sign in (-1, 1)
                    ],
                    "unregularized_singular_values": grid[0][3].tolist(),
                    "unregularized_rank": grid[0][2],
                    "selected_head_l2": float(
                        np.linalg.norm(grid[selected][1].astype(np.float64))
                    ),
                    "mass_error": max(train["mass_error"], valid["mass_error"]),
                    "minimum_state": min(
                        train["minimum_state"], valid["minimum_state"]
                    ),
                }
                records.append(row)
                print(
                    json.dumps(
                        {
                            k: row[k]
                            for k in ("seed", "graph", "decoder", "validation_mse")
                        }
                    ),
                    flush=True,
                )
    write(
        output / "FIT.json",
        {
            "status": "complete",
            "records": records,
            "counts": COUNTS.copy(),
            "gradient_calls": 0,
            "hidden_updates": 0,
            "fresh_data_generated": False,
        },
    )
    sealed = {p.name: sha(p) for p in sorted(output.iterdir()) if p.is_file()}
    write(output / "CANDIDATES_SEAL.json", {"sealed_at_utc": now(), "files": sealed})


def stats(values):
    mean = float(np.mean(values))
    se = float(np.std(values, ddof=1) / np.sqrt(len(values)))
    return {
        "mean": mean,
        "standard_error": se,
        "descriptive_normal_95_interval": [mean - 1.96 * se, mean + 1.96 * se],
    }


def evaluate(root, fit, output, source, model, data, initialize):
    sealed = json.loads((fit / "CANDIDATES_SEAL.json").read_text())
    for name, expected in sealed["files"].items():
        if sha(fit / name) != expected:
            raise ValueError("candidate identity changed: " + name)
    write(
        output / "FRESH_DATA_ACCESS_STARTED.json",
        {
            "started_at_utc": now(),
            "candidate_seal_sha256": sha(fit / "CANDIDATES_SEAL.json"),
            "id_seeds": FRESH_ID,
            "ood_seeds": FRESH_OOD,
            "episodes_per_split": 1024,
        },
    )
    records, paired = [], []
    graphs = masks()
    for index, seed in enumerate(SEEDS):
        params = params_for(source, seed, initialize)
        for distribution, seeds, amplitude in (
            ("id", FRESH_ID, 1.0),
            ("ood", FRESH_OOD, 1.5),
        ):
            x, y = data(seeds[index], 1024)
            x[:, :, [0, 2]] *= amplitude
            y *= amplitude
            x = x.astype(np.float32)
            q = x[:, -1, 4].copy()
            np.savez_compressed(
                output / f"{seed}_{distribution}_data.npz", x32=x, y64=y, q32=q
            )
            for graph in GRAPHS:
                run = forward(model, params, x, graphs[graph])
                errors = {}
                for name in DECODERS:
                    guard()
                    with np.load(
                        fit / f"{seed}_{graph}_{name}_candidate.npz", allow_pickle=False
                    ) as z:
                        candidate = {k: z[k].copy() for k in z.files}
                    same(graphs[graph], candidate["mask"], "frozen graph")
                    dx, penalty = design(
                        run["features"],
                        q,
                        name,
                        candidate["center32"],
                        candidate["scale32"],
                    )
                    same(penalty, candidate["penalty"], "frozen penalty")
                    prediction = dx @ candidate["weights32"]
                    fp32(prediction=prediction)
                    error = (prediction.astype(np.float64) - y) ** 2
                    # A diagnostic only: same frozen FP32 design, precast FP64 weights.
                    pred64 = dx.astype(np.float64) @ candidate["weights64"]
                    errors[name] = error
                    artifact = f"{seed}_{distribution}_{graph}_{name}.npz"
                    np.savez_compressed(
                        output / artifact,
                        prediction32=prediction,
                        prediction64_diagnostic=pred64,
                        y64=y,
                        q32=q,
                        sink32=run["features"],
                        squared_error64=error,
                    )
                    row = {
                        "seed": seed,
                        "distribution": distribution,
                        "graph": graph,
                        "decoder": name,
                        "episodes": len(y),
                        "mse": float(error.mean()),
                        "mse_summary": stats(error),
                        "query_minus_mse": float(error[q < 0].mean()),
                        "query_plus_mse": float(error[q > 0].mean()),
                        "precast64_diagnostic_mse": mse(pred64, y),
                        "zero_predictor_mse": float(np.mean(y**2)),
                        "mass_error": run["mass_error"],
                        "minimum_state": run["minimum_state"],
                        "artifact": artifact,
                        "sha256": sha(output / artifact),
                    }
                    if graph in ("cut_b", "no_cross"):
                        row["population_bayes_lower_bound"] = amplitude**2 * (
                            1 / 6 if graph == "cut_b" else 1 / 3
                        )
                        row["finite_sample_gate_asserted"] = False
                    records.append(row)
                    print(
                        json.dumps(
                            {
                                k: row[k]
                                for k in (
                                    "seed",
                                    "distribution",
                                    "graph",
                                    "decoder",
                                    "mse",
                                )
                            }
                        ),
                        flush=True,
                    )
                for name in DECODERS[1:]:
                    paired.append(
                        {
                            "seed": seed,
                            "distribution": distribution,
                            "graph": graph,
                            "difference": name + "_minus_affine4",
                            **stats(errors[name] - errors["affine4"]),
                        }
                    )
    if COUNTS["head_fits"]:
        raise AssertionError("fresh evaluation performed a fit")
    write(
        output / "EVALUATION.json",
        {
            "status": "complete",
            "records": records,
            "paired_differences": paired,
            "counts": COUNTS.copy(),
            "fit_calls": 0,
        },
    )


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=("fit", "evaluate"))
    parser.add_argument("--input-root", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--fit-dir", type=Path)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    resource.setrlimit(resource.RLIMIT_CPU, (180, 180))
    runtime = {
        "started_at_utc": now(),
        "python": sys.version,
        "numpy": np.__version__,
        "scipy": scipy.__version__,
        "platform": platform.platform(),
        "machine": platform.machine(),
        "mode": args.mode,
        "gradient_calls": 0,
        "thread_environment": {
            k: os.environ.get(k)
            for k in (
                "OPENBLAS_NUM_THREADS",
                "OMP_NUM_THREADS",
                "MKL_NUM_THREADS",
                "NUMEXPR_NUM_THREADS",
            )
        },
    }
    try:
        if any(v != "1" for v in runtime["thread_environment"].values()):
            raise ValueError("single numerical thread environment required")
        if args.mode == "fit":
            seal = source_seal(args.input_root)
            write(args.output / "SOURCE_SEAL.json", seal)
        else:
            if args.fit_dir is None:
                raise ValueError("sealed fit directory required")
            seal = json.loads((args.fit_dir / "SOURCE_SEAL.json").read_text())
            check_seal(args.input_root, seal)
        source, model, data, initialize = load_backend(args.input_root)
        # Trigger both numerical libraries, then observe actual Linux threads.
        _ = np.ones((32, 32)) @ np.ones((32, 32))
        _ = lstsq(np.eye(4), np.ones(4), lapack_driver="gelsd")
        runtime["observed_linux_threads_after_numeric_initialization"] = len(
            list(Path("/proc/self/task").iterdir())
        )
        if runtime["observed_linux_threads_after_numeric_initialization"] != 1:
            raise ValueError("more than one OS thread after numerical initialization")
        if args.mode == "fit":
            fit_all(args.input_root, args.output, source, model, initialize)
        else:
            evaluate(
                args.input_root,
                args.fit_dir,
                args.output,
                source,
                model,
                data,
                initialize,
            )
        check_seal(args.input_root, seal)
        runtime["status"] = "complete"
    except BaseException as error:
        runtime.update(
            status="failed", error=repr(error), traceback=traceback.format_exc()
        )
        write(args.output / "FAILURE.json", runtime)
        raise
    finally:
        runtime.update(
            wall_seconds_after_imports=time.perf_counter() - START_WALL,
            cpu_seconds_after_imports=time.process_time() - START_CPU,
            peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
            counts=COUNTS.copy(),
        )
        write(args.output / "EXECUTION_RECEIPT.json", runtime)


if __name__ == "__main__":
    main()
