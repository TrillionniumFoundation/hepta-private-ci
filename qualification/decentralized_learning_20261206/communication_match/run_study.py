"""Refit cached hidden candidates at each message stride, then freeze before fresh use."""

import argparse
from datetime import datetime, timezone
import hashlib
import importlib.util
import json
from pathlib import Path
import platform
import re
import resource
import sys
import time
import traceback

import numpy as np
import scipy

HERE = Path(__file__).resolve().parent
PARENT = HERE.parent / "ingress_edit"
SEEDS = (65201, 65203, 65209, 65311, 65317, 65323)
FRESH_ID = (197201, 197203, 197209, 197311, 197317, 197323)
FRESH_OOD = (207201, 207203, 207209, 207311, 207317, 207323)
STRIDES = (1, 2, 4, 8)
METHODS = ("program16", "random16", "adjoint16")
ARMS = ("stride1_frozen_head", "budget_frozen_head", "budget_program16",
        "budget_random16", "budget_adjoint16")
TOLERANCE = 0.005


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def write_json(path, value):
    Path(path).write_text(json.dumps(value, indent=2, allow_nan=False) + "\n")


def source_identity():
    return {name: sha(HERE / name) for name in ("run_study.py", "PROTOCOL.md", "PARENT.json")}


def load_arrays(path):
    with np.load(path, allow_pickle=False) as archive:
        return {key: archive[key] for key in archive.files}


def record_file(output, name, arrays):
    started = time.perf_counter()
    with (output / name).open("xb") as handle:
        np.savez_compressed(handle, **arrays)
    return {"artifact": name, "sha256": sha(output / name),
            "artifact_write_wall_seconds": time.perf_counter() - started}


def parent_check(folder, pins):
    for name, expected in pins["parent_fit_files"].items():
        if sha(folder / name) != expected:
            raise ValueError("parent fit identity changed: " + name)
    for name, expected in json.loads((folder / "CANDIDATES.json").read_text()).items():
        if Path(name).name != name or sha(folder / name) != expected:
            raise ValueError("parent candidate identity changed: " + name)
    if sha(folder.parent / (folder.name + ".tar.gz")) != pins["parent_archive_sha256"]:
        raise ValueError("published parent archive identity changed")
    if not json.loads((folder / "FIT.json").read_text())["complete"]:
        raise ValueError("incomplete parent fit")


def calibrate(engine, model, cached, baseline, development, stride):
    started, cpu = time.perf_counter(), time.process_time()
    before = engine.COUNTS.copy()
    center, scale = baseline["center32"], baseline["scale32"]
    for key in ("center32", "scale32"):
        if cached[key].dtype != np.float32 or cached[key].tobytes() != baseline[key].tobytes():
            raise ValueError("original frozen normalizer changed")
    params = {k.removeprefix("param_"): v for k, v in cached.items() if k.startswith("param_")}
    if any(v.dtype != np.float32 or not np.all(np.isfinite(v)) for v in params.values()):
        raise ValueError("cached hidden parameters are not finite FP32")
    x, y, xv, yv = (development[k] for k in ("x", "y", "xv", "yv"))
    if x.shape != (128, 40, 5) or xv.shape != (64, 40, 5):
        raise ValueError("development row shape changed")
    train = engine.forward32(model, params, x, stride=stride)
    valid = engine.forward32(model, params, xv, stride=stride)
    dt = engine.design(train["features"], x[:, -1, 4], center, scale)
    dv = engine.design(valid["features"], xv[:, -1, 4], center, scale)
    if dt.dtype != np.float32 or dv.dtype != np.float32:
        raise ArithmeticError("design must be constructed in FP32 before casting")
    d64 = dt.astype(np.float64)
    w64, solved = engine.fit_head(d64, y)
    w32 = w64.astype(np.float32)
    pt, pv = dt @ w32, dv @ w32
    if not np.all(np.isfinite(w32)) or not all(np.all(np.isfinite(v)) for v in (pt, pv)):
        raise ArithmeticError("nonfinite deployed head or prediction")
    penalty = np.array([1., 1., 1., 0., 1., 1., 1., 0.])
    deployed_normal = d64.T @ (d64 @ w32.astype(np.float64) - y) + len(y) * engine.RIDGE * penalty * w32
    row = {**engine.metrics(pv, yv, xv[:, -1, 4]), "head64": solved,
           "deployed_stationarity": float(np.max(abs(deployed_normal)) / (1 + np.max(abs(d64.T @ y)))),
           "train_metrics": engine.metrics(pt, y, x[:, -1, 4]),
           "state_invariants": {name: {k: run[k] for k in ("mass_error", "minimum_state")}
                                for name, run in (("train", train), ("validation", valid))},
           "counts": {k: engine.COUNTS[k] - before[k] for k in before},
           "numerical_wall_seconds": time.perf_counter() - started,
           "numerical_cpu_seconds": time.process_time() - cpu}
    arrays = {"theta": cached["theta"], "center32": center, "scale32": scale,
              "weights64": w64, "weights32": w32, "train_features32": train["features"],
              "validation_features32": valid["features"], "train_design32": dt,
              "validation_design32": dv, "train_prediction32": pt,
              "train_prediction64": d64 @ w64, "validation_prediction32": pv,
              "validation_prediction64": dv.astype(np.float64) @ w64,
              **{"param_" + k: v for k, v in params.items()}}
    return row, arrays


def fit(args, engine, model):
    rows, selected = [], []
    for slot, seed in enumerate(SEEDS):
        baseline = load_arrays(args.parent_fit / f"{seed}_frozen.npz")
        development = load_arrays(args.parent_fit / f"{seed}_development.npz")
        record_file(args.output, f"{seed}_development.npz", development)
        for stride_slot, stride in enumerate(STRIDES):
            method_order = METHODS[(slot + stride_slot) % 3:] + METHODS[:(slot + stride_slot) % 3]
            initial = None
            for method, count in (("frozen", 1), *((m, 16) for m in method_order)):
                best, eligible, before = initial, 0, engine.COUNTS.copy()
                wall, cpu = time.perf_counter(), time.process_time()
                for index in range(count):
                    filename = f"{seed}_frozen.npz" if method == "frozen" else f"{seed}_{method}_{index:02d}.npz"
                    cached = load_arrays(args.parent_fit / filename)
                    row, arrays = calibrate(engine, model, cached, baseline, development, stride)
                    row.update(seed=seed, stride=stride, method=method,
                               index=-1 if method == "frozen" else index,
                               parent_artifact=filename, parent_sha256=sha(args.parent_fit / filename),
                               theta=cached["theta"].tolist(),
                               **record_file(args.output, f"s{stride}_{filename}", arrays))
                    row["retention_eligible"] = initial is None or row["b_mse"] <= initial["b_mse"] + TOLERANCE
                    eligible += int(row["retention_eligible"])
                    if best is None or (row["retention_eligible"] and row["mse"] < best["mse"]):
                        best = row
                    rows.append(row)
                    write_json(args.output / "CALIBRATION.json", {"rows": rows, "complete": False})
                if method == "frozen":
                    initial = best
                selected.append({"seed": seed, "stride": stride, "method": method,
                                 "selected_index": best["index"], "selected_artifact": best["artifact"],
                                 "selected_sha256": best["sha256"], "candidate_count": count,
                                 "eligible_cached_candidates": eligible,
                                 "baseline_b_validation_mse": initial["b_mse"],
                                 "validation": {k: best[k] for k in ("mse", "a_mse", "b_mse")},
                                 "counts": {k: engine.COUNTS[k] - before[k] for k in before},
                                 "wall_seconds": time.perf_counter() - wall,
                                 "cpu_seconds": time.process_time() - cpu})
            write_json(args.output / "FIT.json", {"selected": selected, "complete": False, "fresh_access": False})
            print(json.dumps({"seed": seed, "stride": stride, "calibrated_candidates": 49}), flush=True)
    if len(rows) != 1176 or len(selected) != 96 or engine.COUNTS["head_fits"] != 1176:
        raise ArithmeticError("calibration count differs")
    if engine.COUNTS["forward32"] != 2352 or engine.COUNTS["episodes32"] != 225792:
        raise ArithmeticError("calibration forward count differs")
    write_json(args.output / "CALIBRATION.json", {"rows": rows, "complete": True})
    write_json(args.output / "FIT.json", {"selected": selected, "complete": True,
                                        "counts": engine.COUNTS, "fresh_access": False})


def check_fit(args):
    if not re.fullmatch("[0-9a-f]{40}", args.fit_commit) or not re.fullmatch("[0-9a-f]{64}", args.fit_manifest_sha256):
        raise ValueError("independently published fit commit and manifest hash required")
    if sha(args.fit / "CANDIDATES.json") != args.fit_manifest_sha256:
        raise ValueError("fit manifest differs from independent publication pin")
    for name, expected in json.loads((args.fit / "CANDIDATES.json").read_text()).items():
        if Path(name).name != name or sha(args.fit / name) != expected:
            raise ValueError("frozen calibration changed: " + name)
    if json.loads((args.fit / "SOURCE.json").read_text())["files"] != source_identity():
        raise ValueError("study source changed since calibration")
    result = json.loads((args.fit / "FIT.json").read_text())
    if not result["complete"] or len(result["selected"]) != 96:
        raise ValueError("incomplete calibration")
    return result


def evaluate(args, engine, model, data):
    frozen = check_fit(args)
    selected = {(r["seed"], r["stride"], r["method"]): r for r in frozen["selected"]}
    rows = []
    for slot, seed in enumerate(SEEDS):
        for distribution, fresh_seed, amplitude in (("id", FRESH_ID[slot], 1.), ("ood", FRESH_OOD[slot], 1.5)):
            x, y = data(fresh_seed, 1024)
            x[:, :, [0, 2]] *= amplitude
            y *= amplitude
            record_file(args.output, f"{seed}_{distribution}_data.npz", {"x": x, "y": y})
            for stride in STRIDES:
                choices = [selected[(seed, 1, "frozen")], selected[(seed, stride, "frozen")]]
                choices += [selected[(seed, stride, method)] for method in METHODS]
                for arm, choice in zip(ARMS, choices, strict=True):
                    wall, cpu = time.perf_counter(), time.process_time()
                    z = load_arrays(args.fit / choice["selected_artifact"])
                    params = {k.removeprefix("param_"): v for k, v in z.items() if k.startswith("param_")}
                    run = engine.forward32(model, params, x, stride=stride)
                    design = engine.design(run["features"], x[:, -1, 4], z["center32"], z["scale32"])
                    prediction = design @ z["weights32"]
                    if design.dtype != np.float32 or prediction.dtype != np.float32 or not np.all(np.isfinite(prediction)):
                        raise ArithmeticError("fresh inference is not finite FP32")
                    row = {"seed": seed, "fresh_seed": fresh_seed, "distribution": distribution,
                           "stride": stride, "arm": arm, "selected_artifact": choice["selected_artifact"],
                           "selected_index": choice["selected_index"], "head_calibration_stride": choice["stride"],
                           **engine.metrics(prediction, y, x[:, -1, 4]),
                           "mass_error": run["mass_error"], "minimum_state": run["minimum_state"],
                           "logical_cross_payload_bytes_per_episode": 24 * ((40 + stride - 1) // stride),
                           "forward32_calls": 1, "forward32_episodes": len(x),
                           "numerical_wall_seconds": time.perf_counter() - wall,
                           "numerical_cpu_seconds": time.process_time() - cpu,
                           **record_file(args.output, f"{seed}_{distribution}_s{stride}_{arm}.npz",
                                         {"features32": run["features"], "design32": design,
                                          "prediction32": prediction, "query32": x[:, -1, 4].astype(np.float32),
                                          "target64": y})}
                    rows.append(row)
                write_json(args.output / "EVALUATION.json", {"rows": rows, "complete": False})
            print(json.dumps({"seed": seed, "distribution": distribution, "fresh_rows": 20}), flush=True)
    if len(rows) != 240 or engine.COUNTS["forward32"] != 240 or engine.COUNTS["episodes32"] != 245760:
        raise ArithmeticError("fresh evaluation count differs")
    if engine.COUNTS["head_fits"] != 0:
        raise ArithmeticError("fresh evaluation fitted a head")
    check_fit(args)
    write_json(args.output / "EVALUATION.json", {"rows": rows, "complete": True,
               "fit_commit": args.fit_commit, "fit_manifest_sha256": args.fit_manifest_sha256,
               "counts": engine.COUNTS, "fresh_used_for_selection": False})


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("phase", choices=("fit", "evaluate"))
    for name in ("upstream", "parent-fit", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--source-commit", required=True)
    parser.add_argument("--fit", type=Path)
    parser.add_argument("--fit-commit", default="")
    parser.add_argument("--fit-manifest-sha256", default="")
    args = parser.parse_args()
    if not re.fullmatch("[0-9a-f]{40}", args.source_commit):
        raise ValueError("published study source commit required")
    args.output.mkdir(parents=True, exist_ok=False)
    wall, cpu, engine, status, error = time.perf_counter(), time.process_time(), None, "failed", None
    identities, pins = source_identity(), json.loads((HERE / "PARENT.json").read_text())
    write_json(args.output / "SOURCE.json", {"files": identities, "source_commit": args.source_commit,
               "phase": args.phase, "parent_fit_commit": pins["parent_fit_commit"],
               "started_utc": datetime.now(timezone.utc).isoformat(), "python": sys.version,
               "numpy": np.__version__, "scipy": scipy.__version__, "platform": platform.platform()})
    try:
        for name, expected in pins["parent_source_files"].items():
            if sha(PARENT / name) != expected:
                raise ValueError("parent source changed before import: " + name)
        parent_check(args.parent_fit, pins)
        spec = importlib.util.spec_from_file_location("communication_parent_engine", PARENT / "engine.py")
        engine = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(engine)
        _, model, _, data = engine.load_upstream(args.upstream, PARENT / "UPSTREAM.json")
        if args.phase == "fit":
            fit(args, engine, model)
        else:
            evaluate(args, engine, model, data)
        parent_check(args.parent_fit, pins)
        if source_identity() != identities or engine.COUNTS["backward"] or engine.COUNTS["forward64"]:
            raise ArithmeticError("source changed or unexpected adjoint/FP64 forward")
        status = "complete"
    except BaseException:
        error = traceback.format_exc()
        raise
    finally:
        write_json(args.output / "EXECUTION.json", {"status": status, "error": error,
                   "wall_seconds_after_imports": time.perf_counter() - wall,
                   "cpu_seconds_after_imports": time.process_time() - cpu,
                   "max_rss_platform_units": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                   "counts": engine.COUNTS if engine is not None else None,
                   "inherited_parent_costs": pins["parent_fit_execution"],
                   "hidden_candidates_generated": 0, "external_model_calls": 0, "gpu_used": False})
    if status == "complete":
        write_json(args.output / "CANDIDATES.json", {p.name: sha(p) for p in sorted(args.output.iterdir()) if p.is_file()})


if __name__ == "__main__":
    main()
