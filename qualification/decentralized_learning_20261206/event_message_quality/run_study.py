"""Fit all finite message policies, seal, then evaluate fresh examples separately."""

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

import message_policy as M

HERE = Path(__file__).resolve().parent
PARENT = HERE.parent / "ingress_edit"
SEEDS = (65201, 65203, 65209, 65311, 65317, 65323)
TRAIN = (317201, 317203, 317209, 317311, 317317, 317323)
VALID = (327201, 327203, 327209, 327311, 327317, 327323)
FRESH_WIDE = (337201, 337203, 337209, 337311, 337317, 337323)
FRESH_LATE = (347201, 347203, 347209, 347311, 347317, 347323)
FAMILIES = ("frozen", "program16_11")


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def write_json(path, value):
    Path(path).write_text(json.dumps(value, indent=2, allow_nan=False) + "\n")


def identity():
    return {name: sha(HERE / name) for name in
            ("run_study.py", "message_policy.py", "boundary_tests.py", "PROTOCOL.md", "PARENT.json")}


def arrays(path):
    with np.load(path, allow_pickle=False) as archive:
        return {key: archive[key] for key in archive.files}


def save_arrays(output, name, values):
    start = time.perf_counter()
    with (output / name).open("xb") as handle:
        np.savez_compressed(handle, **values)
    return {"artifact": name, "sha256": sha(output / name),
            "write_wall_seconds": time.perf_counter() - start}


def check_parent(folder, pins):
    for name, expected in pins["parent_source_files"].items():
        if sha(PARENT / name) != expected:
            raise ValueError("parent source differs: " + name)
    for name, expected in pins["parent_fit_files"].items():
        if sha(folder / name) != expected:
            raise ValueError("parent fit differs: " + name)
    closure = json.loads((folder / "CANDIDATES.json").read_text())
    for name, expected in closure.items():
        if Path(name).name != name or sha(folder / name) != expected:
            raise ValueError("parent closure differs: " + name)
    if sha(folder.parent / (folder.name + ".tar.gz")) != pins["parent_archive_sha256"]:
        raise ValueError("parent archive differs")
    if not json.loads((folder / "FIT.json").read_text())["complete"]:
        raise ValueError("parent fit is incomplete")


def fit(args, engine, model):
    rows, selected = [], []
    for slot, seed in enumerate(SEEDS):
        train, valid = M.sample(TRAIN[slot], 256, "wide"), M.sample(VALID[slot], 256, "wide")
        save_arrays(args.output, f"{seed}_development.npz",
                    {**{"train_" + k: v for k, v in train.items()},
                     **{"valid_" + k: v for k, v in valid.items()}})
        for family in FAMILIES:
            parent = args.parent_fit / f"{seed}_{family}.npz"
            cached = arrays(parent)
            params = {k.removeprefix("param_"): v for k, v in cached.items() if k.startswith("param_")}
            if any(v.dtype != np.float32 for v in params.values()):
                raise ValueError("parent parameters are not actual cached FP32")
            normalizer_start = time.perf_counter()
            dense_train = M.simulate(model, params, train["x"], M.POLICIES[0], "fp32")
            center, scale = engine.normalizer(dense_train["features32"], train["query"])
            initial_forward_wall = time.perf_counter() - normalizer_start
            for precision in M.PRECISIONS:
                candidates = []
                for policy in M.POLICIES:
                    wall, cpu = time.perf_counter(), time.process_time()
                    training = dense_train if precision == "fp32" and policy["name"] == "dense" else M.simulate(
                        model, params, train["x"], policy, precision)
                    validation = M.simulate(model, params, valid["x"], policy, precision)
                    dt = engine.design(training["features32"], train["query"], center, scale)
                    dv = engine.design(validation["features32"], valid["query"], center, scale)
                    if dt.dtype != np.float32 or dv.dtype != np.float32:
                        raise ArithmeticError("design was not built in FP32")
                    w64, solved = engine.fit_head(dt.astype(np.float64), train["y"])
                    M.COUNTS["head_fits"] += 1
                    w32 = w64.astype(np.float32)
                    pt, pv = dt @ w32, dv @ w32
                    if not np.all(np.isfinite(pt)) or not np.all(np.isfinite(pv)):
                        raise ArithmeticError("deployed prediction is not finite")
                    row = {"seed": seed, "family": family, "precision": precision, "policy": policy,
                           "parent_sha256": sha(parent), "head_solve": solved,
                           **engine.metrics(pv, valid["y"], valid["query"]),
                           "train_metrics": engine.metrics(pt, train["y"], train["query"]),
                           "train_invariants": training["invariants"],
                           "validation_invariants": validation["invariants"],
                           "train_payload_max": int(training["packets"].max()) * 12,
                           "validation_payload_max": int(validation["packets"].max()) * 12,
                           "numerical_wall_seconds": time.perf_counter() - wall,
                           "numerical_cpu_seconds": time.process_time() - cpu,
                           "reused_dense_training_forward_wall_seconds": initial_forward_wall
                           if precision == "fp32" and policy["name"] == "dense" else 0.}
                    name = f"{seed}_{family}_{precision}_{policy['name']}.npz"
                    row.update(save_arrays(args.output, name, {
                        "center32": center, "scale32": scale, "weights64": w64, "weights32": w32,
                        "train_features32": training["features32"], "valid_features32": validation["features32"],
                        "train_design32": dt, "valid_design32": dv, "train_prediction32": pt,
                        "valid_prediction32": pv, "train_prediction64": dt.astype(np.float64) @ w64,
                        "valid_prediction64": dv.astype(np.float64) @ w64,
                        "train_target64": train["y"], "valid_target64": valid["y"],
                        "train_sent": training["sent"], "valid_sent": validation["sent"],
                        **{"param_" + k: v for k, v in params.items()}}))
                    candidates.append(row)
                    rows.append(row)
                periodic = candidates[1]
                best = periodic
                for candidate in candidates[2:]:
                    candidate["retention_eligible"] = candidate["b_mse"] <= periodic["b_mse"] + .005
                    if candidate["retention_eligible"] and candidate["mse"] < best["mse"]:
                        best = candidate
                selected.append({"seed": seed, "family": family, "precision": precision,
                                 "choice": best, "periodic": periodic, "dense": candidates[0]})
                write_json(args.output / "CALIBRATION.json", {"complete": False, "rows": rows})
                write_json(args.output / "FIT.json", {"complete": False, "selected": selected, "fresh_access": False})
            print(json.dumps({"seed": seed, "family": family, "calibrations": 14}), flush=True)
    if M.COUNTS != {"forward32": 336, "episode_forwards": 86016, "head_fits": 168}:
        raise ArithmeticError("development count differs: " + str(M.COUNTS))
    if len(rows) != 168 or len(selected) != 24 or engine.COUNTS["head_fits"] != 168:
        raise ArithmeticError("calibration cardinality differs")
    write_json(args.output / "CALIBRATION.json", {"complete": True, "rows": rows})
    write_json(args.output / "FIT.json", {"complete": True, "selected": selected,
                                         "fresh_access": False, "counts": M.COUNTS})


def checked_fit(args):
    if not re.fullmatch("[0-9a-f]{40}", args.fit_commit) or not re.fullmatch("[0-9a-f]{64}", args.fit_manifest_sha256):
        raise ValueError("published fit identity is required")
    if sha(args.fit / "CANDIDATES.json") != args.fit_manifest_sha256:
        raise ValueError("fit closure seal changed")
    for name, expected in json.loads((args.fit / "CANDIDATES.json").read_text()).items():
        if Path(name).name != name or sha(args.fit / name) != expected:
            raise ValueError("sealed fit file changed: " + name)
    if json.loads((args.fit / "SOURCE.json").read_text())["files"] != identity():
        raise ValueError("study source changed after calibration")
    result = json.loads((args.fit / "FIT.json").read_text())
    if not result["complete"] or len(result["selected"]) != 24:
        raise ValueError("incomplete fit")
    return result


def evaluate(args, engine, model):
    frozen = checked_fit(args)  # Before any fresh generator is invoked.
    choices = {(r["seed"], r["family"], r["precision"]): r for r in frozen["selected"]}
    rows = []
    for slot, seed in enumerate(SEEDS):
        for distribution, fresh_seed in (("wide", FRESH_WIDE[slot]), ("late", FRESH_LATE[slot])):
            fresh = M.sample(fresh_seed, 1024, distribution)
            save_arrays(args.output, f"{seed}_{distribution}_data.npz", fresh)
            for family in FAMILIES:
                for precision in M.PRECISIONS:
                    choice = choices[(seed, family, precision)]
                    for arm in ("dense", "periodic", "choice"):
                        selected = choice[arm]
                        artifact = args.fit / selected["artifact"]
                        if sha(artifact) != selected["sha256"]:
                            raise ValueError("chosen head differs from original fit")
                        z = arrays(artifact)
                        params = {k.removeprefix("param_"): v for k, v in z.items() if k.startswith("param_")}
                        wall, cpu = time.perf_counter(), time.process_time()
                        run = M.simulate(model, params, fresh["x"], selected["policy"], precision)
                        design = engine.design(run["features32"], fresh["query"], z["center32"], z["scale32"])
                        prediction = design @ z["weights32"]
                        if prediction.dtype != np.float32 or not np.all(np.isfinite(prediction)):
                            raise ArithmeticError("fresh prediction not finite FP32")
                        row = {"seed": seed, "family": family, "precision": precision, "distribution": distribution,
                               "fresh_seed": fresh_seed, "arm": arm, "policy": selected["policy"],
                               "fit_artifact": selected["artifact"], "fit_sha256": selected["sha256"],
                               **engine.metrics(prediction, fresh["y"], fresh["query"]),
                               "packet_mean": float(run["packets"].mean()), "packet_max": int(run["packets"].max()),
                               "logical_payload_mean": float(run["packets"].mean()) * 12,
                               "logical_payload_max": int(run["packets"].max()) * 12,
                               "invariants": run["invariants"],
                               "numerical_wall_seconds": time.perf_counter() - wall,
                               "numerical_cpu_seconds": time.process_time() - cpu}
                        name = f"{seed}_{distribution}_{family}_{precision}_{arm}.npz"
                        row.update(save_arrays(args.output, name, {
                            "features32": run["features32"], "design32": design, "prediction32": prediction,
                            "target64": fresh["y"], "query32": fresh["query"],
                            "sent": run["sent"], "packets": run["packets"]}))
                        rows.append(row)
            write_json(args.output / "EVALUATION.json", {"complete": False, "rows": rows})
            print(json.dumps({"seed": seed, "distribution": distribution, "rows": 12}), flush=True)
    if len(rows) != 144 or M.COUNTS != {"forward32": 144, "episode_forwards": 147456, "head_fits": 0}:
        raise ArithmeticError("fresh evaluation count differs")
    if engine.COUNTS["head_fits"]:
        raise ArithmeticError("head fit occurred during fresh evaluation")
    checked_fit(args)
    write_json(args.output / "EVALUATION.json", {"complete": True, "rows": rows, "counts": M.COUNTS,
               "fit_commit": args.fit_commit, "fit_manifest_sha256": args.fit_manifest_sha256,
               "fresh_used_for_selection": False})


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
        raise ValueError("published source commit required")
    args.output.mkdir(parents=True, exist_ok=False)
    wall, cpu, status, error, engine = time.perf_counter(), time.process_time(), "failed", None, None
    source = identity()
    pins = json.loads((HERE / "PARENT.json").read_text())
    write_json(args.output / "SOURCE.json", {"source_commit": args.source_commit, "files": source,
               "phase": args.phase, "started_utc": datetime.now(timezone.utc).isoformat(),
               "python": sys.version, "numpy": np.__version__, "scipy": scipy.__version__,
               "platform": platform.platform(), "parent_fit_commit": pins["parent_fit_commit"]})
    try:
        check_parent(args.parent_fit, pins)
        spec = importlib.util.spec_from_file_location("sealed_event_parent", PARENT / "engine.py")
        engine = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(engine)
        _, model, _, _ = engine.load_upstream(args.upstream, PARENT / "UPSTREAM.json")
        if args.phase == "fit":
            fit(args, engine, model)
        else:
            evaluate(args, engine, model)
        check_parent(args.parent_fit, pins)
        if source != identity() or engine.COUNTS["backward"] or engine.COUNTS["forward64"]:
            raise ArithmeticError("source changed or forbidden network work ran")
        status = "complete"
    except BaseException:
        error = traceback.format_exc()
        raise
    finally:
        write_json(args.output / "EXECUTION.json", {"status": status, "error": error,
                   "wall_seconds_after_imports": time.perf_counter() - wall,
                   "cpu_seconds_after_imports": time.process_time() - cpu,
                   "max_rss_platform_units": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                   "counts": M.COUNTS, "parent_engine_counts": engine.COUNTS if engine else None,
                   "inherited_parent_costs": pins["parent_fit_execution"],
                   "external_model_calls": 0, "hidden_candidates_generated": 0, "gpu_used": False})
    if status == "complete":
        write_json(args.output / "CANDIDATES.json", {p.name: sha(p) for p in sorted(args.output.iterdir()) if p.is_file()})


if __name__ == "__main__":
    main()
