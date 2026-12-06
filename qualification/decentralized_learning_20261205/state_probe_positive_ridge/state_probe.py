"""Positive-ridge revision of the local-state probe; V1 failure remains frozen."""

import argparse
from datetime import datetime, timezone
import hashlib
import importlib.util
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

HERE = Path(__file__).resolve().parent
QUERY_SHA = "94686d588feb9f282f5f1501d890bd3e5aae4bc75a5425722f73ce94cf8ea565"
SOLVER_SHA = "a4a277f0e6127577e33826d90eb3c646beee4b4d708f7ffd6920d969bfaa9010"
GRAPH_SEAL_SHA = "fe806a1de1001d210ebc5fa29f50e71a5c21f1e979c57414a18c27988e3a6a46"
SEEDS = (65201, 65203, 65209)
ID_SEEDS = (171601, 171603, 171609)
OOD_SEEDS = (181601, 181603, 181609)
GRAPHS = ("no_cross", "dense", "two_direct2", "adaptive_swap16")
REPRESENTATIONS = ("summary3", "state3", "summary_expand28", "state28")
LAMBDAS = (1e-12, 1e-10, 1e-8, 1e-6, 1e-4, 0.01, 1.0)
BASE = SOLVER = None
CURRENT = {}
START = time.perf_counter()
CPU_START = time.process_time()


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def write(path, value):
    Path(path).write_text(json.dumps(value, indent=2, allow_nan=False) + "\n")


def now():
    return datetime.now(timezone.utc).isoformat()


def deadline():
    if time.perf_counter() - START > 150:
        raise TimeoutError("150-second internal deadline")


def load_module(path, expected, name):
    if sha(path) != expected:
        raise ValueError("dependency script changed: " + str(path))
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def check_graph_fit(directory):
    path = directory / "CANDIDATES_SEAL.json"
    if sha(path) != GRAPH_SEAL_SHA:
        raise ValueError("wrong previously published graph selection")
    sealed = json.loads(path.read_text())
    for name, digest in sealed["files"].items():
        if sha(directory / name) != digest:
            raise ValueError("graph artifact changed: " + name)
    return sealed["files"]


def source_seal(args):
    return {
        "sealed_at_utc": now(),
        "base": BASE.source_seal(args.input_root),
        "solver_sha256": sha(args.solver_study / "adaptive.py"),
        "graph_seal_sha256": GRAPH_SEAL_SHA,
        "graph_fit_files": check_graph_fit(args.graph_fit),
        "local": {
            name: sha(HERE / name)
            for name in (
                "state_probe.py",
                "run_bounded.py",
                "PROTOCOL.md",
                "INDEPENDENT_DESIGN_REVIEW.md",
            )
        },
    }


def verify_sources(args, seal):
    BASE.check_seal(args.input_root, seal["base"])
    if sha(args.solver_study / "adaptive.py") != seal["solver_sha256"]:
        raise ValueError("solver changed")
    if check_graph_fit(args.graph_fit) != seal["graph_fit_files"]:
        raise ValueError("graph dependency changed")
    for name, digest in seal["local"].items():
        if sha(HERE / name) != digest:
            raise ValueError("study source changed: " + name)


def forward(model, params, x, mask):
    deadline()
    BASE.COUNTS["forward_calls"] += 1
    BASE.COUNTS["forward_episodes"] += len(x)
    ownership = np.zeros((8, 5), dtype=np.float32)
    ownership[0, :2] = ownership[1, 2:4] = 1
    ownership[7, 4] = 1
    effective = {key: value.copy() for key, value in params.items()}
    effective["input"] *= ownership
    effective["recurrent"] *= np.repeat(mask, 3, axis=1).astype(np.float32)
    started = time.perf_counter()
    run = model.forward(effective, x)
    BASE.fp32(state=run["final_state"], features=run["features"])
    if run["mass_error"] > 1e-4 or run["minimum_state"] < -1e-7:
        raise ArithmeticError("probability invariant failed")
    state = run["final_state"][:, 7].copy()
    if state.shape != (len(x), 28):
        raise ValueError("unexpected local state layout")
    return {
        "state32": state,
        "summary32": run["features"][:, 21:24].copy(),
        "mass_error": run["mass_error"],
        "minimum_state": run["minimum_state"],
        "wall_seconds": time.perf_counter() - started,
    }


def gates(model, params, x):
    x = x[:8].copy()
    a, b = x.copy(), x.copy()
    a[:, :, 0] *= -1
    b[:, :, 2] *= -1
    masks = BASE.masks()
    no = forward(model, params, x, masks["no_cross"])
    no_a = forward(model, params, a, masks["no_cross"])
    no_b = forward(model, params, b, masks["no_cross"])
    cut = forward(model, params, x, masks["cut_b"])
    cut_b = forward(model, params, b, masks["cut_b"])
    BASE.same(no["state32"], no_a["state32"], "full state no-cross A isolation")
    BASE.same(no["state32"], no_b["state32"], "full state no-cross B isolation")
    BASE.same(cut["state32"], cut_b["state32"], "full state B cut isolation")
    return {
        "no_cross": no["state32"],
        "no_cross_a_changed": no_a["state32"],
        "no_cross_b_changed": no_b["state32"],
        "cut_b": cut["state32"],
        "cut_b_changed": cut_b["state32"],
    }


def ordered_projection(values, matrix):
    result = np.zeros((len(values), matrix.shape[1]), dtype=np.float32)
    for index in range(matrix.shape[0]):
        result += values[:, index, None] * matrix[index]
    BASE.fp32(projection=result)
    return result


def make_map(seed, name, train):
    result = {
        "projection32": np.empty((0, 0), dtype=np.float32),
        "projection_bias32": np.empty(0, dtype=np.float32),
        "input_center32": np.empty(0, dtype=np.float32),
        "input_scale32": np.empty(0, dtype=np.float32),
    }
    if name == "state3":
        rng = np.random.default_rng(seed + 904000)
        q, _ = np.linalg.qr(rng.normal(size=(28, 3)), mode="reduced")
        result["projection32"] = q.astype(np.float32)
    elif name == "summary_expand28":
        rng = np.random.default_rng(seed + 905000)
        result["projection32"] = rng.normal(0, 1 / np.sqrt(3), (3, 28)).astype(
            np.float32
        )
        result["projection_bias32"] = rng.uniform(-1, 1, 28).astype(np.float32)
        values = train["summary32"].astype(np.float64)
        result["input_center32"] = values.mean(0).astype(np.float32)
        result["input_scale32"] = np.maximum(values.std(0), 1e-6).astype(np.float32)
    return result


def represent(run, name, mapping):
    if name == "summary3":
        result = run["summary32"].copy()
    elif name == "state28":
        result = run["state32"].copy()
    elif name == "state3":
        result = ordered_projection(run["state32"], mapping["projection32"])
    elif name == "summary_expand28":
        z = (run["summary32"] - mapping["input_center32"]) / mapping["input_scale32"]
        result = np.tanh(
            ordered_projection(z, mapping["projection32"])
            + mapping["projection_bias32"]
        )
    else:
        raise ValueError("unknown representation")
    BASE.fp32(features=result)
    if not np.all(np.isfinite(result)):
        raise ArithmeticError("nonfinite representation")
    return result


def normalizer(features, query):
    groups = [features[query == sign].astype(np.float64) for sign in (-1, 1)]
    if any(len(group) < 4 for group in groups):
        raise ValueError("insufficient branch training samples")
    center = np.asarray([g.mean(0) for g in groups], dtype=np.float32)
    scale = np.asarray([np.maximum(g.std(0), 1e-6) for g in groups], dtype=np.float32)
    return center, scale


def design(features, query, center, scale):
    if not np.all((query == -1) | (query == 1)):
        raise ValueError("query must be -1 or +1")
    width = features.shape[1]
    result = np.zeros((len(query), 2 * (width + 1)), dtype=np.float32)
    for branch, sign in enumerate((-1, 1)):
        selected = query == sign
        start = branch * (width + 1)
        result[selected, start : start + width] = (
            features[selected] - center[branch]
        ) / scale[branch]
        result[selected, start + width] = 1
    penalty = np.tile(np.r_[np.ones(width), 0.0], 2)
    BASE.fp32(design=result)
    return result, penalty


def grid_arrays(grid):
    return {
        "grid_" + key: np.asarray([row[key] for row in grid])
        for key in (
            "weights32",
            "weights64",
            "rank",
            "singular64",
            "relative_cutoff",
            "stationarity",
            "train_mse",
        )
    }


def fit_all(args, source, model, initialize):
    output = args.output
    records = []
    for seed in SEEDS:
        params = BASE.params_for(source, seed, initialize)
        with np.load(source / f"task_run/data_{seed}.npz", allow_pickle=False) as z:
            x, y = z["train_x"].astype(np.float32), z["train_y"]
            xv, yv = z["validation_x"].astype(np.float32), z["validation_y"]
        if len(y) != 128 or len(yv) != 64:
            raise ValueError("unexpected train or validation rows")
        q, qv = x[:, -1, 4].copy(), xv[:, -1, 4].copy()
        np.savez_compressed(output / f"{seed}_gates.npz", **gates(model, params, xv))
        for graph in GRAPHS:
            with np.load(
                args.graph_fit / f"{seed}_{graph}_candidate.npz", allow_pickle=False
            ) as z:
                mask = z["mask"].copy()
            train, valid = (
                forward(model, params, x, mask),
                forward(model, params, xv, mask),
            )
            np.savez_compressed(
                output / f"{seed}_{graph}_states.npz",
                mask=mask,
                train_state32=train["state32"],
                validation_state32=valid["state32"],
                train_summary32=train["summary32"],
                validation_summary32=valid["summary32"],
                train_q32=q,
                validation_q32=qv,
                train_y64=y,
                validation_y64=yv,
            )
            for name in REPRESENTATIONS:
                deadline()
                CURRENT.clear()
                CURRENT.update(seed=seed, graph=graph, representation=name)
                SOLVER.CURRENT = CURRENT
                mapping = make_map(seed, name, train)
                features = represent(train, name, mapping)
                validation_features = represent(valid, name, mapping)
                center, scale = normalizer(features, q)
                d, penalty = design(features, q, center, scale)
                dv, _ = design(validation_features, qv, center, scale)
                grid = []
                try:
                    for index, lam in enumerate(LAMBDAS):
                        CURRENT.update(lambda_index=index, lambda_value=lam)
                        grid.append(SOLVER.solve_head(d, y, penalty, lam))
                except BaseException as error:
                    with SOLVER.preserve_primary(error, "state probe partial grid"):
                        np.savez_compressed(
                            output / f"{seed}_{graph}_{name}_partial_grid.npz",
                            train_design32=d,
                            validation_design32=dv,
                            train_y64=y,
                            validation_y64=yv,
                            penalty=penalty,
                            center32=center,
                            scale32=scale,
                            **mapping,
                            **grid_arrays(grid),
                        )
                    raise
                prediction = np.asarray([dv @ h["weights32"] for h in grid])
                BASE.fp32(predictions=prediction)
                losses = [BASE.mse(p, yv) for p in prediction]
                selected = int(np.argmin(losses))
                prefix = f"{seed}_{graph}_{name}"
                np.savez_compressed(
                    output / (prefix + "_candidate.npz"),
                    mask=mask,
                    center32=center,
                    scale32=scale,
                    penalty=penalty,
                    weights32=grid[selected]["weights32"],
                    weights64=grid[selected]["weights64"],
                    selected_index=np.asarray(selected),
                    **mapping,
                )
                np.savez_compressed(
                    output / (prefix + "_grid.npz"),
                    **grid_arrays(grid),
                    validation_prediction32=prediction,
                    validation_mse64=np.asarray(losses),
                )
                row = {
                    "seed": seed,
                    "graph": graph,
                    "representation": name,
                    "feature_width": features.shape[1],
                    "head_weights": d.shape[1],
                    "normalizer_scalars": center.size
                    + scale.size
                    + mapping["input_center32"].size
                    + mapping["input_scale32"].size,
                    "fixed_projection_coefficients": mapping["projection32"].size
                    + mapping["projection_bias32"].size,
                    "selected_index": selected,
                    "selected_lambda": LAMBDAS[selected],
                    "validation_mse": losses[selected],
                    "grid_validation_mse": losses,
                    "train_mse": grid[selected]["train_mse"],
                    "maximum_weight": float(np.max(abs(grid[selected]["weights32"]))),
                    "selected_stationarity": grid[selected]["stationarity"],
                    "mass_error": max(train["mass_error"], valid["mass_error"]),
                    "minimum_state": min(
                        train["minimum_state"], valid["minimum_state"]
                    ),
                }
                records.append(row)
                write(output / (prefix + "_fit.json"), row)
                print(
                    json.dumps(
                        {
                            k: row[k]
                            for k in (
                                "seed",
                                "graph",
                                "representation",
                                "validation_mse",
                            )
                        }
                    ),
                    flush=True,
                )
    if BASE.COUNTS != {"forward_calls": 39, "forward_episodes": 2424, "head_fits": 336}:
        raise AssertionError("complete fit budget mismatch")
    write(
        output / "FIT.json",
        {
            "status": "complete",
            "records": records,
            "counts": BASE.COUNTS.copy(),
            "gradient_calls": 0,
            "hidden_updates": 0,
            "fresh_access": False,
        },
    )
    write(
        output / "CANDIDATES_SEAL.json",
        {
            "sealed_at_utc": now(),
            "files": {p.name: sha(p) for p in sorted(output.iterdir()) if p.is_file()},
        },
    )


def evaluate(args, source, model, data, initialize):
    sealed = json.loads((args.fit_dir / "CANDIDATES_SEAL.json").read_text())
    for name, digest in sealed["files"].items():
        if sha(args.fit_dir / name) != digest:
            raise ValueError("fitted candidate changed: " + name)
    write(
        args.output / "FRESH_DATA_ACCESS_STARTED.json",
        {
            "started_at_utc": now(),
            "candidate_seal_sha256": sha(args.fit_dir / "CANDIDATES_SEAL.json"),
            "id_seeds": ID_SEEDS,
            "ood_seeds": OOD_SEEDS,
            "episodes_per_split": 1024,
        },
    )
    records, paired = [], []
    for index, seed in enumerate(SEEDS):
        params = BASE.params_for(source, seed, initialize)
        for distribution, seeds, amplitude in (
            ("id", ID_SEEDS, 1.0),
            ("ood", OOD_SEEDS, 1.5),
        ):
            x, y = data(seeds[index], 1024)
            x[:, :, [0, 2]] *= amplitude
            y *= amplitude
            x = x.astype(np.float32)
            q = x[:, -1, 4].copy()
            np.savez_compressed(
                args.output / f"{seed}_{distribution}_data.npz", x32=x, q32=q, y64=y
            )
            for graph in GRAPHS:
                with np.load(
                    args.fit_dir / f"{seed}_{graph}_summary3_candidate.npz",
                    allow_pickle=False,
                ) as z:
                    mask = z["mask"].copy()
                run = forward(model, params, x, mask)
                np.savez_compressed(
                    args.output / f"{seed}_{distribution}_{graph}_states.npz",
                    state32=run["state32"],
                    summary32=run["summary32"],
                    q32=q,
                    y64=y,
                    mask=mask,
                )
                errors = {}
                for name in REPRESENTATIONS:
                    deadline()
                    with np.load(
                        args.fit_dir / f"{seed}_{graph}_{name}_candidate.npz",
                        allow_pickle=False,
                    ) as z:
                        candidate = {key: z[key].copy() for key in z.files}
                    BASE.same(mask, candidate["mask"], "representation shared graph")
                    features = represent(run, name, candidate)
                    d, penalty = design(
                        features, q, candidate["center32"], candidate["scale32"]
                    )
                    BASE.same(penalty, candidate["penalty"], "frozen penalty")
                    prediction = d @ candidate["weights32"]
                    BASE.fp32(prediction=prediction)
                    error = (prediction.astype(np.float64) - y) ** 2
                    errors[name] = error
                    artifact = f"{seed}_{distribution}_{graph}_{name}.npz"
                    np.savez_compressed(
                        args.output / artifact,
                        prediction32=prediction,
                        squared_error64=error,
                    )
                    row = {
                        "seed": seed,
                        "distribution": distribution,
                        "graph": graph,
                        "representation": name,
                        "mse": float(error.mean()),
                        "mse_summary": BASE.stats(error),
                        "query_minus_mse": float(error[q < 0].mean()),
                        "query_plus_mse": float(error[q > 0].mean()),
                        "zero_predictor_mse": float(np.mean(y**2)),
                        "mass_error": run["mass_error"],
                        "minimum_state": run["minimum_state"],
                        "artifact": artifact,
                        "artifact_sha256": sha(args.output / artifact),
                    }
                    records.append(row)
                    print(
                        json.dumps(
                            {
                                k: row[k]
                                for k in (
                                    "seed",
                                    "distribution",
                                    "graph",
                                    "representation",
                                    "mse",
                                )
                            }
                        ),
                        flush=True,
                    )
                for reference in REPRESENTATIONS[:-1]:
                    paired.append(
                        {
                            "seed": seed,
                            "distribution": distribution,
                            "graph": graph,
                            "difference": "state28_minus_" + reference,
                            **BASE.stats(errors["state28"] - errors[reference]),
                        }
                    )
    if BASE.COUNTS != {"forward_calls": 24, "forward_episodes": 24576, "head_fits": 0}:
        raise AssertionError("fresh budget mismatch")
    write(
        args.output / "EVALUATION.json",
        {
            "status": "complete",
            "records": records,
            "paired_differences": paired,
            "counts": BASE.COUNTS.copy(),
            "fit_calls": 0,
        },
    )


def main():
    global BASE, SOLVER
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=("fit", "evaluate"))
    for name in ("query-study", "solver-study", "graph-fit", "input-root", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--fit-dir", type=Path)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    resource.setrlimit(resource.RLIMIT_CPU, (180, 180))
    receipt = {
        "started_at_utc": now(),
        "mode": args.mode,
        "python": sys.version,
        "numpy": np.__version__,
        "scipy": scipy.__version__,
        "platform": platform.platform(),
        "machine": platform.machine(),
    }
    primary = None
    try:
        if any(
            os.environ.get(k) != "1"
            for k in (
                "OPENBLAS_NUM_THREADS",
                "OMP_NUM_THREADS",
                "MKL_NUM_THREADS",
                "NUMEXPR_NUM_THREADS",
            )
        ):
            raise ValueError("single numerical thread environment required")
        BASE = load_module(
            args.query_study / "query_decoder.py", QUERY_SHA, "frozen_query_decoder"
        )
        SOLVER = load_module(
            args.solver_study / "adaptive.py", SOLVER_SHA, "frozen_adaptive_solver"
        )
        SOLVER.BASE, SOLVER.FAILURE_OUTPUT, SOLVER.CURRENT = BASE, args.output, CURRENT
        if args.mode == "fit":
            seal = source_seal(args)
            write(args.output / "SOURCE_SEAL.json", seal)
        else:
            if args.fit_dir is None:
                raise ValueError("sealed fit required")
            seal = json.loads((args.fit_dir / "SOURCE_SEAL.json").read_text())
            verify_sources(args, seal)
        source, model, data, initialize = BASE.load_backend(args.input_root)
        _ = np.ones((32, 32)) @ np.ones((32, 32))
        _ = lstsq(np.eye(4), np.ones(4), lapack_driver="gelsd")
        receipt["observed_threads_after_numeric_initialization"] = len(
            list(Path("/proc/self/task").iterdir())
        )
        if receipt["observed_threads_after_numeric_initialization"] != 1:
            raise ValueError("multiple numerical threads")
        if args.mode == "fit":
            fit_all(args, source, model, initialize)
        else:
            evaluate(args, source, model, data, initialize)
        verify_sources(args, seal)
        receipt["status"] = "complete"
    except BaseException as error:
        primary = error
        receipt.update(
            status="failed",
            error=repr(error),
            context=CURRENT.copy(),
            traceback=traceback.format_exc(),
        )
        if SOLVER is not None:
            with SOLVER.preserve_primary(error, "state probe failure receipt"):
                write(args.output / "FAILURE.json", receipt)
        else:
            try:
                write(args.output / "FAILURE.json", receipt)
            except BaseException as secondary:
                error.add_note("failure receipt could not be saved: " + repr(secondary))
        raise
    finally:
        receipt.update(
            wall_seconds_after_imports=time.perf_counter() - START,
            cpu_seconds_after_imports=time.process_time() - CPU_START,
            peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
            counts=BASE.COUNTS.copy() if BASE else {},
        )
        if primary is None:
            write(args.output / "EXECUTION_RECEIPT.json", receipt)
        elif SOLVER is not None:
            with SOLVER.preserve_primary(primary, "state probe execution receipt"):
                write(args.output / "EXECUTION_RECEIPT.json", receipt)


if __name__ == "__main__":
    main()
