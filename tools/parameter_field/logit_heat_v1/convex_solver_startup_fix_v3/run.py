"""One predeclared central/sharded digits comparison; no sklearn refitting."""
import os
import time
MODULE_START = time.perf_counter()
for variable in ("OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "OMP_NUM_THREADS", "VECLIB_MAXIMUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[variable] = "1"
import copy
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import platform
import resource
import sys
import traceback
import warnings

import numpy as np
import threadpoolctl
from threadpoolctl import threadpool_info, threadpool_limits

from core import Data, fit, metrics, raw_statistics, regularized
from independent import evaluate
from wire import Oracle
import core
import independent
import wire


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def write_json(path, value):
    temporary = path.with_name(path.name+".tmp")
    temporary.write_text(json.dumps(value, indent=2, sort_keys=True, allow_nan=False)+"\n")
    temporary.replace(path)


def verify_frozen(root):
    manifest = json.loads((root/"FROZEN_MANIFEST.json").read_text())
    for record in manifest["files"]:
        path = root/record["path"]
        if path.stat().st_size != record["bytes"] or sha(path) != record["sha256"]:
            raise ValueError("frozen source/input mismatch: "+record["path"])
    return sha(root/"FROZEN_MANIFEST.json")


def run(root):
    start_wall, start_cpu = time.perf_counter(), time.process_time()
    for module in (core, independent, wire):
        if Path(module.__file__).resolve() != (root/(module.__name__+".py")).resolve():
            raise ValueError("actual imported source location")
    frozen_manifest = verify_frozen(root)
    protocol_path = root/"PROTOCOL.json"
    protocol = json.loads(protocol_path.read_text())
    protocol_hash = sha(protocol_path)
    if sha(root/protocol["data"]["file"]) != protocol["data"]["sha256"]:
        raise ValueError("frozen original input hash")
    if sha(root/protocol["reference"]["coefficients"]) != protocol["reference"]["sha256"]:
        raise ValueError("saved historical baseline hash")
    output = root/"first_run"
    marker = root/"SCIENCE_STARTED.json"
    with marker.open("x") as stream:
        json.dump({"protocol": protocol_hash, "started_utc": datetime.now(timezone.utc).isoformat()}, stream)
    output.mkdir(exist_ok=False)
    report = {"schema": "hepta.fixed-gate-logit-newton.result.v1", "status": "running",
              "started_utc": datetime.now(timezone.utc).isoformat(), "protocol_sha256": protocol_hash,
              "frozen_manifest_sha256": frozen_manifest, "protocol": protocol,
              "environment": {"python": sys.version, "numpy": np.__version__,
                              "threadpoolctl": threadpoolctl.__version__, "platform": platform.platform()},
              "paths": {}, "warnings": [], "sklearn_fits": 0,
              "scope": "two logical paths in one CPU process; ordinary binary64, explicit gradient/Hessian, no physical network or certified-transcendental claim"}
    write_json(output/"checkpoint.json", report)
    exit_code = 1
    try:
        with warnings.catch_warnings(record=True) as caught, threadpool_limits(limits=1):
            warnings.simplefilter("always")
            pools = threadpool_info()
            report["environment"]["threadpools"] = pools
            if any(pool["num_threads"] != 1 for pool in pools):
                raise RuntimeError("single-thread admission")
            with np.load(root/protocol["data"]["file"], allow_pickle=False) as arrays:
                train_ids, test_ids = arrays["train_ids"], arrays["test_ids"]
                if (len(train_ids) != 1347 or len(test_ids) != 450 or
                        not np.array_equal(np.sort(np.r_[train_ids, test_ids]), np.arange(1797))):
                    raise ValueError("original exact disjoint split")
                gate_units = arrays["train_gates"]
                if (gate_units.shape != (1347, 8) or gate_units.dtype.kind not in "iu" or
                        np.any(gate_units < 0) or not np.all(gate_units.sum(axis=1) == 2**24)):
                    raise ValueError("original Q24 train gates")
                train = Data.build(gate_units.astype(float)/2**24, arrays["train_labels"],
                                   np.ones(1347, dtype=np.int64), train_ids, 10)
            report["training_data_identity"] = train.identity
            report["admission_wall_seconds"] = time.perf_counter()-start_wall
            deadline = start_wall+protocol["solver"]["max_science_wall_seconds"]
            models, oracles = {}, {}
            for specification in protocol["execution_paths"]:
                name = specification["name"]
                path = output/name; path.mkdir()
                parts = [np.arange(a, b) for a, b in specification["partitions"]]
                oracle = Oracle(train, parts, protocol_hash, name == "logical_shards", path/"messages")
                def checkpoint(b, trace, status):
                    np.save(path/"checkpoint_B.npy", np.asarray(b, dtype="<f8"), allow_pickle=False)
                    write_json(path/"trace.json", {"status": status, "trace": trace})
                b, result = fit(oracle, protocol["solver"], protocol["objective"]["C"], deadline, checkpoint)
                np.save(path/"B.npy", np.asarray(b, dtype="<f8"), allow_pickle=False)
                saved = np.load(path/"B.npy", allow_pickle=False)
                if not np.array_equal(saved, b):
                    raise ValueError("saved coefficient bytes")
                result["communication_and_evaluations_training"] = copy.deepcopy(oracle.cost)
                result["saved_B_sha256"] = sha(path/"B.npy")
                result["saved_B_bytes"] = (path/"B.npy").stat().st_size
                result["readback_array_equal"] = True
                report["paths"][name] = result
                models[name], oracles[name] = saved, oracle
                write_json(output/"checkpoint.json", report)
                if result["status"] != "gradient_tolerance":
                    raise RuntimeError(name+" terminal solver status: "+result["status"])
            # Test arrays and saved baseline coefficients are first evaluated here.
            with np.load(root/protocol["data"]["file"], allow_pickle=False) as arrays:
                units = arrays["test_gates"]
                if units.shape != (450, 8) or units.dtype.kind not in "iu" or np.any(units < 0) or not np.all(units.sum(axis=1) == 2**24):
                    raise ValueError("original Q24 test gates")
                test = Data.build(units.astype(float)/2**24, arrays["test_labels"], np.ones(450, dtype=int), arrays["test_ids"], 10)
            evaluations, probabilities = {}, {}
            verify_start = time.perf_counter()
            for name, b in models.items():
                independent_result = evaluate(train, b)
                state = regularized(raw_statistics(train, b, "hessian"), b, 1)
                gradient_norm = float(np.linalg.norm(independent_result["gradient"]))
                train_metric, train_p = metrics(train, b)
                test_metric, test_p = metrics(test, b)
                evaluations[name] = independent_result
                probabilities[name] = (train_p, test_p)
                report["paths"][name]["readback"] = {
                    "train": train_metric, "test": test_metric, "objective": independent_result["objective"],
                    "independent_gradient_frobenius": gradient_norm,
                    "numerical_objective_gap_proxy": gradient_norm**2*train.weight/2,
                    "proxy_is_interval_certificate": False,
                    "independent_gradient_max_abs_difference": float(np.max(np.abs(state["gradient"]-independent_result["gradient"]))),
                    "independent_hessian_max_abs_difference": float(np.max(np.abs(state["hessian"]-independent_result["hessian"]))),
                    "independent_probability_max_abs_difference": float(np.max(np.abs(train_p-independent_result["probabilities"]))),
                    "independent_metric_nll_difference": abs(train_metric["mean_nll"]-independent_result["metrics"]["mean_nll"]),
                    "independent_correct_equal": train_metric["correct"] == independent_result["metrics"]["correct"]}
                np.savez(output/name/"probabilities.npz", train=train_p, test=test_p)
            reference_path = root/protocol["reference"]["coefficients"]
            with np.load(reference_path, allow_pickle=False) as arrays:
                if (arrays["coefficients"].shape != (10, 8) or not np.array_equal(arrays["classes"], np.arange(10)) or np.any(arrays["intercept"] != 0)):
                    raise ValueError("historical multinomial no-intercept coefficients")
                reference_b = arrays["coefficients"].T.copy()
                historical_train_p, historical_test_p = arrays["train_probabilities"].copy(), arrays["test_probabilities"].copy()
            ref = evaluate(train, reference_b)
            reference_train, reference_p = metrics(train, reference_b)
            reference_test, reference_test_p = metrics(test, reference_b)
            report["historical_reference"] = {
                "train": reference_train, "test": reference_test, "objective": ref["objective"],
                "gradient_frobenius": float(np.linalg.norm(ref["gradient"])), "fits": 0,
                "archived_probability_max_abs_difference": max(float(np.max(np.abs(reference_p-historical_train_p))), float(np.max(np.abs(reference_test_p-historical_test_p))))}
            c, s = models["central"], models["logical_shards"]
            comparison = {"objective_abs_difference": abs(evaluations["central"]["objective"]-evaluations["logical_shards"]["objective"]),
                          "B_max_abs_difference": float(np.max(np.abs(c-s))),
                          "probability_max_abs_difference": max(float(np.max(np.abs(a-b))) for a,b in zip(probabilities["central"], probabilities["logical_shards"])),
                          "correct_counts_equal": all(report["paths"]["central"]["readback"][part]["correct"] == report["paths"]["logical_shards"]["readback"][part]["correct"] for part in ("train", "test"))}
            report["central_vs_sharded"] = comparison
            report["vs_historical_baseline"] = {
                "objective_abs_difference": abs(evaluations["logical_shards"]["objective"]-ref["objective"]),
                "B_max_abs_difference": float(np.max(np.abs(s-reference_b))),
                "probability_max_abs_difference": max(float(np.max(np.abs(probabilities["logical_shards"][0]-reference_p))), float(np.max(np.abs(probabilities["logical_shards"][1]-reference_test_p)))),
                "test_correct_difference": report["paths"]["logical_shards"]["readback"]["test"]["correct"]-reference_test["correct"],
                "numerical_parameter_distance_bound_from_both_gradients": (float(np.linalg.norm(evaluations["logical_shards"]["gradient"]))+float(np.linalg.norm(ref["gradient"])))*train.weight}
            direction = np.sin(np.arange(1, 81)).reshape(8, 10)
            oracles["logical_shards"].phase = "final_verification"
            hvp = regularized(oracles["logical_shards"].query(s, "hvp", direction), s, 1, direction)["hvp"]
            expected = evaluations["logical_shards"]["hessian"] @ direction.ravel()
            report["final_hvp_max_abs_difference"] = float(np.max(np.abs(hvp.ravel()-expected)))
            report["communication_including_final_hvp"] = oracles["logical_shards"].cost
            limits = protocol["predeclared_checks"]
            baseline = report["vs_historical_baseline"]
            checks = {"central_shard_objective": comparison["objective_abs_difference"] <= limits["central_shard_objective_atol"],
                      "central_shard_parameters": comparison["B_max_abs_difference"] <= limits["central_shard_B_atol"],
                      "central_shard_probabilities": comparison["probability_max_abs_difference"] <= limits["central_shard_probability_atol"],
                      "central_shard_counts": comparison["correct_counts_equal"],
                      "baseline_objective": baseline["objective_abs_difference"] <= limits["baseline_objective_atol"],
                      "baseline_probabilities": baseline["probability_max_abs_difference"] <= limits["baseline_probability_atol"],
                      "independent_hvp": report["final_hvp_max_abs_difference"] <= 1e-11,
                      "independent_readback": all(r["readback"]["independent_correct_equal"] and r["readback"]["independent_gradient_max_abs_difference"] <= 1e-12 and r["readback"]["independent_hessian_max_abs_difference"] <= 1e-12 for r in report["paths"].values())}
            report["checks"] = checks
            report["verification_wall_seconds"] = time.perf_counter()-verify_start
            report["warnings"] = [{"category": type(w.message).__name__, "text": str(w.message)} for w in caught]
            report["frozen_sources_and_inputs_unchanged"] = verify_frozen(root) == frozen_manifest
            report["status"] = "completed_two_declared_paths" if all(checks.values()) else "completed_with_check_failures"
            exit_code = 0 if all(checks.values()) else 2
    except Exception as exc:
        report["status"] = "failed_preserved"
        report["exception"] = {"type": type(exc).__name__, "message": str(exc), "traceback": traceback.format_exc()}
    finally:
        if "caught" in locals():
            report["warnings"] = [{"category": type(w.message).__name__, "text": str(w.message)} for w in caught]
        report["completed_utc"] = datetime.now(timezone.utc).isoformat()
        report["cost"] = {"wall_after_imports_seconds": time.perf_counter()-start_wall,
                          "module_start_through_pre_result_seconds": time.perf_counter()-MODULE_START,
                          "cpu_after_imports_seconds": time.process_time()-start_cpu,
                          "peak_rss_linux_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                          "artifact_bytes_before_result": sum(p.stat().st_size for p in output.rglob("*") if p.is_file()),
                          "scope": "includes admission, both fits, message artifact IO, saved readback and independent/reference evaluation; excludes packaging, cloud dispatch, final result write and collection"}
        write_json(output/"result.json", report)
        print(json.dumps({"status": report["status"], "result": str(output/"result.json"), "cost": report["cost"]}, sort_keys=True))
    return exit_code


if __name__ == "__main__":
    sys.exit(run(Path(__file__).resolve().parent))
