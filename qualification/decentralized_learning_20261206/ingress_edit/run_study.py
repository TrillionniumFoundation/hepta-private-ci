"""Frozen fit then fresh-process evaluation; never overwrite an old attempt."""

import argparse
from datetime import datetime, timezone
import itertools
import json
from pathlib import Path
import platform
import resource
import sys
import time
import traceback

import numpy as np
import scipy

import engine as E

HERE = Path(__file__).resolve().parent
SEEDS = (65201, 65203, 65209, 65311, 65317, 65323)
FRESH_ID = (195201, 195203, 195209, 195311, 195317, 195323)
FRESH_OOD = (205201, 205203, 205209, 205311, 205317, 205323)
METHODS = ("program16", "random16", "adjoint16")
RETENTION_TOLERANCE = 0.005
SOURCE_FILES = ("engine.py", "run_study.py", "PROTOCOL.md", "UPSTREAM.json",
                "INDEPENDENT_DESIGN_REVIEW.md", "fetch_sources.py")


def source_identity():
    return {name: E.sha(HERE / name) for name in SOURCE_FILES}


def record_file(output, name, arrays):
    path = output / name
    np.savez_compressed(path, **arrays)
    return {"artifact": name, "sha256": E.sha(path)}


def check_source(fit):
    if json.loads((fit / "SOURCE.json").read_text())["files"] != source_identity():
        raise ValueError("study source changed after fit")
    for path, expected in json.loads((fit / "CANDIDATES.json").read_text()).items():
        if E.sha(fit / path) != expected:
            raise ValueError("frozen candidate changed: " + path)


def qualify_gradient(model, parent, data, center, scale):
    x, y = data(710003, 32)
    theta = np.array([4.0, 4.0, 6.0])
    objective, gradient = E.objective_gradient(model, parent, theta, x, y, center, scale, quantize=False)
    rows = []
    for axis in range(3):
        for step in (1e-3, 1e-4):
            values = []
            for sign in (-1, 1):
                trial = theta.copy()
                trial[axis] += sign * step
                params = E.edited_parameters(parent, trial, quantize=False)
                run = E.forward64(model, params, x)
                _, solved = E.fit_head(E.design(run["features"], x[:, -1, 4], center, scale), y)
                values.append(solved["objective"])
            finite = (values[1] - values[0]) / (2 * step)
            error = abs(finite - gradient[axis])
            rows.append({"axis": axis, "step": step, "analytic": float(gradient[axis]),
                         "finite_difference": finite, "absolute_error": float(error),
                         "passed": bool(error <= 1e-6 + 1e-3 * abs(finite))})
    return {"objective": objective, "checks": rows, "passed": all(row["passed"] for row in rows)}


def qualify_runtime(model, parent, x, output, seed):
    observations = x[:8].astype(np.float32)
    params = {k: v.astype(np.float32) for k, v in parent.items()}
    reference = model.forward(params, observations)
    E.COUNTS["reference_forward32"] += 1
    E.COUNTS["reference_episodes32"] += len(observations)
    actual = E.forward32(model, parent, observations)
    error = float(np.max(abs(reference["final_state"] - actual["state"])))
    arrays = {"reference_state32": reference["final_state"], "actual_state32": actual["state"]}
    rows = []
    for sender in (0, 1):
        changed = observations.copy()
        changed[:, :, 2 * sender] *= -1
        before = E.forward32(model, parent, observations, cut_source=sender)
        after = E.forward32(model, parent, changed, cut_source=sender)
        identical = np.array_equal(before["state"][:, 7], after["state"][:, 7])
        rows.append({"cut_source": sender, "sink_bitwise_invariant": identical})
        arrays[f"cut{sender}_before32"] = before["state"][:, 7]
        arrays[f"cut{sender}_after32"] = after["state"][:, 7]
    record = {"seed": seed, "maximum_reference_state_difference": error,
              "tolerance": 2e-5, "source_controls": rows,
              **record_file(output, f"{seed}_runtime_controls.npz", arrays)}
    E.write_json(output / f"{seed}_runtime_controls.json", record)
    if error > 2e-5 or not all(row["sink_bitwise_invariant"] for row in rows):
        raise ArithmeticError("runtime bridge or source isolation failed")


def fit(args, model64, model32, initialize, data):
    records, qualifications = [], []
    for slot, seed in enumerate(SEEDS):
        parent = E.parent_parameters(initialize, seed)
        x, y = data(seed, 128)
        xv, yv = data(seed + 10000, 64)
        qualify_runtime(model32, parent, x, args.output, seed)
        datasets = (x, y, xv, yv)
        initial = E.forward64(model64, parent, x)
        center, scale = E.normalizer(initial["features"], x[:, -1, 4])
        record_file(args.output, f"{seed}_development.npz", dict(x=x, y=y, xv=xv, yv=yv))
        qualified = qualify_gradient(model64, parent, data, center, scale)
        qualifications.append({"seed": seed, **qualified})
        E.write_json(args.output / "GRADIENT_QUALIFICATION.json", qualifications)
        if not qualified["passed"]:
            raise ArithmeticError("adjoint qualification failed before method comparison")
        theta0 = E.initial_theta(parent)
        baseline, arrays = E.candidate(model64, model32, parent, theta0, datasets, center, scale)
        baseline.update(seed=seed, method="frozen", index=-1,
                        **record_file(args.output, f"{seed}_frozen.npz", arrays))
        records.append(baseline)
        rotation = slot % len(METHODS)
        ordered = METHODS[rotation:] + METHODS[:rotation]
        for method in ordered:
            started, cpu = time.perf_counter(), time.process_time()
            before = E.COUNTS.copy()
            rng = np.random.default_rng(seed + 706000)
            program = list(itertools.product((2., 4., 8., 16.), (theta0[1], 4.), (0., 12.)))
            theta, moment, variance = theta0.copy(), np.zeros(3), np.zeros(3)
            candidates, best = [], baseline
            for index in range(16):
                if method == "program16":
                    theta = np.array(program[index])
                elif method == "random16":
                    theta = rng.uniform(E.LOWER, E.UPPER)
                else:
                    objective, gradient = E.objective_gradient(model64, parent, theta, x, y, center, scale, quantize=False)
                    moment = .9 * moment + .1 * gradient
                    variance = .999 * variance + .001 * gradient * gradient
                    step = moment / (1 - .9 ** (index + 1))
                    step /= np.sqrt(variance / (1 - .999 ** (index + 1))) + 1e-8
                    theta = np.clip(theta - step, E.LOWER, E.UPPER)
                row, arrays = E.candidate(model64, model32, parent, theta, datasets, center, scale)
                row.update(seed=seed, method=method, index=index,
                           retention_eligible=row["b_mse"] <= baseline["b_mse"] + RETENTION_TOLERANCE,
                           cumulative_wall_seconds=time.perf_counter() - started,
                           cumulative_cpu_seconds=time.process_time() - cpu,
                           **record_file(args.output, f"{seed}_{method}_{index:02d}.npz", arrays))
                if method == "adjoint16":
                    row.update(previous_objective=objective, previous_gradient=gradient.tolist())
                candidates.append(row)
                if row["retention_eligible"] and row["mse"] < best["mse"]:
                    best = row
                # Preserve every completed candidate if a later step fails.
                E.write_json(args.output / f"{seed}_{method}_trace.json", candidates)
            records.append({"seed": seed, "method": method, "selected_index": best["index"],
                            "selected_artifact": best["artifact"], "selected_sha256": best["sha256"],
                            "validation": {k: best[k] for k in ("mse", "a_mse", "b_mse")},
                            "candidate_count": len(candidates),
                            "counts": {k: E.COUNTS[k] - before[k] for k in before},
                            "wall_seconds": time.perf_counter() - started,
                            "cpu_seconds": time.process_time() - cpu})
        E.write_json(args.output / "FIT.json", {"records": records, "complete": len(records) == 4 * len(SEEDS),
                                              "counts": E.COUNTS, "fresh_access": False})
        print(json.dumps({"seed": seed, "fit_complete": True}), flush=True)
    E.write_json(args.output / "CANDIDATES.json", {
        p.name: E.sha(p) for p in sorted(args.output.iterdir())
        if p.is_file() and p.name != "CANDIDATES.json"})


def evaluate(args, model32, data):
    check_source(args.fit)
    fit_record = json.loads((args.fit / "FIT.json").read_text())
    if not fit_record["complete"] or len(args.fit_commit) != 40:
        raise ValueError("complete published fit identity required")
    rows = []
    for slot, seed in enumerate(SEEDS):
        for distribution, fresh_seed, amplitude in (("id", FRESH_ID[slot], 1.), ("ood", FRESH_OOD[slot], 1.5)):
            x, y = data(fresh_seed, 1024)
            x[:, :, [0, 2]] *= amplitude
            y *= amplitude
            record_file(args.output, f"{seed}_{distribution}_data.npz", dict(x=x, y=y))
            for selected in (r for r in fit_record["records"] if r["seed"] == seed):
                method = selected["method"]
                artifact = selected.get("selected_artifact", selected.get("artifact"))
                with np.load(args.fit / artifact, allow_pickle=False) as z:
                    arrays = {k: z[k] for k in z.files}
                params = {k.removeprefix("param_"): v for k, v in arrays.items() if k.startswith("param_")}
                for stride in (1, 2, 4, 8):
                    run = E.forward32(model32, params, x, stride=stride)
                    d = E.design(run["features"], x[:, -1, 4], arrays["center32"], arrays["scale32"])
                    prediction = d @ arrays["weights32"]
                    row = {"seed": seed, "distribution": distribution, "method": method,
                           "stride": stride, **E.metrics(prediction, y, x[:, -1, 4]),
                           "logical_cross_payload_bytes": 24 * ((40 + stride - 1) // stride),
                           "mass_error": run["mass_error"], "minimum_state": run["minimum_state"],
                           **record_file(args.output, f"{seed}_{distribution}_{method}_s{stride}.npz",
                                         dict(features32=run["features"], prediction32=prediction,
                                              query32=x[:, -1, 4].astype(np.float32), target64=y))}
                    rows.append(row)
            E.write_json(args.output / "EVALUATION.json", {"rows": rows, "complete": len(rows) == 32 * len(SEEDS),
                                                         "fit_commit": args.fit_commit, "counts": E.COUNTS})
        print(json.dumps({"seed": seed, "fresh_complete": True}), flush=True)
    check_source(args.fit)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("phase", choices=("fit", "evaluate"))
    parser.add_argument("--upstream", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--fit", type=Path)
    parser.add_argument("--fit-commit", default="")
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    start_wall, start_cpu = time.perf_counter(), time.process_time()
    E.write_json(args.output / "SOURCE.json", {"files": source_identity(),
        "started_utc": datetime.now(timezone.utc).isoformat(), "python": sys.version,
        "numpy": np.__version__, "scipy": scipy.__version__, "platform": platform.platform()})
    status, error = "failed", None
    try:
        model64, model32, initialize, data = E.load_upstream(args.upstream, HERE / "UPSTREAM.json")
        if args.phase == "fit":
            fit(args, model64, model32, initialize, data)
        else:
            evaluate(args, model32, data)
        status = "complete"
    except BaseException as exc:
        error = traceback.format_exc()
        raise
    finally:
        try:
            E.write_json(args.output / "EXECUTION.json", {"status": status, "error": error,
                "wall_seconds_after_imports": time.perf_counter() - start_wall,
                "cpu_seconds_after_imports": time.process_time() - start_cpu,
                "max_rss_platform_units": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                "counts": E.COUNTS, "external_model_calls": 0, "gpu_used": False})
        except BaseException as logging_error:
            if error is None:
                raise
            print("Primary failure retained above; receipt write also failed: " + repr(logging_error), file=sys.stderr)


if __name__ == "__main__":
    main()
