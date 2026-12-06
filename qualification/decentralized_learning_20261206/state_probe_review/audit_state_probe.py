"""Audit saved state-probe evidence without fitting or modifying candidates.

The program reads archives in memory. It reconstructs features and predictions
from saved states, verifies every stored ridge candidate, and recalculates all
fresh metrics. SVD is used only to check stored spectra, never to solve weights.
It does not import or call the original experiment or a model forward method.
"""

import argparse
from datetime import datetime, timezone
import hashlib
import io
import json
import os
from pathlib import Path
import resource
import tarfile
import time

for thread_variable in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS", "BLIS_NUM_THREADS"):
    os.environ[thread_variable] = "1"

import numpy as np


SEEDS = (65201, 65203, 65209)
GRAPHS = ("no_cross", "dense", "two_direct2", "adaptive_swap16")
REPRESENTATIONS = ("summary3", "state3", "summary_expand28", "state28")
LAMBDAS = (1e-12, 1e-10, 1e-8, 1e-6, 1e-4, .01, 1.)
CHECKS = []
PREDICTION_DIFFS = []
ARITHMETIC = []


def sha(data):
    return hashlib.sha256(data).hexdigest()


def archive(path):
    with tarfile.open(path, "r:gz") as stream:
        values = {}
        for entry in stream.getmembers():
            if entry.isdir():
                continue
            if not entry.isfile() or entry.name in values:
                raise ValueError("nonregular or duplicate archive member")
            values[entry.name] = stream.extractfile(entry).read()
    return values


def unpack(values, name):
    with np.load(io.BytesIO(values[name]), allow_pickle=False) as content:
        return {key: content[key].copy() for key in content.files}


def get_json(values, name):
    return json.loads(values[name])


def check(label, passed, **details):
    CHECKS.append({"check": label, "passed": bool(passed), **details})


def exact(label, actual, expected):
    actual, expected = np.asarray(actual), np.asarray(expected)
    check(label, actual.dtype == expected.dtype and np.array_equal(actual, expected),
          actual_shape=list(actual.shape), expected_shape=list(expected.shape))


def close(label, actual, expected, atol=1e-12, rtol=1e-12):
    actual, expected = np.asarray(actual), np.asarray(expected)
    same_shape = actual.shape == expected.shape
    error = float(np.max(abs(actual - expected))) if same_shape and actual.size else 0.
    check(label, same_shape and np.allclose(actual, expected, atol=atol, rtol=rtol),
          max_absolute_error=error, absolute_tolerance=atol, relative_tolerance=rtol)


def mse(prediction, target):
    return float(np.mean((prediction.astype(np.float64) - target) ** 2))


def dot_rounding(design32, weights32):
    """Standard gamma_n bound, without relaxing any experiment gate."""
    d, w = design32.astype(np.float64), weights32.astype(np.float64)
    width = len(w)
    total = np.sum(abs(d*w), axis=1)
    u = np.finfo(np.float32).eps/2
    gamma = width*u/(1-width*u)
    reference = d@w
    allowance = gamma*total+width*np.finfo(np.float64).eps*np.maximum(1., total)
    allowance += width*float(np.nextafter(np.float32(0), np.float32(1)))
    return reference, allowance


def prediction_audit(label, replayed, stored, design32, weights32):
    reference, allowance = dot_rounding(design32, weights32)
    difference = float(np.max(abs(replayed-stored)))
    replay_error = abs(replayed.astype(np.float64)-reference)
    stored_error = abs(stored.astype(np.float64)-reference)
    valid = np.all(replay_error <= allowance) and np.all(stored_error <= allowance)
    check(label+" FP32 rounding enclosure", valid)
    check(label+" finite FP32 predictions", replayed.dtype == stored.dtype == np.float32 and np.all(np.isfinite(replayed)) and np.all(np.isfinite(stored)))
    ARITHMETIC.append({"prediction": label, "bitwise_identical": bool(np.array_equal(replayed, stored)),
        "max_replay_minus_stored": difference, "max_replay_minus_fp64": float(replay_error.max()),
        "max_stored_minus_fp64": float(stored_error.max()), "max_fp32_rounding_bound": float(allowance.max()),
        "both_in_rounding_enclosure": bool(valid)})


def statistics(values):
    mean = float(np.mean(values))
    se = float(np.std(values, ddof=1) / np.sqrt(len(values)))
    return {"mean": mean, "standard_error": se,
            "descriptive_normal_95_interval": [mean - 1.96*se, mean + 1.96*se]}


def check_statistics(label, values, expected):
    result = statistics(values)
    for name, value in result.items():
        close(label + ":" + name, value, expected[name])
    return result


def projection(values, matrix):
    output = np.zeros((len(values), matrix.shape[1]), dtype=np.float32)
    for coordinate in range(matrix.shape[0]):
        output += values[:, coordinate, None] * matrix[coordinate]
    return output


def represent(state, summary, name, candidate):
    if name == "summary3":
        return summary.copy()
    if name == "state28":
        return state.copy()
    if name == "state3":
        return projection(state, candidate["projection32"])
    standardized = (summary-candidate["input_center32"])/candidate["input_scale32"]
    return np.tanh(projection(standardized, candidate["projection32"])+candidate["projection_bias32"])


def normalize(features, query):
    groups = [features[query == sign].astype(np.float64) for sign in (-1, 1)]
    return (np.asarray([x.mean(0) for x in groups], dtype=np.float32),
            np.asarray([np.maximum(x.std(0), 1e-6) for x in groups], dtype=np.float32))


def design(features, query, candidate):
    width = features.shape[1]
    result = np.zeros((len(query), 2*(width+1)), dtype=np.float32)
    for branch, sign in enumerate((-1, 1)):
        chosen = query == sign
        start = branch*(width+1)
        result[chosen, start:start+width] = (features[chosen]-candidate["center32"][branch])/candidate["scale32"][branch]
        result[chosen, start+width] = 1
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--study", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    started = time.perf_counter()
    args.output.mkdir(parents=True, exist_ok=True)
    fit_path, fresh_path = (args.study / name for name in ("fit_checkpoint.tar.gz", "fresh_checkpoint.tar.gz"))
    fit, fresh = archive(fit_path), archive(fresh_path)
    fit_manifest = get_json(fit, "fit_v1/CANDIDATES_SEAL.json")
    source_manifest = get_json(fit, "fit_v1/SOURCE_SEAL.json")
    fresh_access = get_json(fresh, "fresh_v1/FRESH_DATA_ACCESS_STARTED.json")
    for name, digest in fit_manifest["files"].items():
        check("fit sealed hash:"+name, sha(fit["fit_v1/"+name]) == digest)
    check("fresh references exact candidate seal", sha(fit["fit_v1/CANDIDATES_SEAL.json"]) == fresh_access["candidate_seal_sha256"])
    check("candidate seal precedes fresh access", fit_manifest["sealed_at_utc"] < fresh_access["started_at_utc"])
    for name, digest in source_manifest["local"].items():
        check("local source hash:"+name, sha((args.study/name).read_bytes()) == digest)
    check("solver source hash", sha((args.study.parent/"circuit_adaptive/adaptive.py").read_bytes()) == source_manifest["solver_sha256"])
    for name, digest in source_manifest["base"]["files"].items():
        if name.startswith("study/"):
            check("query dependency hash:"+name, sha((args.study.parent/"query_decoder"/name.removeprefix("study/")).read_bytes()) == digest)
    graph_fit = archive(args.study.parent/"circuit_adaptive/fit_checkpoint.tar.gz")
    graph_seal = next(name for name in graph_fit if name.endswith("/CANDIDATES_SEAL.json"))
    graph_prefix = graph_seal.removesuffix("CANDIDATES_SEAL.json")
    check("graph candidate seal identity", sha(graph_fit[graph_seal]) == source_manifest["graph_seal_sha256"])
    for name, digest in source_manifest["graph_fit_files"].items():
        check("graph dependency hash:"+name, sha(graph_fit[graph_prefix+name]) == digest)
    fit_result = get_json(fit, "fit_v1/FIT.json")
    fresh_result = get_json(fresh, "fresh_v1/EVALUATION.json")
    check("fit record count", len(fit_result["records"]) == 48)
    check("fresh record count", len(fresh_result["records"]) == 96)
    check("paired record count", len(fresh_result["paired_differences"]) == 72)
    candidates, fit_diagnostics = {}, []
    for seed in SEEDS:
        gates = unpack(fit, f"fit_v1/{seed}_gates.npz")
        for first, second in (("no_cross", "no_cross_a_changed"), ("no_cross", "no_cross_b_changed"), ("cut_b", "cut_b_changed")):
            exact(f"{seed} isolation {first}:{second}", gates[first], gates[second])
        for graph in GRAPHS:
            states = unpack(fit, f"fit_v1/{seed}_{graph}_states.npz")
            for split in ("train", "validation"):
                state = states[split+"_state32"]
                check(f"{seed}/{graph}/{split} finite probability", state.dtype == np.float32 and np.all(np.isfinite(state)) and state.min() >= -1e-7 and np.max(abs(state.sum(1)-1)) <= 1e-4)
            for name in REPRESENTATIONS:
                prefix = f"{seed}_{graph}_{name}"
                candidate = unpack(fit, "fit_v1/"+prefix+"_candidate.npz")
                candidates[(seed, graph, name)] = candidate
                grid = unpack(fit, "fit_v1/"+prefix+"_grid.npz")
                row = get_json(fit, "fit_v1/"+prefix+"_fit.json")
                check(prefix+" FIT record identity", row in fit_result["records"])
                exact(prefix+" shared mask", candidate["mask"], states["mask"])
                original_graph = unpack(graph_fit, graph_prefix+f"{seed}_{graph}_candidate.npz")
                exact(prefix+" previously frozen graph", candidate["mask"], original_graph["mask"])
                if name == "summary_expand28":
                    means = states["train_summary32"].astype(np.float64)
                    exact(prefix+" training input center", candidate["input_center32"], means.mean(0).astype(np.float32))
                    exact(prefix+" training input scale", candidate["input_scale32"], np.maximum(means.std(0), 1e-6).astype(np.float32))
                    rng = np.random.default_rng(seed+905000)
                    exact(prefix+" fixed random projection", candidate["projection32"], rng.normal(0, 1/np.sqrt(3), (3, 28)).astype(np.float32))
                    exact(prefix+" fixed random bias", candidate["projection_bias32"], rng.uniform(-1, 1, 28).astype(np.float32))
                if name == "state3":
                    random = np.random.default_rng(seed+904000).normal(size=(28, 3))
                    fixed, _ = np.linalg.qr(random, mode="reduced")
                    exact(prefix+" fixed random projection", candidate["projection32"], fixed.astype(np.float32))
                features = represent(states["train_state32"], states["train_summary32"], name, candidate)
                center, scale = normalize(features, states["train_q32"])
                exact(prefix+" training center", candidate["center32"], center)
                exact(prefix+" training scale", candidate["scale32"], scale)
                train = design(features, states["train_q32"], candidate)
                validation_features = represent(states["validation_state32"], states["validation_summary32"], name, candidate)
                valid = design(validation_features, states["validation_q32"], candidate)
                width = features.shape[1]
                penalty = np.tile(np.r_[np.ones(width), 0.], 2)
                exact(prefix+" penalty", candidate["penalty"], penalty)
                check(prefix+" capacity metadata", row["head_weights"] == 2*(width+1) and row["feature_width"] == width and row["normalizer_scalars"] == center.size+scale.size+candidate["input_center32"].size+candidate["input_scale32"].size and row["fixed_projection_coefficients"] == candidate["projection32"].size+candidate["projection_bias32"].size)
                loss, replay_loss = [], []
                for index, lam in enumerate(LAMBDAS):
                    label = prefix+f" lambda={lam}"
                    w32, w64 = grid["grid_weights32"][index], grid["grid_weights64"][index]
                    exact(label+" weights cast", w32, w64.astype(np.float32))
                    prediction = valid @ w32
                    saved_prediction = grid["validation_prediction32"][index]
                    prediction_audit(label+" validation", prediction, saved_prediction, valid, w32)
                    error = mse(saved_prediction, states["validation_y64"])
                    loss.append(error)
                    replay_loss.append(mse(prediction, states["validation_y64"]))
                    close(label+" validation MSE", error, grid["validation_mse64"][index])
                    train_mse = mse(train@w32, states["train_y64"])
                    train_reference, allowance = dot_rounding(train, w32)
                    train_mse_reference = mse(train_reference, states["train_y64"])
                    loss_allowance = float(np.mean(2*abs(train_reference-states["train_y64"])*allowance+allowance**2))
                    check(label+" saved train MSE rounding enclosure", abs(float(grid["grid_train_mse"][index])-train_mse_reference) <= loss_allowance+1e-12)
                    d = train.astype(np.float64)
                    y = states["train_y64"]
                    normal = d.T @ (d@w64-y)+len(y)*lam*penalty*w64
                    stationary = float(np.max(abs(normal))/(1+np.max(abs(d.T@y))))
                    close(label+" stationarity metadata", stationary, grid["grid_stationarity"][index], atol=1e-14, rtol=1e-8)
                    check(label+" stationarity gate", np.isfinite(stationary) and stationary <= 1e-7)
                    augmented = np.vstack((d, np.diag(np.sqrt(len(y)*lam*penalty))))
                    singular = np.linalg.svd(augmented, compute_uv=False)
                    close(label+" spectrum", singular, grid["grid_singular64"][index], atol=1e-11)
                    cutoff = np.finfo(np.float64).eps*max(augmented.shape)
                    close(label+" relative cutoff", cutoff, grid["grid_relative_cutoff"][index], atol=0., rtol=0.)
                    rank = int(np.count_nonzero(singular>cutoff*singular[0]))
                    check(label+" rank", rank == int(grid["grid_rank"][index]) == train.shape[1])
                    fit_diagnostics.append({"seed": seed, "graph": graph, "representation": name,
                        "lambda": lam, "precast_stationarity": stationary,
                        "maximum_weight": float(np.max(abs(w32))), "rank": rank,
                        "validation_mse": error, "train_mse32": train_mse,
                        "train_mse64": mse(d@w64, y),
                        "max_train_fp32_vs_precast_prediction": float(np.max(abs((train@w32).astype(np.float64)-d@w64)))})
                chosen = int(np.argmin(loss))
                check(prefix+" first validation argmin", chosen == int(candidate["selected_index"]) == row["selected_index"])
                check(prefix+" replay retains same first argmin", chosen == int(np.argmin(replay_loss)))
                close(prefix+" selected lambda", LAMBDAS[chosen], row["selected_lambda"], atol=0., rtol=0.)
                close(prefix+" selected validation MSE", loss[chosen], row["validation_mse"])
                close(prefix+" all validation MSE", loss, row["grid_validation_mse"])
                exact(prefix+" selected weights32", candidate["weights32"], grid["grid_weights32"][chosen])
                exact(prefix+" selected weights64", candidate["weights64"], grid["grid_weights64"][chosen])
                close(prefix+" selected max weight", np.max(abs(candidate["weights32"])), row["maximum_weight"])
                close(prefix+" selected stationarity", grid["grid_stationarity"][chosen], row["selected_stationarity"])
                close(prefix+" selected train MSE", grid["grid_train_mse"][chosen], row["train_mse"])
    recomputed, paired, all_errors = [], [], {}
    for row in fresh_result["records"]:
        seed, graph, name, distribution = (row[key] for key in ("seed", "graph", "representation", "distribution"))
        label = f"{seed}_{distribution}_{graph}_{name}"
        candidate = candidates[(seed, graph, name)]
        states = unpack(fresh, f"fresh_v1/{seed}_{distribution}_{graph}_states.npz")
        source_data = unpack(fresh, f"fresh_v1/{seed}_{distribution}_data.npz")
        exact(label+" shared fresh queries", states["q32"], source_data["q32"])
        exact(label+" shared fresh targets", states["y64"], source_data["y64"])
        exact(label+" frozen graph", states["mask"], candidate["mask"])
        check(label+" query ownership", np.array_equal(source_data["x32"][:, -1, 4], states["q32"]))
        state = states["state32"]
        check(label+" finite probability", state.dtype == np.float32 and np.all(np.isfinite(state)) and state.min() >= -1e-7 and np.max(abs(state.sum(1)-1)) <= 1e-4)
        features = represent(state, states["summary32"], name, candidate)
        prediction = design(features, states["q32"], candidate) @ candidate["weights32"]
        evidence_name = "fresh_v1/"+row["artifact"]
        evidence = unpack(fresh, evidence_name)
        check(label+" output artifact hash", sha(fresh[evidence_name]) == row["artifact_sha256"])
        prediction_audit(label+" fresh", prediction, evidence["prediction32"], design(features, states["q32"], candidate), candidate["weights32"])
        PREDICTION_DIFFS.append(float(np.max(abs(prediction-evidence["prediction32"]))))
        error = (evidence["prediction32"].astype(np.float64)-states["y64"])**2
        exact(label+" squared errors", error, evidence["squared_error64"])
        metric = check_statistics(label+" MSE summary", error, row["mse_summary"])
        a = float(error[states["q32"]<0].mean())
        b = float(error[states["q32"]>0].mean())
        for key, value in (("mse", error.mean()), ("query_minus_mse", a), ("query_plus_mse", b), ("zero_predictor_mse", np.mean(states["y64"]**2))):
            close(label+":"+key, value, row[key])
        recomputed.append({"seed": seed, "distribution": distribution, "graph": graph,
            "representation": name, "mse": metric["mean"], "A_mse": a, "B_mse": b,
            "zero_mse": row["zero_predictor_mse"], "max_selected_weight": float(np.max(abs(candidate["weights32"])))})
        all_errors[(seed, distribution, graph, name)] = error
    for row in fresh_result["paired_differences"]:
        prefix = (row["seed"], row["distribution"], row["graph"])
        other = row["difference"].removeprefix("state28_minus_")
        delta = all_errors[prefix+("state28",)]-all_errors[prefix+(other,)]
        metric = check_statistics(str(prefix)+row["difference"], delta, row)
        paired.append({key: row[key] for key in ("seed", "distribution", "graph", "difference")} | metric)
    check("fresh record unique coverage", len(all_errors) == 96)
    summary = []
    for distribution in ("id", "ood"):
        for graph in GRAPHS:
            for name in REPRESENTATIONS:
                selected = [r for r in recomputed if r["distribution"] == distribution and r["graph"] == graph and r["representation"] == name]
                summary.append({"distribution": distribution, "graph": graph, "representation": name,
                    **{key: float(np.mean([r[key] for r in selected])) for key in ("mse", "A_mse", "B_mse", "zero_mse")}})
    receipts = {"fit_inner": get_json(fit, "fit_v1/EXECUTION_RECEIPT.json"),
        "fit_outer": get_json(fit, "fit_v1_outer_receipt.json"),
        "fresh_inner": get_json(fresh, "fresh_v1/EXECUTION_RECEIPT.json"),
        "fresh_outer": get_json(fresh, "fresh_v1_outer_receipt.json")}
    check("fit declared counts", fit_result["counts"] == {"forward_calls": 39, "forward_episodes": 2424, "head_fits": 336})
    check("fresh declared counts", fresh_result["counts"] == {"forward_calls": 24, "forward_episodes": 24576, "head_fits": 0})
    check("fresh zero fits", fresh_result["fit_calls"] == 0)
    result = {"generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "status": "pass" if all(row["passed"] for row in CHECKS) else "mismatch",
        "scope": "Stored evidence replay only: no model forward, no refit, no original experiment imports, no candidate edits",
        "archive_sha256": {p.name: sha(p.read_bytes()) for p in (fit_path, fresh_path)},
        "candidate_seal_sha256": sha(fit["fit_v1/CANDIDATES_SEAL.json"]),
        "original_upstream_commit": source_manifest["base"]["upstream_commit"],
        "original_source_state_probe_sha256": source_manifest["local"]["state_probe.py"],
        "audit_script_sha256": sha(Path(__file__).read_bytes()),
        "counts": {"checks": len(CHECKS), "failures": sum(not row["passed"] for row in CHECKS),
            "stored_ridge_solutions": len(fit_diagnostics), "selected_candidates": len(candidates),
            "fresh_scores": len(recomputed), "paired_differences": len(paired), "refits": 0, "model_forward_calls": 0},
        "max_fresh_prediction_difference": max(PREDICTION_DIFFS),
        "arithmetic_replay": ARITHMETIC,
        "bitwise_prediction_mismatch_counts": {"validation": sum(not r["bitwise_identical"] for r in ARITHMETIC if r["prediction"].endswith(" validation")), "fresh": sum(not r["bitwise_identical"] for r in ARITHMETIC if r["prediction"].endswith(" fresh"))},
        "max_precast_stationarity": max(r["precast_stationarity"] for r in fit_diagnostics),
        "max_any_ridge_weight": max(r["maximum_weight"] for r in fit_diagnostics),
        "max_selected_weight": max(r["max_selected_weight"] for r in recomputed),
        "original_receipts": receipts, "group_means_three_templates": summary,
        "fresh_records": recomputed, "paired_differences": paired, "fit_diagnostics": fit_diagnostics,
        "checks": CHECKS, "failures": [row for row in CHECKS if not row["passed"]],
        "audit_wall_seconds": time.perf_counter()-started,
        "audit_cpu_seconds": time.process_time(), "audit_peak_rss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}
    output = args.output / "STATE_PROBE_AUDIT.json"
    output.write_text(json.dumps(result, indent=2, allow_nan=False)+"\n")
    print(json.dumps({key: result[key] for key in ("status", "counts", "max_fresh_prediction_difference", "max_precast_stationarity", "max_any_ridge_weight", "max_selected_weight", "archive_sha256")}))
    print(json.dumps(summary, indent=2))
    print(json.dumps(result["failures"][:12], indent=2))
    return 0 if result["status"] == "pass" else 1


if __name__ == "__main__":
    raise SystemExit(main())
