"""Frozen-pool FP32 head calibration, followed by separate sealed evaluation."""

import argparse
from datetime import datetime, timezone
import importlib.util
import json
from pathlib import Path
import platform
import re
import resource
import shutil
import sys
import time
import traceback

import numpy as np

HERE = Path(__file__).resolve().parent
PARENT_SOURCE = HERE.parent / "ingress_edit"
PARENT_COMMIT = "5b6aec2971b1a75e3132296e32867f23453e79c4"
PARENT_SOURCE_COMMIT = "4b5dc247e6e5eebe2e39fb84a876ed8f48a21012"
PARENT_SEAL = "69a6526c0616442a11f01ecf8e311919a1c9fc56c58922b65c9a59b2c1a6c0ed"
PARENT_FIT = "aae7ca99a288fd8695447a74a3cde496597166846144571110fe9138f823551e"
PARENT_EXECUTION = "482909fae01e5891083c3c53f0bff143c6d7e4986aeec09128029aa3d83d6c93"
SEEDS = (65201, 65203, 65209, 65311, 65317, 65323)
ID_SEEDS = (196201, 196203, 196209, 196311, 196317, 196323)
OOD_SEEDS = (206201, 206203, 206209, 206311, 206317, 206323)
METHODS = ("program16", "random16", "adjoint16")
SOURCE_HASHES = {
    "engine.py": "02f9f4eb69e9320325087f6af39b449c4790f86a7bdea836ff68d8ba8bcf19cb",
    "run_study.py": "dabb2fde712cccd9f01c2325d85721f80cd3623606ba2ed4c6f4fd2187e5f5f4",
    "PROTOCOL.md": "ee5a7ea473770832351a3212272dde9db16f72545e2f670b41846be8de706965",
    "UPSTREAM.json": "5e769f0994f15592509ec7e97762c8f2bd0af1761fb0f2d70429522be1e29912",
    "INDEPENDENT_DESIGN_REVIEW.md": "c982d9a585f066f03345678dd589d6fefd055dc85bdca43179b898fe94aed80d",
    "fetch_sources.py": "6081d166c5cd4817f34f9948ff08800209d92dfa1b1ea630d444ea4ec97ffb3e",
}


def sha(path):
    import hashlib
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def read_json(path):
    return json.loads(Path(path).read_text())


def write_json(path, value):
    Path(path).write_text(json.dumps(value, indent=2, allow_nan=False)+"\n")


def load_arrays(path):
    with np.load(path, allow_pickle=False) as z:
        return {k: z[k] for k in z.files}


def save_arrays(output, name, arrays):
    path = output / name
    np.savez_compressed(path, **arrays)
    return {"artifact": name, "sha256": sha(path)}


def identity():
    return {"local": {n: sha(HERE/n) for n in ("run_calibration.py", "PROTOCOL.md")},
            "parent": {n: sha(PARENT_SOURCE/n) for n in SOURCE_HASHES}}


def verify_seal(directory):
    for name, expected in read_json(directory/"CANDIDATES.json").items():
        if Path(name).name != name or sha(directory/name) != expected:
            raise ValueError("candidate seal mismatch: "+name)


def verify_parent(directory):
    if identity()["parent"] != SOURCE_HASHES:
        raise ValueError("parent source freeze mismatch")
    if sha(directory/"CANDIDATES.json") != PARENT_SEAL or sha(directory/"FIT.json") != PARENT_FIT:
        raise ValueError("unexpected parent fit")
    if sha(directory/"EXECUTION.json") != PARENT_EXECUTION:
        raise ValueError("parent execution receipt changed")
    verify_seal(directory)
    if read_json(directory/"SOURCE.json")["files"] != SOURCE_HASHES:
        raise ValueError("parent fit source mismatch")
    original = read_json(directory/"FIT.json")
    if not original["complete"] or original["fresh_access"] is not False:
        raise ValueError("incomplete parent fit")
    return original


def calibrate(E, model, args, parent_row, data):
    started, cpu = time.perf_counter(), time.process_time()
    source = args.parent_fit/parent_row["artifact"]
    if sha(source) != parent_row["sha256"]:
        raise ValueError("parent artifact changed")
    old = load_arrays(source)
    params = {k[6:]: v for k, v in old.items() if k.startswith("param_")}
    x, y, xv, yv = (data[k] for k in ("x", "y", "xv", "yv"))
    train, valid = E.forward32(model, params, x), E.forward32(model, params, xv)
    q, qv = x[:, -1, 4], xv[:, -1, 4]
    center, scale = old["center32"], old["scale32"]
    d, dv = E.design(train["features"], q, center, scale), E.design(valid["features"], qv, center, scale)
    weights, solved = E.fit_head(d.astype(np.float64), y)
    w32 = weights.astype(np.float32)
    train_prediction, prediction = d@w32, dv@w32
    old_train32, old_valid32 = d@old["weights32"], dv@old["weights32"]
    old_train64 = E.design(old["train_features64"], q, center, scale)@old["weights64"]
    row = {"seed": parent_row["seed"], "method": parent_row["method"], "index": parent_row["index"],
        "theta": old["theta"].tolist(), "parent_artifact": parent_row["artifact"],
        "parent_sha256": parent_row["sha256"], **E.metrics(prediction, yv, qv), "head": solved,
        "train_metrics32": E.metrics(train_prediction, y, q),
        "original_head_train_metrics64": E.metrics(old_train64, y, q),
        "original_head_train_metrics32": E.metrics(old_train32, y, q),
        "original_head_validation_metrics32": E.metrics(old_valid32, yv, qv),
        "train_feature_precision_difference": float(np.max(abs(train["features"].astype(np.float64)-old["train_features64"]))),
        "parent_validation_prediction_difference": float(np.max(abs(old_valid32-old["validation_prediction32"]))),
        "train_mass_error": train["mass_error"], "train_minimum_state": train["minimum_state"],
        "validation_mass_error": valid["mass_error"], "validation_minimum_state": valid["minimum_state"],
        "wall_seconds": time.perf_counter()-started, "cpu_seconds": time.process_time()-cpu}
    arrays = {k: v for k, v in old.items() if k.startswith("param_") or k in ("theta", "center32", "scale32")}
    arrays.update(weights64=weights, weights32=w32, train_features32=train["features"],
        validation_features32=valid["features"], train_prediction32=train_prediction,
        validation_prediction32=prediction, original_train_prediction64=old_train64,
        original_train_prediction32=old_train32, original_validation_prediction32=old_valid32)
    return row, arrays, old


def fit(E, model, args, parent):
    rows = []
    for slot, seed in enumerate(SEEDS):
        development = f"{seed}_development.npz"
        shutil.copyfile(args.parent_fit/development, args.output/development)
        data = load_arrays(args.output/development)
        parent_base = next(r for r in parent["records"] if r["seed"] == seed and r["method"] == "frozen")
        baseline, arrays, old = calibrate(E, model, args, parent_base, data)
        old.update(train_features32=arrays["train_features32"], validation_features32=arrays["validation_features32"],
                   validation_prediction32=arrays["original_validation_prediction32"])
        original = {"seed": seed, "method": "original_frozen", "index": -1,
            "parent_artifact": parent_base["artifact"], "parent_sha256": parent_base["sha256"],
            **baseline["original_head_validation_metrics32"],
            **save_arrays(args.output, f"{seed}_original_frozen.npz", old)}
        baseline.update(method="matched_frozen", **save_arrays(args.output, f"{seed}_matched_frozen.npz", arrays))
        rows.extend((original, baseline))
        rotation = slot % 3
        for method in METHODS[rotation:]+METHODS[:rotation]:
            started, cpu, before = time.perf_counter(), time.process_time(), E.COUNTS.copy()
            trace = read_json(args.parent_fit/f"{seed}_{method}_trace.json")
            if len(trace) != 16:
                raise ValueError("unexpected parent pool size")
            candidates, best = [], baseline
            for index, parent_row in enumerate(trace):
                if (parent_row["seed"], parent_row["method"], parent_row["index"]) != (seed, method, index):
                    raise ValueError("parent trace order differs")
                row, arrays, _ = calibrate(E, model, args, parent_row, data)
                row.update(retention_eligible=row["b_mse"] <= baseline["b_mse"]+.005,
                    cumulative_wall_seconds=time.perf_counter()-started,
                    cumulative_cpu_seconds=time.process_time()-cpu,
                    **save_arrays(args.output, f"{seed}_{method}_{index:02d}.npz", arrays))
                candidates.append(row)
                if row["retention_eligible"] and row["mse"] < best["mse"]:
                    best = row
                write_json(args.output/f"{seed}_{method}_trace.json", candidates)
            rows.append({"seed": seed, "method": method, "selected_index": best["index"],
                "selected_artifact": best["artifact"], "selected_sha256": best["sha256"],
                "validation": {k: best[k] for k in ("mse", "a_mse", "b_mse")}, "candidate_count": 16,
                "counts": {k: E.COUNTS[k]-before[k] for k in before},
                "wall_seconds": time.perf_counter()-started, "cpu_seconds": time.process_time()-cpu})
        write_json(args.output/"FIT.json", {"records": rows, "complete": len(rows) == 30,
            "counts": E.COUNTS, "fresh_access": False, "parent_fit_commit": PARENT_COMMIT})
        print(json.dumps({"seed": seed, "calibration_complete": True}), flush=True)
    verify_parent(args.parent_fit)
    expected = {"forward64": 0, "forward32": 588, "episodes64": 0, "episodes32": 56448,
        "backward": 0, "head_fits": 294, "reference_forward32": 0, "reference_episodes32": 0}
    if E.COUNTS != expected:
        raise ArithmeticError("unexpected incremental calibration work")
    write_json(args.output/"CANDIDATES.json", {p.name: sha(p) for p in sorted(args.output.iterdir())
        if p.is_file() and p.name != "CANDIDATES.json"})


def verify_fit(args):
    verify_seal(args.fit)
    source = read_json(args.fit/"SOURCE.json")
    if source["files"] != identity() or source["source_commit"] != args.source_commit:
        raise ValueError("calibration source changed after fit")
    record = read_json(args.fit/"FIT.json")
    if not record["complete"] or not re.fullmatch("[0-9a-f]{40}", args.fit_commit):
        raise ValueError("complete published calibration fit required")
    return record


def evaluate(E, model, data, args):
    fit_record = verify_fit(args)
    rows = []
    for slot, seed in enumerate(SEEDS):
        for distribution, data_seed, amplitude in (("id", ID_SEEDS[slot], 1.), ("ood", OOD_SEEDS[slot], 1.5)):
            x, y = data(data_seed, 1024)
            x[:, :, [0, 2]] *= amplitude
            y *= amplitude
            save_arrays(args.output, f"{seed}_{distribution}_data.npz", dict(x=x, y=y))
            for selected in (r for r in fit_record["records"] if r["seed"] == seed):
                method = selected["method"]
                name = selected.get("selected_artifact", selected.get("artifact"))
                arrays = load_arrays(args.fit/name)
                params = {k[6:]: v for k, v in arrays.items() if k.startswith("param_")}
                for stride in (1, 2, 4, 8):
                    run = E.forward32(model, params, x, stride=stride)
                    d = E.design(run["features"], x[:, -1, 4], arrays["center32"], arrays["scale32"])
                    prediction = d@arrays["weights32"]
                    rows.append({"seed": seed, "distribution": distribution, "method": method, "stride": stride,
                        **E.metrics(prediction, y, x[:, -1, 4]), "selected_artifact": name,
                        "selected_sha256": sha(args.fit/name), "logical_cross_payload_bytes": 24*((40+stride-1)//stride),
                        "mass_error": run["mass_error"], "minimum_state": run["minimum_state"],
                        **save_arrays(args.output, f"{seed}_{distribution}_{method}_s{stride}.npz",
                            dict(features32=run["features"], prediction32=prediction,
                                 query32=x[:, -1, 4].astype(np.float32), target64=y))})
            write_json(args.output/"EVALUATION.json", {"rows": rows, "complete": len(rows) == 240,
                "fit_commit": args.fit_commit, "fit_candidates_sha256": sha(args.fit/"CANDIDATES.json"), "counts": E.COUNTS})
        print(json.dumps({"seed": seed, "fresh_complete": True}), flush=True)
    verify_fit(args)
    expected = {"forward64": 0, "forward32": 240, "episodes64": 0, "episodes32": 245760,
        "backward": 0, "head_fits": 0, "reference_forward32": 0, "reference_episodes32": 0}
    if E.COUNTS != expected:
        raise ArithmeticError("unexpected fresh work or refitting")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("phase", choices=("fit", "evaluate"))
    parser.add_argument("--parent-fit", type=Path, required=True)
    parser.add_argument("--upstream", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--source-commit", required=True)
    parser.add_argument("--fit", type=Path)
    parser.add_argument("--fit-commit", default="")
    args = parser.parse_args()
    if not re.fullmatch("[0-9a-f]{40}", args.source_commit):
        parser.error("published source commit required")
    if args.phase == "evaluate" and args.fit is None:
        parser.error("evaluation requires --fit")
    args.output.mkdir(parents=True, exist_ok=False)
    started, cpu = time.perf_counter(), time.process_time()
    write_json(args.output/"SOURCE.json", {"files": identity(), "source_commit": args.source_commit,
        "started_utc": datetime.now(timezone.utc).isoformat(), "python": sys.version,
        "numpy": np.__version__, "platform": platform.platform()})
    status, error, E = "failed", None, None
    try:
        parent = verify_parent(args.parent_fit)
        write_json(args.output/"PARENT.json", {"fit_commit": PARENT_COMMIT, "source_commit": PARENT_SOURCE_COMMIT,
            "candidate_seal_sha256": PARENT_SEAL, "fit_sha256": PARENT_FIT,
            "execution_sha256": PARENT_EXECUTION,
            "execution": read_json(args.parent_fit/"EXECUTION.json")})
        spec = importlib.util.spec_from_file_location("pinned_ingress_engine", PARENT_SOURCE/"engine.py")
        E = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(E)
        _, model, _, data = E.load_upstream(args.upstream, PARENT_SOURCE/"UPSTREAM.json")
        if args.phase == "fit":
            fit(E, model, args, parent)
        else:
            evaluate(E, model, data, args)
        if read_json(args.output/"SOURCE.json")["files"] != identity():
            raise ValueError("study source changed during execution")
        status = "complete"
    except Exception:
        error = traceback.format_exc()
        raise
    finally:
        write_json(args.output/"EXECUTION.json", {"status": status, "error": error,
            "wall_seconds_after_imports": time.perf_counter()-started, "cpu_seconds_after_imports": time.process_time()-cpu,
            "max_rss_platform_units": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
            "counts": E.COUNTS if E else None, "external_model_calls": 0, "gpu_used": False})


if __name__ == "__main__":
    main()
