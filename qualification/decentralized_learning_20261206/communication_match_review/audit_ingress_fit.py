"""Independent stored-evidence audit; no experiment imports, solve, or forward.

Consumes only the declared fit directory, study sources, and pinned upstream
source files. It never opens fresh evaluation data. Baseline initializer and
development RNG data are independently reconstructed; no model is executed.
"""

import argparse
import csv
from datetime import datetime, timezone
import hashlib
import itertools
import json
from pathlib import Path
import time

import numpy as np

SEEDS = (65201, 65203, 65209, 65311, 65317, 65323)
METHODS = ("program16", "random16", "adjoint16")
LOWER, UPPER = np.array([.25, .25, 0.]), np.array([16., 16., 12.])
PENALTY = np.array([1., 1., 1., 0., 1., 1., 1., 0.])
RIDGE, RETENTION = 1e-6, .005
SOURCE_FREEZE = "4b5dc247e6e5eebe2e39fb84a876ed8f48a21012"
SOURCE_HASHES = {
    "engine.py": "02f9f4eb69e9320325087f6af39b449c4790f86a7bdea836ff68d8ba8bcf19cb",
    "run_study.py": "dabb2fde712cccd9f01c2325d85721f80cd3623606ba2ed4c6f4fd2187e5f5f4",
    "PROTOCOL.md": "ee5a7ea473770832351a3212272dde9db16f72545e2f670b41846be8de706965",
    "UPSTREAM.json": "5e769f0994f15592509ec7e97762c8f2bd0af1761fb0f2d70429522be1e29912",
    "INDEPENDENT_DESIGN_REVIEW.md": "c982d9a585f066f03345678dd589d6fefd055dc85bdca43179b898fe94aed80d",
    "fetch_sources.py": "6081d166c5cd4817f34f9948ff08800209d92dfa1b1ea630d444ea4ec97ffb3e",
}
CHECKS, ARITHMETIC, DIAGNOSTICS = [], [], []


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def js(path):
    return json.loads(Path(path).read_text())


def arrays(path):
    with np.load(path, allow_pickle=False) as z:
        return {k: z[k] for k in z.files}


def check(label, condition, **detail):
    CHECKS.append({"check": label, "passed": bool(condition), **detail})


def exact(label, actual, expected):
    a, b = np.asarray(actual), np.asarray(expected)
    same = a.shape == b.shape and np.array_equal(a, b)
    detail = {}
    if a.shape == b.shape and np.issubdtype(a.dtype, np.number):
        detail["maximum_absolute_difference"] = float(np.max(abs(a-b))) if a.size else 0.
    check(label, same, **detail)


def close(label, actual, expected, atol=1e-13, rtol=1e-10):
    a, b = np.asarray(actual), np.asarray(expected)
    check(label, a.shape == b.shape and np.allclose(a, b, atol=atol, rtol=rtol),
          atol=atol, rtol=rtol,
          maximum_absolute_difference=float(np.max(abs(a-b))) if a.shape == b.shape else None)


def design(features, query, center, scale):
    result = np.zeros((len(query), 8), dtype=features.dtype)
    for group, sign in enumerate((-1., 1.)):
        take = query == sign
        result[take, 4*group:4*group+3] = (features[take]-center[group])/scale[group]
        result[take, 4*group+3] = 1
    return result


def metrics(prediction, target, query):
    error = (prediction.astype(np.float64)-target)**2
    return {"mse": float(error.mean()), "a_mse": float(error[query == -1].mean()),
            "b_mse": float(error[query == 1].mean())}


def independent_development(seed, count):
    rng = np.random.default_rng(seed)
    a, b = rng.uniform(-1, 1, (2, count))
    query = rng.choice([-1., 1.], count)
    starts = rng.integers(14, 21, count)
    x = np.zeros((count, 40, 5))
    x[:, :4, 0], x[:, :4, 1] = a[:, None], 1.
    for j, start in enumerate(starts):
        x[j, start:start+4, 2], x[j, start:start+4, 3] = b[j], 1.
    x[:, 30:, 4] = query[:, None]
    return x, np.where(query < 0, a, b)


def independent_parent(seed):
    rng = np.random.default_rng(seed)
    p = {"input": rng.normal(0, 4, (8, 5)).astype(np.float32),
         "bias": np.linspace(-18, 18, 8).astype(np.float32),
         "recurrent": rng.normal(0, .3, (8, 24)).astype(np.float32),
         "readout": rng.normal(0, .1, 24).astype(np.float32),
         "offset": np.zeros(1, np.float32)}
    inputs = np.zeros((8, 5), np.float32)
    inputs[0, :2], inputs[1, 2:4], inputs[7, 4] = 1, 1, 1
    graph = np.eye(8, dtype=np.float32)
    graph[7, :2] = 1
    p["input"] *= inputs
    p["recurrent"] *= np.repeat(graph, 3, axis=1)
    p["readout"][:] = 0
    return p


def expected_parameters(parent, theta):
    p = {k: v.astype(np.float64) for k, v in parent.items()}
    p["input"][0, 0] = np.sign(parent["input"][0, 0])*theta[0]
    p["input"][1, 2] = np.sign(parent["input"][1, 2])*theta[1]
    p["bias"][:2] += theta[2]
    return {k: v.astype(np.float32) for k, v in p.items()}


def check_prediction(label, d, w, saved):
    # Both saved and local dot products must lie in the standard FP32 error
    # envelope around an FP64 dot of the exact stored FP32 factors.
    local = d @ w
    reference = d.astype(np.float64) @ w.astype(np.float64)
    absolute_products = abs(d.astype(np.float64)) @ abs(w.astype(np.float64))
    unit = np.finfo(np.float32).eps/2
    gamma = 8*unit/(1-8*unit)
    bound = gamma*absolute_products + 32*np.finfo(np.float64).eps*(1+absolute_products)
    saved_error, local_error = abs(saved.astype(np.float64)-reference), abs(local.astype(np.float64)-reference)
    check(label+" saved FP32 dot envelope", np.all(saved_error <= bound))
    check(label+" local FP32 dot envelope", np.all(local_error <= bound))
    ARITHMETIC.append({"artifact": label, "bitwise_identical": bool(np.array_equal(local, saved)),
        "maximum_prediction_difference": float(np.max(abs(local-saved))),
        "maximum_saved_error_to_fp64_dot": float(saved_error.max()),
        "maximum_bound": float(bound.max())})
    return local


def candidate(fit, row, parent, data, center, scale):
    label = row["artifact"]
    check(label+" hash", sha(fit/label) == row["sha256"])
    z = arrays(fit/label)
    q, qv = data["x"][:, -1, 4], data["xv"][:, -1, 4]
    exact(label+" theta", z["theta"], row["theta"])
    check(label+" theta bounds", np.all(z["theta"] >= LOWER) and np.all(z["theta"] <= UPPER))
    for name, shape, dtype in (("weights64", (8,), np.float64), ("weights32", (8,), np.float32),
            ("train_features64", (128, 3), np.float64), ("validation_features32", (64, 3), np.float32),
            ("validation_prediction32", (64,), np.float32), ("center32", (2, 3), np.float32),
            ("scale32", (2, 3), np.float32)):
        check(label+" "+name+" shape/type/finite", z[name].shape == shape and z[name].dtype == dtype and np.all(np.isfinite(z[name])))
    exact(label+" fixed center", z["center32"], center)
    exact(label+" fixed scale", z["scale32"], scale)
    expected = expected_parameters(parent, z["theta"])
    changed = 0
    for k, value in expected.items():
        exact(label+" allowed edit "+k, z["param_"+k], value)
        check(label+" param dtype "+k, z["param_"+k].dtype == np.float32)
        changed += int(np.count_nonzero(z["param_"+k] != parent[k]))
    check(label+" four-scalar maximum", changed <= 4)
    check(label+" changed count", changed == row["changed_hidden_scalars"])
    exact(label+" head cast", z["weights32"], z["weights64"].astype(np.float32))
    d = design(z["train_features64"], q, center, scale)
    w, y = z["weights64"], data["y"]
    error = d @ w-y
    stationarity = float(np.max(abs(d.T@error + len(y)*RIDGE*PENALTY*w))/(1+np.max(abs(d.T@y))))
    objective = .5*(float(error@error)/len(y)+RIDGE*float((PENALTY*w)@w))
    augmented = np.vstack([d, np.diag(np.sqrt(len(y)*RIDGE*PENALTY))])
    singular = np.linalg.svd(augmented, compute_uv=False)
    rank = int(np.count_nonzero(singular > singular[0]*np.finfo(np.float64).eps*max(augmented.shape)))
    check(label+" stationary ridge", stationarity <= 1e-7)
    close(label+" stored stationarity", stationarity, row["head"]["stationarity"])
    close(label+" stored objective", objective, row["head"]["objective"])
    close(label+" singular values", singular, row["head"]["singular_values"], atol=1e-10, rtol=1e-10)
    check(label+" full rank and stored rank", rank == 8 == row["head"]["rank"])
    dv = design(z["validation_features32"], qv, center, scale)
    local = check_prediction(label, dv, z["weights32"], z["validation_prediction32"])
    saved_metrics = metrics(z["validation_prediction32"], data["yv"], qv)
    for k, value in saved_metrics.items():
        exact(label+" saved prediction metric "+k, value, row[k])
    for key in ("drive_min", "drive_max", "saturation_fraction"):
        check(label+" diagnostic finite "+key, len(row[key]) == 3 and np.all(np.isfinite(row[key])))
    check(label+" drive range", np.all(np.array(row["drive_min"]) >= -30) and np.all(np.array(row["drive_max"]) <= 30) and np.all(np.array(row["drive_min"]) <= row["drive_max"]))
    check(label+" saturation range", np.all(np.array(row["saturation_fraction"]) >= 0) and np.all(np.array(row["saturation_fraction"]) <= 1))
    check(label+" nonnegative resource times", row["wall_seconds"] >= 0 and row["cpu_seconds"] >= 0)
    diagnostic = {"seed": row["seed"], "method": row["method"], "index": row["index"],
        "stationarity": stationarity, "rank": rank, "objective": objective,
        "training_mse64": float(np.mean(error**2)), "maximum_head_abs": float(np.max(abs(w))),
        "minimum_augmented_singular": float(singular[-1]), "condition_augmented": float(singular[0]/singular[-1]),
        "maximum_readout_feature_sensitivity": float(max(np.sum(abs(w[4*g:4*g+3]/scale[g])) for g in range(2))),
        "changed_hidden_scalars": changed, **saved_metrics,
        "local_replay_mse": metrics(local, data["yv"], qv)["mse"]}
    DIAGNOSTICS.append(diagnostic)
    return z, diagnostic


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--fit", type=Path, required=True)
    parser.add_argument("--sources", type=Path, required=True)
    parser.add_argument("--upstream", type=Path, required=True)
    parser.add_argument("--outer", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    started, cpu = time.perf_counter(), time.process_time()
    args.output.mkdir(parents=True, exist_ok=False)
    fit = args.fit
    seal, source, result, execution, outer = (js(p) for p in (fit/"CANDIDATES.json", fit/"SOURCE.json", fit/"FIT.json", fit/"EXECUTION.json", args.outer))
    check("source identity equals independently fixed freeze", source["files"] == SOURCE_HASHES)
    for name, expected in SOURCE_HASHES.items():
        check("source file "+name, sha(args.sources/name) == expected)
    upstream = js(args.sources/"UPSTREAM.json")
    check("upstream pinned commit", upstream["commit"] == "951e6f06b6b5a0595a3714df7767426f8e71c546")
    for row in upstream["files"]:
        content = (args.upstream/row["path"]).read_bytes()
        check("upstream sha256 "+row["path"], hashlib.sha256(content).hexdigest() == row["sha256"])
        check("upstream git blob "+row["path"], hashlib.sha1(b"blob "+str(len(content)).encode()+b"\0"+content).hexdigest() == row["git_blob"])
    check("seal has 333 expected files", len(seal) == 333)
    for name, expected in seal.items():
        check("sealed file "+name, Path(name).name == name and sha(fit/name) == expected)
    check("seal exact pre-receipt coverage", set(seal) == {p.name for p in fit.iterdir() if p.is_file()}-{"CANDIDATES.json", "EXECUTION.json"})
    check("fit complete and no declared fresh access", result["complete"] and result["fresh_access"] is False)
    check("fit record coverage", len(result["records"]) == 24 and {(r["seed"], r["method"]) for r in result["records"]} == set(itertools.product(SEEDS, ("frozen",)+METHODS)))
    qualification = js(fit/"GRADIENT_QUALIFICATION.json")
    check("qualification seed coverage", [r["seed"] for r in qualification] == list(SEEDS))
    fd_rows, runtime_rows, selected_rows = [], [], []
    for seedq in qualification:
        checks = seedq["checks"]
        check(str(seedq["seed"])+" FD axis/step coverage", len(checks) == 6 and {(r["axis"], r["step"]) for r in checks} == set(itertools.product(range(3), (1e-3, 1e-4))))
        for row in checks:
            error = abs(row["analytic"]-row["finite_difference"])
            exact(str(seedq["seed"])+" FD recorded error", error, row["absolute_error"])
            passed = error <= 1e-6+1e-3*abs(row["finite_difference"])
            check(str(seedq["seed"])+" FD declared gate", passed and row["passed"])
            fd_rows.append({"seed": seedq["seed"], **row})
        check(str(seedq["seed"])+" FD group passed", seedq["passed"] is True)
    for slot, seed in enumerate(SEEDS):
        rows = [r for r in result["records"] if r["seed"] == seed]
        rotation = slot % 3
        check(str(seed)+" method order", [r["method"] for r in rows] == ["frozen"]+list(METHODS[rotation:]+METHODS[:rotation]))
        baseline = rows[0]
        parent = independent_parent(seed)
        data = arrays(fit/f"{seed}_development.npz")
        for suffix, rng_seed, count in (("", seed, 128), ("v", seed+10000, 64)):
            xx, yy = independent_development(rng_seed, count)
            exact(str(seed)+" development x"+suffix, data["x"+suffix], xx)
            exact(str(seed)+" development y"+suffix, data["y"+suffix], yy)
        basez = arrays(fit/baseline["artifact"])
        theta0 = np.array([abs(parent["input"][0, 0]), abs(parent["input"][1, 2]), 0.], dtype=np.float64)
        exact(str(seed)+" baseline theta", basez["theta"], theta0)
        q = data["x"][:, -1, 4]
        groups = [basez["train_features64"][q == sign] for sign in (-1., 1.)]
        center = np.asarray([g.mean(0) for g in groups], dtype=np.float32)
        scale = np.asarray([np.maximum(g.std(0), 1e-6) for g in groups], dtype=np.float32)
        _, bd = candidate(fit, baseline, parent, data, center, scale)
        selected_rows.append({**bd, "selected_index": -1, "theta": theta0.tolist(), "wall_seconds": baseline["wall_seconds"]})
        runtime = js(fit/f"{seed}_runtime_controls.json")
        check(str(seed)+" runtime hash", sha(fit/runtime["artifact"]) == runtime["sha256"])
        z = arrays(fit/runtime["artifact"])
        reference, actual = z["reference_state32"], z["actual_state32"]
        check(str(seed)+" runtime shape/type", reference.shape == actual.shape == (8, 8, 28) and reference.dtype == actual.dtype == np.float32)
        delta = float(np.max(abs(reference-actual)))
        exact(str(seed)+" runtime recorded difference", delta, runtime["maximum_reference_state_difference"])
        check(str(seed)+" runtime fixed gate", runtime["tolerance"] == 2e-5 and delta <= 2e-5)
        check(str(seed)+" cut-source coverage", [r["cut_source"] for r in runtime["source_controls"]] == [0, 1])
        for cut in (0, 1):
            exact(str(seed)+f" cut{cut} sink bitwise isolation", z[f"cut{cut}_before32"], z[f"cut{cut}_after32"])
            check(str(seed)+f" cut{cut} recorded gate", runtime["source_controls"][cut]["sink_bitwise_invariant"] is True)
        for name, state in z.items():
            check(str(seed)+" runtime state invariant "+name, np.all(np.isfinite(state)) and float(state.min()) >= -1e-7 and float(np.max(abs(state.sum(-1)-1))) <= 1e-4)
        runtime_rows.append({"seed": seed, "maximum_state_difference": delta, "cut_sources": 2})
        for selected in rows[1:]:
            method = selected["method"]
            trace = js(fit/f"{seed}_{method}_trace.json")
            check(str(seed)+method+" sixteen candidates", len(trace) == selected["candidate_count"] == 16)
            program = list(itertools.product((2., 4., 8., 16.), (theta0[1], 4.), (0., 12.)))
            rng = np.random.default_rng(seed+706000)
            theta, moment, variance = theta0.copy(), np.zeros(3), np.zeros(3)
            best, bestd = baseline, bd
            previous_wall = previous_cpu = 0.
            for index, row in enumerate(trace):
                check(str(seed)+method+str(index)+" trace identity", row["seed"] == seed and row["method"] == method and row["index"] == index)
                if method == "program16":
                    theta = np.array(program[index])
                elif method == "random16":
                    theta = rng.uniform(LOWER, UPPER)
                else:
                    gradient = np.array(row["previous_gradient"])
                    check(str(seed)+method+str(index)+" stored gradient finite", gradient.shape == (3,) and np.all(np.isfinite(gradient)) and np.isfinite(row["previous_objective"]))
                    moment = .9*moment+.1*gradient
                    variance = .999*variance+.001*gradient*gradient
                    step = moment/(1-.9**(index+1))
                    step /= np.sqrt(variance/(1-.999**(index+1)))+1e-8
                    theta = np.clip(theta-step, LOWER, UPPER)
                exact(row["artifact"]+" candidate-generation recurrence", theta, row["theta"])
                _, diagnostic = candidate(fit, row, parent, data, center, scale)
                eligible = row["b_mse"] <= baseline["b_mse"]+RETENTION
                check(row["artifact"]+" retention decision", row["retention_eligible"] == eligible)
                if eligible and row["mse"] < best["mse"]:
                    best, bestd = row, diagnostic
                check(row["artifact"]+" cumulative resource monotonic", row["cumulative_wall_seconds"] >= previous_wall and row["cumulative_cpu_seconds"] >= previous_cpu)
                previous_wall, previous_cpu = row["cumulative_wall_seconds"], row["cumulative_cpu_seconds"]
            check(str(seed)+method+" exact first minimum selection", selected["selected_index"] == best["index"] and selected["selected_artifact"] == best["artifact"] and selected["selected_sha256"] == best["sha256"])
            for key in ("mse", "a_mse", "b_mse"):
                exact(str(seed)+method+" selected metric "+key, selected["validation"][key], best[key])
            is_adjoint = method == "adjoint16"
            expected_counts = {"forward64": 32 if is_adjoint else 16, "forward32": 16,
                "episodes64": 4096 if is_adjoint else 2048, "episodes32": 1024,
                "backward": 16 if is_adjoint else 0, "head_fits": 32 if is_adjoint else 16,
                "reference_forward32": 0, "reference_episodes32": 0}
            check(str(seed)+method+" counts", selected["counts"] == expected_counts)
            check(str(seed)+method+" inclusive resource times", selected["wall_seconds"] >= previous_wall and selected["cpu_seconds"] >= previous_cpu)
            selected_rows.append({**bestd, "method": method, "selected_index": best["index"], "theta": best["theta"], "wall_seconds": selected["wall_seconds"]})
    expected_counts = {"forward64": 474, "forward32": 324, "episodes64": 53184,
        "episodes32": 19056, "backward": 102, "head_fits": 468,
        "reference_forward32": 6, "reference_episodes32": 48}
    check("whole-process operation counts", result["counts"] == execution["counts"] == expected_counts)
    check("outer receipt source commit", outer["source_commit"] == SOURCE_FREEZE)
    check("successful inner and outer receipts", execution["status"] == "complete" and execution["error"] is None and outer["exit_code"] == 0)
    check("outer time contains inner time", outer["wall_seconds_including_imports"] >= execution["wall_seconds_after_imports"] >= 0)
    check("zero GPU/external calls", execution["gpu_used"] is False and execution["external_model_calls"] == 0)
    check("all 294 candidate/head artifacts audited", len(DIAGNOSTICS) == 294)
    summary = {"generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "status": "pass" if all(r["passed"] for r in CHECKS) else "mismatch",
        "scope": "Stored fit replay only; no model forward, no adjoint call, no head solve/refit, no fresh data read, no original experiment import.",
        "limitations": ["FD arithmetic and gate recomputed from stored analytic/finite values; separate +/- objective samples were not stored, so physical derivatives are not independently re-executed.",
            "Adam recurrence checked from stored gradients; their per-step physical derivatives are not independently re-executed.",
            "Runtime reference/cut states independently checked; model physical trajectories are not replayed.",
            "Candidate drive minima/maxima and saturation summaries have range checks only because full drive tapes were not stored.",
            "FP32 dot-envelope agreement is separately reported from bitwise equality.",
            "These are development selection metrics; no fresh generalization conclusion follows."],
        "source_freeze": SOURCE_FREEZE, "source_files": SOURCE_HASHES,
        "audit_script_sha256": sha(__file__), "candidate_seal_sha256": sha(fit/"CANDIDATES.json"),
        "fit_json_sha256": sha(fit/"FIT.json"), "outer_receipt_sha256": sha(args.outer),
        "counts": {"checks": len(CHECKS), "failures": sum(not c["passed"] for c in CHECKS),
            "stored_solutions": len(DIAGNOSTICS), "search_candidates": 288, "method_selections": 18,
            "fd_checks": len(fd_rows), "cut_controls": 12, "refits": 0, "model_forwards": 0, "fresh_access": False},
        "max_stationarity": max(d["stationarity"] for d in DIAGNOSTICS),
        "max_head_abs": max(d["maximum_head_abs"] for d in DIAGNOSTICS),
        "max_fd_absolute_error": max(r["absolute_error"] for r in fd_rows),
        "bitwise_prediction_mismatches": sum(not r["bitwise_identical"] for r in ARITHMETIC),
        "max_prediction_difference": max(r["maximum_prediction_difference"] for r in ARITHMETIC),
        "runtime_controls": runtime_rows, "gradient_checks": fd_rows,
        "selected": selected_rows, "candidate_diagnostics": DIAGNOSTICS, "prediction_arithmetic": ARITHMETIC,
        "execution": execution, "outer_execution": outer, "checks": CHECKS,
        "failures": [r for r in CHECKS if not r["passed"]],
        "audit_wall_seconds": time.perf_counter()-started, "audit_cpu_seconds": time.process_time()-cpu}
    (args.output/"INGRESS_FIT_AUDIT.json").write_text(json.dumps(summary, indent=2, allow_nan=False)+"\n")
    for name, rows in (("candidate_diagnostics.csv", DIAGNOSTICS), ("selected.csv", selected_rows), ("gradient_checks.csv", fd_rows)):
        with (args.output/name).open("w", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)
    print(json.dumps({k: summary[k] for k in ("status", "counts", "max_stationarity", "max_head_abs", "max_fd_absolute_error", "bitwise_prediction_mismatches", "max_prediction_difference")}))
    print(json.dumps(summary["failures"][:20], indent=2))
    return int(summary["status"] != "pass")


if __name__ == "__main__":
    raise SystemExit(main())
