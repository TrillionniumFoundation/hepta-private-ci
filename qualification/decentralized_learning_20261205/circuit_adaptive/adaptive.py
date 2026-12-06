"""Bounded forward-only graph search with an explicitly local query decoder."""

import argparse
from contextlib import contextmanager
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

BASE_SHA = "94686d588feb9f282f5f1501d890bd3e5aae4bc75a5425722f73ce94cf8ea565"
SEEDS = (65201, 65203, 65209)
ID_SEEDS = (151601, 151603, 151609)
OOD_SEEDS = (161601, 161603, 161609)
GRAPHS = (
    "no_cross",
    "dense",
    "ring16",
    "two_direct2",
    "collector16",
    "random16",
    "random_search16",
    "adaptive_swap16",
)
SEARCH_LAMBDA = 1e-8
HEAD = "gated8_centered"
HERE = Path(__file__).resolve().parent
START_WALL = time.perf_counter()
START_CPU = time.process_time()
CURRENT = {}
BASE = None
FAILURE_OUTPUT = None


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def write(path, value):
    Path(path).write_text(
        json.dumps(value, indent=2, ensure_ascii=False, allow_nan=False) + "\n"
    )


def now():
    return datetime.now(timezone.utc).isoformat()


@contextmanager
def preserve_primary(primary, label):
    """Failure evidence is best effort; its I/O must not replace the failure."""
    try:
        yield
    except BaseException as secondary:
        note = f"{label} could not be saved: {secondary!r}"
        primary.add_note(note)
        try:
            print(note, file=sys.stderr, flush=True)
        except BaseException:
            pass


def deadline():
    if time.perf_counter() - START_WALL > 150:
        raise TimeoutError("150-second internal deadline")


def load_base(directory):
    path = directory / "query_decoder.py"
    if sha(path) != BASE_SHA:
        raise ValueError("audited base script identity changed")
    spec = importlib.util.spec_from_file_location("frozen_query_decoder", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def source_seal(root):
    local = {
        name: sha(HERE / name)
        for name in (
            "adaptive.py",
            "run_bounded.py",
            "PROTOCOL.md",
            "INDEPENDENT_DESIGN_REVIEW.md",
        )
    }
    return {"sealed_at_utc": now(), "base": BASE.source_seal(root), "local": local}


def verify_sources(root, seal):
    BASE.check_seal(root, seal["base"])
    for name, expected in seal["local"].items():
        if sha(HERE / name) != expected:
            raise ValueError("adaptive study source changed: " + name)


def graph_info(mask):
    distances = {}
    for source in (0, 1):
        queue, reached = [source], {source: 0}
        for sender in queue:
            for receiver in np.flatnonzero(mask[:, sender]):
                receiver = int(receiver)
                if receiver not in reached:
                    reached[receiver] = reached[sender] + 1
                    queue.append(receiver)
        distances[str(source)] = reached.get(7)
    edges = int(mask.sum()) - 8
    return {
        "cross_edges": edges,
        "incoming_cross_degrees": (mask.sum(1) - 1).tolist(),
        "source_to_sink_shortest_paths": distances,
        "logical_payload_bytes_per_episode": edges * 40 * 3 * 4,
    }


def connected(mask):
    paths = graph_info(mask)["source_to_sink_shortest_paths"]
    return all(paths[str(source)] is not None for source in (0, 1))


def check_sparse(mask):
    if mask.shape != (8, 8) or not np.all(np.diag(mask) == 1):
        raise ValueError("invalid mask/self edges")
    if not np.all(mask.sum(1) == 3) or not connected(mask):
        raise ValueError("search mask violated incoming degree or source paths")


def random_mask(rng):
    mask = np.eye(8, dtype=np.int8)
    for receiver in range(8):
        options = np.delete(np.arange(8), receiver)
        mask[receiver, rng.choice(options, 2, replace=False)] = 1
    return mask


def fixed_graphs(seed):
    graphs = BASE.masks()
    graphs.pop("cut_b")
    direct = np.eye(8, dtype=np.int8)
    direct[7, [0, 1]] = 1
    collector = np.eye(8, dtype=np.int8)
    for receiver in range(8):
        senders = [1, 2] if receiver == 0 else [0, 2] if receiver == 1 else [0, 1]
        collector[receiver, senders] = 1
    check_sparse(collector)
    rng = np.random.default_rng(seed + 901000)
    for proposals in range(1, 20001):
        mask = random_mask(rng)
        if connected(mask):
            break
    else:
        raise RuntimeError("single random graph proposal ceiling")
    graphs.update(two_direct2=direct, collector16=collector, random16=mask)
    return graphs, proposals


def solve_head(design, target, penalty, lam):
    BASE.COUNTS["head_fits"] += 1
    evidence = {
        "design32": design,
        "target64": target,
        "penalty": penalty,
        "lambda": np.asarray(lam),
    }
    try:
        d = design.astype(np.float64)
        if lam:
            a = np.vstack([d, np.diag(np.sqrt(len(target) * lam * penalty))])
            rhs = np.r_[target, np.zeros(d.shape[1])]
        else:
            a, rhs = d, target
        cutoff = np.finfo(np.float64).eps * max(a.shape)
        evidence.update(augmented64=a, rhs64=rhs, relative_cutoff=np.asarray(cutoff))
        w64, _, rank, singular = lstsq(a, rhs, cond=cutoff, lapack_driver="gelsd")
        evidence.update(weights64=w64, rank=np.asarray(rank), singular64=singular)
        normal = d.T @ (d @ w64 - target) + len(target) * lam * penalty * w64
        residual = float(np.max(abs(normal)) / (1 + np.max(abs(d.T @ target))))
        w32 = w64.astype(np.float32)
        evidence.update(weights32=w32, stationarity=np.asarray(residual))
        BASE.fp32(weights=w32)
        if not np.isfinite(residual) or residual > 1e-7:
            raise ArithmeticError("precast solve stationarity gate failed")
        prediction = design @ w32
        evidence["prediction32"] = prediction
        BASE.fp32(prediction=prediction)
        return {
            "weights32": w32,
            "weights64": w64,
            "rank": int(rank),
            "singular64": singular,
            "relative_cutoff": cutoff,
            "stationarity": residual,
            "train_mse": BASE.mse(prediction, target),
        }
    except BaseException as error:
        with preserve_primary(error, "solve failure evidence"):
            save_failed_solve(error, evidence, lam)
        raise


def save_failed_solve(error, evidence, lam):
    if FAILURE_OUTPUT is not None:
        artifact = FAILURE_OUTPUT / "FAILED_SOLVE.npz"
        if not artifact.exists():
            np.savez_compressed(artifact, **evidence)
            write(
                FAILURE_OUTPUT / "FAILED_SOLVE.json",
                {
                    "status": "failed_no_retry",
                    "context": CURRENT.copy(),
                    "lambda": float(lam),
                    "attempted_task_solve": BASE.COUNTS["head_fits"],
                    "error": repr(error),
                    "artifact_sha256": sha(artifact),
                },
            )


def score(features, query, target):
    center, scale = BASE.normalizer(features, query, HEAD)
    design, penalty = BASE.design(features, query, HEAD, center, scale)
    result = solve_head(design, target, penalty, SEARCH_LAMBDA)
    result.update(center32=center, scale32=scale)
    return result


def pack_heads(rows, prefix):
    keys = (
        "weights32",
        "weights64",
        "center32",
        "scale32",
        "rank",
        "singular64",
        "relative_cutoff",
        "stationarity",
        "train_mse",
    )
    return {prefix + "_" + key: np.asarray([row[key] for row in rows]) for key in keys}


def search_one(
    method,
    seed,
    model,
    params,
    x,
    query,
    target,
    baseline,
    baseline_run,
    baseline_head,
    output,
):
    deadline()
    wall, cpu = time.perf_counter(), time.process_time()
    before = BASE.COUNTS.copy()
    rng = np.random.default_rng(
        seed + (902000 if method == "random_search16" else 903000)
    )
    incumbent, best_run, best_head = baseline.copy(), baseline_run, baseline_head
    best_index = -1
    seen = {baseline.tobytes()}
    masks, runs, heads, rows = [], [], [], []
    proposal_rows = []
    rejected_paths = rejected_duplicate = 0
    pending_mask = pending_run = None

    def checkpoint(status, error=None):
        delta = {key: BASE.COUNTS[key] - before[key] for key in before}
        suffix = "search" if status == "complete" else "search_partial"
        prefix = f"{seed}_{method}_{suffix}"
        arrays = {
            "masks": np.asarray(masks),
            "features32": np.asarray([r["features"] for r in runs]),
            "query32": query,
            "target64": target,
            "winner_index": np.asarray(best_index),
            "baseline_mask": baseline,
            "baseline_features32": baseline_run["features"],
            **pack_heads(heads, "candidate"),
            **pack_heads([baseline_head], "baseline"),
        }
        if pending_mask is not None:
            arrays["pending_mask"] = pending_mask
        if pending_run is not None:
            arrays["pending_features32"] = pending_run["features"]
        artifact = output / (prefix + ".npz")
        np.savez_compressed(artifact, **arrays)
        record = {
            "status": status,
            "seed": seed,
            "method": method,
            "queries": delta,
            "completed_candidates": len(masks),
            "candidates": rows,
            "proposals": proposal_rows,
            "proposal_count": len(proposal_rows),
            "rejected_duplicate": rejected_duplicate,
            "rejected_source_paths": rejected_paths,
            "winner_index": best_index,
            "winner_train_mse": best_head["train_mse"],
            "shared_baseline_train_mse": baseline_head["train_mse"],
            "incremental_cross_edge_forwards": delta["forward_calls"] * 16,
            "logical_search_payload_bytes": delta["forward_episodes"] * 16 * 40 * 3 * 4,
            "wall_seconds": time.perf_counter() - wall,
            "cpu_seconds": time.process_time() - cpu,
            "artifact_sha256": sha(artifact),
        }
        if error is not None:
            record.update(error=repr(error), context=CURRENT.copy(), no_retry=True)
        write(output / (prefix + ".json"), record)
        return record

    try:
        for proposal_index in range(20000):
            deadline()
            if method == "random_search16":
                mask = random_mask(rng)
                edit = None
            else:
                mask = incumbent.copy()
                receiver = int(rng.integers(8))
                present = np.flatnonzero(mask[receiver]).tolist()
                present.remove(receiver)
                absent = np.flatnonzero(mask[receiver] == 0)
                old = int(rng.choice(present))
                new = int(rng.choice(absent))
                mask[receiver, old], mask[receiver, new] = 0, 1
                edit = {
                    "receiver": receiver,
                    "removed_sender": old,
                    "added_sender": new,
                }
            key = mask.tobytes()
            proposal = {
                "proposal": proposal_index,
                "edit": edit,
                "mask_hex": key.hex(),
            }
            proposal_rows.append(proposal)
            if key in seen:
                rejected_duplicate += 1
                proposal["reason"] = "duplicate"
                continue
            if not connected(mask):
                rejected_paths += 1
                proposal["reason"] = "missing_source_path"
                continue
            check_sparse(mask)
            seen.add(key)
            CURRENT.clear()
            CURRENT.update(
                seed=seed,
                method=method,
                candidate=len(masks),
                proposal=proposal_index,
                lambda_value=SEARCH_LAMBDA,
            )
            proposal.update(candidate=len(masks), reason="evaluating")
            pending_mask, pending_run = mask.copy(), None
            run = BASE.forward(model, params, x, mask)
            pending_run = run
            head = score(run["features"], query, target)
            accepted = head["train_mse"] < best_head["train_mse"]
            index = len(masks)
            previous_best_index = best_index
            masks.append(mask.copy())
            runs.append(run)
            heads.append(head)
            if accepted:
                incumbent, best_run, best_head, best_index = (
                    mask.copy(),
                    run,
                    head,
                    index,
                )
            row = {
                "candidate": index,
                "proposal": proposal_index,
                "edit": edit,
                "previous_best_index": previous_best_index,
                "accepted": bool(accepted),
                "train_mse": head["train_mse"],
                "stationarity": head["stationarity"],
                "forward_seconds": run["wall_seconds"],
                **graph_info(mask),
            }
            rows.append(row)
            proposal.update(reason="evaluated", accepted=bool(accepted))
            pending_mask = pending_run = None
            if len(masks) == 57:
                break
        if len(masks) != 57:
            raise RuntimeError(
                "20000-proposal ceiling reached before 57 unique valid masks"
            )
        delta = {key: BASE.COUNTS[key] - before[key] for key in before}
        if delta != {"forward_calls": 57, "forward_episodes": 7296, "head_fits": 57}:
            raise AssertionError("search query/solve budget mismatch")
        record = checkpoint("complete")
        return incumbent, best_run, record
    except BaseException as error:
        if proposal_rows and proposal_rows[-1].get("reason") == "evaluating":
            proposal_rows[-1]["reason"] = "failed"
        with preserve_primary(error, "partial search evidence"):
            checkpoint("failed_partial", error)
        raise


def fit_all(root, output, source, model, initialize):
    records, search_records, common_records = [], [], []
    for seed in SEEDS:
        CURRENT.clear()
        CURRENT.update(seed=seed, method="shared_baseline")
        params = BASE.params_for(source, seed, initialize)
        with np.load(source / f"task_run/data_{seed}.npz", allow_pickle=False) as z:
            x, y = z["train_x"].astype(np.float32), z["train_y"]
            xv, yv = z["validation_x"].astype(np.float32), z["validation_y"]
        if len(y) != 128 or len(yv) != 64:
            raise ValueError("unexpected development row counts")
        q, qv = x[:, -1, 4].copy(), xv[:, -1, 4].copy()
        graphs, random_proposals = fixed_graphs(seed)
        gates = BASE.information_gates(model, params, xv, BASE.masks())
        np.savez_compressed(output / f"{seed}_gates.npz", **gates)
        baseline_run = BASE.forward(model, params, x, graphs["collector16"])
        baseline_head = score(baseline_run["features"], q, y)
        common_records.append(
            {
                "seed": seed,
                "train_mse": baseline_head["train_mse"],
                "forward_calls": 1,
                "head_fits": 1,
                "forward_seconds": baseline_run["wall_seconds"],
                "fixed_random_proposals": random_proposals,
            }
        )
        cache = {"collector16": baseline_run}
        for method in ("random_search16", "adaptive_swap16"):
            mask, selected_run, record = search_one(
                method,
                seed,
                model,
                params,
                x,
                q,
                y,
                graphs["collector16"],
                baseline_run,
                baseline_head,
                output,
            )
            graphs[method], cache[method] = mask, selected_run
            search_records.append(record)
        for graph in GRAPHS:
            CURRENT.clear()
            CURRENT.update(seed=seed, method="final_head_grid", graph=graph)
            run = cache.get(graph)
            cached = run is not None
            if run is None:
                run = BASE.forward(model, params, x, graphs[graph])
            valid = BASE.forward(model, params, xv, graphs[graph])
            center, scale = BASE.normalizer(run["features"], q, HEAD)
            train_design, penalty = BASE.design(run["features"], q, HEAD, center, scale)
            val_design, _ = BASE.design(valid["features"], qv, HEAD, center, scale)
            grid = []
            try:
                for lambda_index, lam in enumerate(BASE.LAMBDAS):
                    CURRENT.update(lambda_index=lambda_index, lambda_value=lam)
                    grid.append(solve_head(train_design, y, penalty, lam))
            except BaseException as error:
                with preserve_primary(error, "partial final-grid evidence"):
                    prefix = f"{seed}_{graph}_grid_partial"
                    artifact = output / (prefix + ".npz")
                    np.savez_compressed(
                        artifact,
                        mask=graphs[graph],
                        center32=center,
                        scale32=scale,
                        train_design32=train_design,
                        validation_design32=val_design,
                        train_features32=run["features"],
                        validation_features32=valid["features"],
                        train_q32=q,
                        validation_q32=qv,
                        train_y64=y,
                        validation_y64=yv,
                        penalty=penalty,
                        lambda_values=np.asarray(BASE.LAMBDAS[: len(grid)]),
                        **{
                            "completed_" + key: np.asarray([head[key] for head in grid])
                            for key in (
                                "weights32",
                                "weights64",
                                "rank",
                                "singular64",
                                "relative_cutoff",
                                "stationarity",
                                "train_mse",
                            )
                        },
                    )
                    write(
                        output / (prefix + ".json"),
                        {
                            "status": "failed_partial",
                            "context": CURRENT.copy(),
                            "completed_lambdas": len(grid),
                            "error": repr(error),
                            "no_retry": True,
                            "artifact_sha256": sha(artifact),
                        },
                    )
                raise
            predictions = np.asarray([val_design @ row["weights32"] for row in grid])
            losses = [BASE.mse(pred, yv) for pred in predictions]
            choice = int(np.argmin(losses))
            prefix = f"{seed}_{graph}"
            np.savez_compressed(
                output / (prefix + "_candidate.npz"),
                mask=graphs[graph],
                center32=center,
                scale32=scale,
                weights32=grid[choice]["weights32"],
                weights64=grid[choice]["weights64"],
                selected_index=np.asarray(choice),
                penalty=penalty,
            )
            np.savez_compressed(
                output / (prefix + "_fit.npz"),
                train_features32=run["features"],
                validation_features32=valid["features"],
                train_q32=q,
                validation_q32=qv,
                train_y64=y,
                validation_y64=yv,
                grid_weights32=np.asarray([h["weights32"] for h in grid]),
                grid_weights64=np.asarray([h["weights64"] for h in grid]),
                grid_ranks=np.asarray([h["rank"] for h in grid]),
                grid_singular64=np.asarray([h["singular64"] for h in grid]),
                grid_stationarity64=np.asarray([h["stationarity"] for h in grid]),
                grid_validation_prediction32=predictions,
                grid_validation_mse64=np.asarray(losses),
            )
            row = {
                "seed": seed,
                "graph": graph,
                **graph_info(graphs[graph]),
                "selected_index": choice,
                "selected_lambda": BASE.LAMBDAS[choice],
                "validation_mse": losses[choice],
                "train_mse": grid[choice]["train_mse"],
                "grid_validation_mse": losses,
                "feature_cache_used": cached,
                "selected_stationarity": grid[choice]["stationarity"],
                "mass_error": max(run["mass_error"], valid["mass_error"]),
                "minimum_state": min(run["minimum_state"], valid["minimum_state"]),
            }
            records.append(row)
            print(
                json.dumps(
                    {key: row[key] for key in ("seed", "graph", "validation_mse")}
                ),
                flush=True,
            )
    result = {
        "status": "complete",
        "records": records,
        "search": search_records,
        "shared_baselines": common_records,
        "counts": BASE.COUNTS.copy(),
        "gradient_calls": 0,
        "hidden_updates": 0,
        "fresh_access": False,
    }
    write(output / "FIT.json", result)
    write(
        output / "CANDIDATES_SEAL.json",
        {
            "sealed_at_utc": now(),
            "files": {p.name: sha(p) for p in sorted(output.iterdir()) if p.is_file()},
        },
    )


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
                output / f"{seed}_{distribution}_data.npz", x32=x, q32=q, y64=y
            )
            errors = {}
            for graph in GRAPHS:
                deadline()
                with np.load(
                    fit / f"{seed}_{graph}_candidate.npz", allow_pickle=False
                ) as z:
                    candidate = {key: z[key].copy() for key in z.files}
                mask = candidate["mask"]
                if graph in (
                    "collector16",
                    "random16",
                    "random_search16",
                    "adaptive_swap16",
                ):
                    check_sparse(mask)
                run = BASE.forward(model, params, x, mask)
                design, penalty = BASE.design(
                    run["features"],
                    q,
                    HEAD,
                    candidate["center32"],
                    candidate["scale32"],
                )
                BASE.same(penalty, candidate["penalty"], "frozen penalty")
                prediction = design @ candidate["weights32"]
                BASE.fp32(prediction=prediction)
                error = (prediction.astype(np.float64) - y) ** 2
                errors[graph] = error
                artifact = f"{seed}_{distribution}_{graph}.npz"
                np.savez_compressed(
                    output / artifact,
                    sink32=run["features"],
                    q32=q,
                    y64=y,
                    prediction32=prediction,
                    squared_error64=error,
                )
                row = {
                    "seed": seed,
                    "distribution": distribution,
                    "graph": graph,
                    "mse": float(error.mean()),
                    "mse_summary": BASE.stats(error),
                    "query_minus_mse": float(error[q < 0].mean()),
                    "query_plus_mse": float(error[q > 0].mean()),
                    "zero_predictor_mse": float(np.mean(y**2)),
                    **graph_info(mask),
                    "mass_error": run["mass_error"],
                    "minimum_state": run["minimum_state"],
                    "forward_seconds": run["wall_seconds"],
                    "artifact": artifact,
                    "artifact_sha256": sha(output / artifact),
                }
                records.append(row)
                print(
                    json.dumps(
                        {
                            key: row[key]
                            for key in ("seed", "distribution", "graph", "mse")
                        }
                    ),
                    flush=True,
                )
            for reference in GRAPHS[:-1]:
                paired.append(
                    {
                        "seed": seed,
                        "distribution": distribution,
                        "difference": "adaptive_swap16_minus_" + reference,
                        **BASE.stats(errors["adaptive_swap16"] - errors[reference]),
                    }
                )
    if BASE.COUNTS["head_fits"]:
        raise AssertionError("fresh evaluation fitted a head")
    write(
        output / "EVALUATION.json",
        {
            "status": "complete",
            "records": records,
            "paired_differences": paired,
            "counts": BASE.COUNTS.copy(),
            "fit_calls": 0,
        },
    )


def main():
    global BASE, FAILURE_OUTPUT
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=("fit", "evaluate"))
    parser.add_argument("--base-study", type=Path, required=True)
    parser.add_argument("--input-root", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--fit-dir", type=Path)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    FAILURE_OUTPUT = args.output
    resource.setrlimit(resource.RLIMIT_CPU, (180, 180))
    runtime = {
        "started_at_utc": now(),
        "mode": args.mode,
        "python": sys.version,
        "numpy": np.__version__,
        "scipy": scipy.__version__,
        "platform": platform.platform(),
        "machine": platform.machine(),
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
    primary_error = None
    try:
        if any(value != "1" for value in runtime["thread_environment"].values()):
            raise ValueError("single numerical thread environment required")
        BASE = load_base(args.base_study)
        if args.mode == "fit":
            seal = source_seal(args.input_root)
            write(args.output / "SOURCE_SEAL.json", seal)
        else:
            if args.fit_dir is None:
                raise ValueError("sealed fit directory required")
            seal = json.loads((args.fit_dir / "SOURCE_SEAL.json").read_text())
            verify_sources(args.input_root, seal)
        source, model, data, initialize = BASE.load_backend(args.input_root)
        _ = np.ones((32, 32)) @ np.ones((32, 32))
        _ = lstsq(np.eye(4), np.ones(4), lapack_driver="gelsd")
        runtime["observed_threads_after_numeric_initialization"] = len(
            list(Path("/proc/self/task").iterdir())
        )
        if runtime["observed_threads_after_numeric_initialization"] != 1:
            raise ValueError("more than one numerical process thread")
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
        verify_sources(args.input_root, seal)
        runtime["status"] = "complete"
    except BaseException as error:
        primary_error = error
        runtime.update(
            status="failed",
            error=repr(error),
            context=CURRENT.copy(),
            traceback=traceback.format_exc(),
        )
        with preserve_primary(error, "top-level failure receipt"):
            write(args.output / "FAILURE.json", runtime)
        raise
    finally:
        runtime.update(
            wall_seconds_after_imports=time.perf_counter() - START_WALL,
            cpu_seconds_after_imports=time.process_time() - START_CPU,
            peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
            counts=BASE.COUNTS.copy() if BASE else {},
        )
        if primary_error is None:
            write(args.output / "EXECUTION_RECEIPT.json", runtime)
        else:
            with preserve_primary(primary_error, "execution receipt"):
                write(args.output / "EXECUTION_RECEIPT.json", runtime)


if __name__ == "__main__":
    main()
