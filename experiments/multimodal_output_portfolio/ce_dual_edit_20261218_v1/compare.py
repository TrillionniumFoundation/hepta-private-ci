"""Frozen deterministic fixed-feature CE benchmark; no preparation-time fits."""
import argparse
import hashlib
from importlib.metadata import version
import io
import json
import math
import os
from pathlib import Path
import platform
import resource
import signal
import statistics
import struct
import sys
import time
from contextlib import redirect_stdout

METHODS = ("gradient", "primal_dense", "primal_woodbury", "dual")
THREAD_KEYS = ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS",
               "NUMEXPR_NUM_THREADS", "VECLIB_MAXIMUM_THREADS", "BLIS_NUM_THREADS")
LAMBDA, TOL, REPEATS = 0.25, 1e-8, 11
np = None


class BudgetExceeded(BaseException):
    pass


def budget_signal(signum, _frame):
    raise BudgetExceeded(f"resource signal {signum}")


def clean(value):
    if isinstance(value, dict):
        return {str(k): clean(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [clean(v) for v in value]
    if hasattr(value, "item"):
        return clean(value.item())
    if isinstance(value, float) and not math.isfinite(value):
        return {"nonfinite": repr(value)}
    return value


def write_json(path, value):
    temporary = path.with_suffix(path.suffix + ".tmp")
    with temporary.open("w") as stream:
        json.dump(clean(value), stream, sort_keys=True, allow_nan=False)
        stream.write("\n"); stream.flush(); os.fsync(stream.fileno())
    os.replace(temporary, path)


def append_json(path, value):
    with path.open("a") as stream:
        stream.write(json.dumps(clean(value), sort_keys=True, allow_nan=False) + "\n")
        stream.flush(); os.fsync(stream.fileno())


def vector_record(vector):
    if vector is None:
        return None
    values = [float(x) for x in vector]
    return {"values": values, "hex": [x.hex() for x in values],
            "ieee754_binary64_big_endian_hex": b"".join(struct.pack(">d", x) for x in values).hex()}


def make_case(n, eta):
    x = [[(((i + 1) * (j + 3) + i * i + 3 * j * j) % 127 - 63) / 128
          for j in range(64)] + [1.0] for i in range(n)]
    y = [((7 * i + 2) % 19 - 9) / 8 for i in range(n)]
    prior = [((5 * j + 3) % 17 - 8) / 256 for j in range(65)]
    return {"id": f"n{n}_eta{eta:g}", "n": n, "d": 65, "eta": eta,
            "lambda": LAMBDA, "X": np.array(x, dtype=np.float64),
            "y": np.array(y, dtype=np.float64), "p": np.array(prior, dtype=np.float64)}


def primal_value(case, theta):
    residual = case["X"] @ theta - case["y"]
    eta, lam, delta = case["eta"], case["lambda"], theta - case["p"]
    value = float(np.mean((np.expm1(eta * residual) - eta * residual) / eta**2) + lam * np.dot(delta, delta) / 2)
    if not math.isfinite(value):
        raise FloatingPointError("nonfinite primal objective")
    return value


def primal(case, theta):
    x, y, p, eta, lam, n = (case[k] for k in ("X", "y", "p", "eta", "lambda", "n"))
    residual = x @ theta - y
    em1 = np.expm1(eta * residual)
    objective = float(np.mean((em1 - eta * residual) / eta**2) + lam * np.dot(theta - p, theta - p) / 2)
    gradient = x.T @ (em1 / eta) / n + lam * (theta - p)
    if not math.isfinite(objective) or not bool(np.isfinite(gradient).all()):
        raise FloatingPointError("nonfinite primal state")
    return objective, gradient, em1 / eta, residual


def dual_value(case, v, r0):
    eta, lam, n, x = (case[k] for k in ("eta", "lambda", "n", "X"))
    if not bool(np.all(1 + eta * v > 0)):
        raise FloatingPointError("dual open-domain violation")
    conjugate = ((1 + eta * v) * np.log1p(eta * v) - eta * v) / eta**2
    xtv = x.T @ v
    value = float(np.mean(v * r0 - conjugate) - np.dot(xtv, xtv) / (2 * lam * n**2))
    if not math.isfinite(value):
        raise FloatingPointError("nonfinite dual objective")
    return value


def fit(case, method):
    start_wall, start_cpu = time.perf_counter(), time.process_time()
    trace, solves, accepted, theta, v = [], 0, 0, case["p"].copy(), None
    status, error, final_objective, final_norm = "unstarted", None, None, None
    prep_wall = prep_cpu = None
    try:
        x, p, eta, lam, n = (case[k] for k in ("X", "p", "eta", "lambda", "n"))
        r0 = x @ p - case["y"] if method == "dual" else None
        gram = x @ x.T if method in ("primal_woodbury", "dual") else None
        eye = np.eye(case["d"]) if method == "primal_dense" else None
        if method == "dual":
            v = np.zeros(n)
        prep_wall, prep_cpu = time.perf_counter() - start_wall, time.process_time() - start_cpu
        limit = 500 if method == "gradient" else 80
        with np.errstate(over="raise", divide="raise", invalid="raise", under="ignore"):
            for iteration in range(limit + 1):
                if method == "dual":
                    theta = p - x.T @ v / (lam * n)
                objective, gradient, induced_v, residual = primal(case, theta)
                if method != "dual":
                    v = induced_v
                norm = float(np.linalg.norm(gradient))
                final_objective, final_norm = objective, norm
                search_value = -dual_value(case, v, r0) if method == "dual" else objective
                row = {"iteration": iteration, "primal_objective": objective, "primal_gradient_l2": norm,
                       "search_value": search_value, "accepted_step": None, "line_search_trials": 0}
                trace.append(row)
                if norm <= TOL:
                    status = "converged"; break
                if iteration == limit:
                    status = "iteration_limit"; break
                if method == "gradient":
                    direction, search_gradient = -gradient, gradient
                elif method == "primal_dense":
                    hessian = x.T @ (np.exp(eta * residual)[:, None] * x) / n + lam * eye
                    solves += 1
                    direction, search_gradient = -np.linalg.solve(hessian, gradient), gradient
                elif method == "primal_woodbury":
                    matrix = np.diag(n / np.exp(eta * residual)) + gram / lam
                    solves += 1
                    direction = -gradient / lam + x.T @ np.linalg.solve(matrix, x @ gradient) / lam**2
                    search_gradient = gradient
                else:
                    search_gradient = (np.log1p(eta * v) / eta - r0) / n + gram @ v / (lam * n**2)
                    hessian = np.diag(1 / (n * (1 + eta * v))) + gram / (lam * n**2)
                    solves += 1
                    direction = -np.linalg.solve(hessian, search_gradient)
                slope = float(np.dot(search_gradient, direction))
                row.update(slope=slope, direction_l2=float(np.linalg.norm(direction)))
                if not math.isfinite(slope) or slope >= 0:
                    status = "non_descent_direction"; break
                for halving in range(61):
                    step = 2.0**(-halving)
                    candidate = (v if method == "dual" else theta) + step * direction
                    row["line_search_trials"] += 1
                    try:
                        candidate_value = -dual_value(case, candidate, r0) if method == "dual" else primal_value(case, candidate)
                    except FloatingPointError:
                        continue
                    if candidate_value <= search_value + 1e-4 * step * slope:
                        if method == "dual":
                            v, theta = candidate, p - x.T @ candidate / (lam * n)
                        else:
                            theta, v = candidate, None
                        final_objective = final_norm = None
                        row["accepted_step"] = step; accepted += 1
                        break
                else:
                    status = "line_search_failed"; break
    except BudgetExceeded as exc:
        status, error = "budget_exceeded", str(exc)
    except Exception as exc:
        status, error = "exception", f"{type(exc).__name__}: {exc}"
    duration_wall, duration_cpu = time.perf_counter() - start_wall, time.process_time() - start_cpu
    return {"method": method, "status": status, "error": error, "trace": trace,
            "accepted_steps": accepted, "linear_solves": solves, "objective": final_objective,
            "gradient_l2": final_norm, "theta": theta, "v": v,
            "wall_seconds": duration_wall, "process_cpu_seconds": duration_cpu,
            "preparation_wall_seconds": prep_wall, "preparation_process_cpu_seconds": prep_cpu,
            "gram_prepared_inside_fit": method in ("primal_woodbury", "dual")}


def distribution(values):
    return {"count": len(values), "min": min(values), "median": statistics.median(values), "max": max(values)} if values else None


def summaries(cases, fits, starts):
    result = {}
    for case in cases:
        groups = {method: [f for f in fits if f["case"] == case["id"] and f["method"] == method] for method in METHODS}
        item = {"methods": {}, "pairwise": {}}
        for method, group in groups.items():
            begun = sum(s["case"] == case["id"] and s["method"] == method for s in starts)
            item["methods"][method] = {"planned": REPEATS, "attempted": begun, "completed": len(group),
                "unfinished_attempts": begun - len(group),
                "statuses": {status: sum(f["status"] == status for f in group) for status in sorted({f["status"] for f in group})},
                "validated": sum(bool(f.get("validated", False)) for f in group),
                **{key: distribution([f[key] for f in group]) for key in
                   ("wall_seconds", "process_cpu_seconds", "accepted_steps", "linear_solves")}}
        eligible = lambda methods: all(len(groups[m]) == REPEATS and all(f.get("validated", False) for f in groups[m]) for m in methods)
        for clock in ("wall_seconds", "process_cpu_seconds"):
            baselines = {m: m for m in METHODS[:-1]}
            if eligible(("dual", "primal_dense", "primal_woodbury")):
                baselines["faster_primal"] = min(("primal_dense", "primal_woodbury"), key=lambda m: statistics.median(f[clock] for f in groups[m]))
            for label in ("gradient", "primal_dense", "primal_woodbury", "faster_primal"):
                baseline = baselines.get(label)
                ready = baseline is not None and eligible(("dual", baseline))
                pairs = list(zip(groups["dual"], groups[baseline])) if ready else []
                ready = ready and all(a[clock] > 0 and b[clock] > 0 for a, b in pairs)
                ratios = [a[clock] / b[clock] for a, b in pairs] if ready else None
                item["pairwise"][f"dual_over_{label}_{clock}"] = {"eligible": ready, "baseline": baseline,
                    "definition": "paired dual time / baseline time", "all_repetition_ratios": ratios,
                    "summary": distribution(ratios) if ratios is not None else None}
        result[case["id"]] = item
    return result


def main(output):
    global np
    start_wall, start_cpu = time.perf_counter(), time.process_time()
    source = Path(__file__).resolve().parent
    manifest = json.loads((source / "SOURCE_MANIFEST.json").read_text())
    for name, expected in manifest["sha256"].items():
        if hashlib.sha256((source / name).read_bytes()).hexdigest() != expected:
            raise RuntimeError(f"source hash mismatch: {name}")
    output.mkdir(parents=True, exist_ok=False)
    write_json(output / "run_started.json", {"manifest": manifest, "planned_fits": 264, "argv": sys.argv})
    if not sys.platform.startswith("linux"):
        raise RuntimeError("frozen resource contract requires Linux")
    for key in THREAD_KEYS:
        os.environ[key] = "1"
    affinity = os.sched_getaffinity(0); os.sched_setaffinity(0, {min(affinity)})
    resource.setrlimit(resource.RLIMIT_AS, (512 * 1024**2, 512 * 1024**2))
    resource.setrlimit(resource.RLIMIT_CPU, (59, 60))
    signal.signal(signal.SIGXCPU, budget_signal); signal.signal(signal.SIGALRM, budget_signal); signal.alarm(89)
    import numpy as np
    numpy_config = io.StringIO()
    with redirect_stdout(numpy_config):
        np.show_config()
    environment = {"python": sys.version, "numpy": np.__version__, "mpmath_distribution_version": version("mpmath"),
        "numpy_configuration": numpy_config.getvalue(), "platform": platform.platform(),
        "thread_environment": {k: os.environ[k] for k in THREAD_KEYS}, "cpu_affinity": sorted(os.sched_getaffinity(0)),
        "address_space_limit_bytes": 512 * 1024**2, "cpu_soft_hard_seconds": [59, 60], "wall_alarm_seconds": 89}
    write_json(output / "environment.json", environment)
    cases = [make_case(n, eta) for n in (1, 8, 64) for eta in (0.5, 1.0)]
    inputs = [{**{k: v for k, v in c.items() if k not in ("X", "y", "p")},
               "X": [vector_record(row) for row in c["X"]], "y": vector_record(c["y"]), "p": vector_record(c["p"])} for c in cases]
    write_json(output / "inputs.json", inputs)
    fits, references, abort, starts = [], {}, None, []
    try:
        for case in cases:
            for repeat in range(REPEATS):
                order = METHODS[repeat % 4:] + METHODS[:repeat % 4]
                for method in order:
                    identity = {"case": case["id"], "repeat": repeat, "method": method}
                    append_json(output / "attempts.jsonl", {"event": "started", **identity})
                    starts.append(identity)
                    record = fit(case, method); record.update(identity)
                    record["theta"], record["v"] = vector_record(record["theta"]), vector_record(record["v"])
                    bits = [None if record[k] is None else record[k]["ieee754_binary64_big_endian_hex"] for k in ("theta", "v")]
                    record["reference_id"] = hashlib.sha256(json.dumps([case["id"], bits]).encode()).hexdigest()
                    fits.append(record); append_json(output / "attempts.jsonl", {"event": "finished", "record": record})
                    if record["status"] == "budget_exceeded":
                        raise BudgetExceeded(record["error"])
            print(json.dumps({"case_completed": case["id"], "completed_fits": len(fits)}), flush=True)
        from reference import evaluate
        by_id = {c["id"]: c for c in cases}
        for record in fits:
            key = record["reference_id"]
            if key not in references:
                references[key] = evaluate(by_id[record["case"]], record["theta"], record["v"])
                append_json(output / "references.jsonl", {"id": key, "evaluation": references[key]})
            record["validated"] = bool(record["status"] == "converged" and references[key]["valid"])
    except BudgetExceeded as exc:
        abort = str(exc)
    except Exception as exc:
        abort = f"{type(exc).__name__}: {exc}"
    signal.alarm(0)
    result = {"planned_fits": 264, "attempted_fits": len(starts), "completed_fits": len(fits),
        "all_fits_attempted": len(starts) == 264, "all_fits_completed": len(fits) == 264,
        "all_attempts_validated": len(fits) == 264 and all(f.get("validated", False) for f in fits),
        "abort": abort, "inputs_sha256": hashlib.sha256((output / "inputs.json").read_bytes()).hexdigest(),
        "attempt_starts": starts, "fits": fits, "references": references, "summary": summaries(cases, fits, starts),
        "environment": environment,
        "whole_study": {"wall_seconds": time.perf_counter() - start_wall, "process_cpu_seconds": time.process_time() - start_cpu,
            "process_peak_rss_bytes": int(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss) * 1024,
            "measurement_endpoint": "before final summary serialization; external process receipt includes its final write"}}
    write_json(output / "results.json", result)
    write_json(output / "resources_after_results_write.json", {"wall_seconds": time.perf_counter() - start_wall,
        "process_cpu_seconds": time.process_time() - start_cpu,
        "process_peak_rss_bytes": int(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss) * 1024,
        "measurement_endpoint": "after full results.json write; external receipt covers final process exit"})
    print(json.dumps({k: result[k] for k in ("planned_fits", "completed_fits", "all_fits_attempted", "all_attempts_validated", "abort")}), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(); parser.add_argument("--output", type=Path, default=Path("results_v1"))
    main(parser.parse_args().output)
