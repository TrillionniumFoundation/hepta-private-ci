"""Frozen comparison of strict iteration and guarded fast R11/HIA proposals."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import platform
import time
import traceback
import uuid
import warnings

import mpmath as mp
import numpy as np
import scipy

from tools.hcsn.feature_fast_inverse_20261230_r2 import model as H

HERE, ROOT = H.HERE, H.ROOT
TARGETS = HERE.parent / "feature_target_inverse_20261230_r2/TARGETS.json"
TARGET_SHA256 = "eea5e5c13e87d747af4d698e2242011da357cd2526b4afdca002fbd4bf34e405"


def inventory():
    manifest = json.loads((HERE / "FROZEN_INPUTS.json").read_text())
    result = {}
    for item in manifest["files"]:
        path = ROOT / item["path"]
        raw = path.read_bytes()
        if item.get("git_blob"):
            actual = hashlib.sha1(("blob " + str(len(raw)) + "\0").encode() + raw).hexdigest()
            if actual != item["git_blob"]:
                raise ValueError("Frozen Git blob mismatch: " + item["path"])
        if item.get("sha256") and hashlib.sha256(raw).hexdigest() != item["sha256"]:
            raise ValueError("Frozen SHA256 mismatch: " + item["path"])
        result[item["path"]] = hashlib.sha256(raw).hexdigest()
    if hashlib.sha256(TARGETS.read_bytes()).hexdigest() != TARGET_SHA256:
        raise ValueError("Frozen targets changed")
    return result


def row_summary(target, result, strict):
    return {
        "name": target["name"], "status": result["status"],
        "accepted": result["status"] == ("converged" if strict else "accepted"),
        "updates": result["updates"],
        "root_distance_simple_upper": result.get("root_distance_simple_upper"),
        "new_strict_calls": result.get("new_oracle_calls", result.get("new_strict_calls")),
        "new_fast_calls": 0 if strict else result["new_fast_calls"],
        "seconds": result["seconds"],
    }


def main(output, source_commit):
    output.mkdir(parents=True, exist_ok=False)
    started = time.perf_counter()
    before = inventory()
    targets = json.loads(TARGETS.read_text())["targets"]
    budget = H.Budget()
    result = {
        "schema": "hepta.hcsn.fast-inverse.qualification.v1",
        "execution_id": os.environ.get("HCSN_EXECUTION_ID", str(uuid.uuid4())),
        "provider": os.environ.get("HCSN_EXECUTION_PROVIDER", "unspecified CPU"),
        "started_at_utc": datetime.now(timezone.utc).isoformat(),
        "source_commit": source_commit, "source_sha256": before,
        "target_sha256": TARGET_SHA256, "target_root_tolerance": H.TOLERANCE,
        "predeclared_update_count": 2, "truth_files_accessed": False,
        "modes": [], "negative_control": None,
        "budget": {"strict_requests": 60, "fast_requests": 40, "pre_call_seconds": 180},
        "scope": "The five previously published numeric calibration targets and two admission controls, not a new generalization panel. No BP or parameter-gradient calculation during proposals. Frozen A and domain proof have prior derivative/precomputation cost.",
        "performance_scope": "One sequential run per mode; shared strict and fast centers are included. No statistical speed or whole-network claim.",
    }
    oracles, fast_observers, contexts = [], [], []
    try:
        for mode in ("strict_interval", "r11_binary64", "r11_hia_gaussian"):
            budget.check()
            mode_started = time.perf_counter()
            record = {"mode": mode, "results": [], "summary": [], "state": "starting"}
            result["modes"].append(record)
            oracle = H.StrictOracle(budget)
            oracles.append(oracle)
            context = {"record": record, "oracle": oracle, "fast": None, "started": mode_started}
            contexts.append(context)
            engine = H.S.TargetInverse(oracle)
            fast = None if mode == "strict_interval" else H.FastObserver(mode, budget)
            context["fast"] = fast
            if fast is not None:
                fast_observers.append(fast)
            hybrid = None if fast is None else H.HybridInverse(engine, fast)
            record["state"] = "running_targets"
            for target in targets:
                budget.check()
                record["active_target"] = target["name"]
                target_record = {"name": target["name"], "state": "started"}
                record["results"].append(target_record)
                try:
                    value = (engine.solve(target["target"], tolerance=H.TOLERANCE)
                             if hybrid is None else hybrid.solve(target["target"]))
                    target_record["result"] = value
                except Exception as error:
                    target_record.update(state="failed", error_type=type(error).__name__, error=str(error))
                    raise
                finally:
                    if hybrid is not None and hybrid.last_result is not None:
                        target_record["result"] = hybrid.last_result
                target_record["state"] = "completed"
                summary = row_summary(target, value, hybrid is None)
                record["summary"].append(summary)
                print(json.dumps({"mode": mode, **summary}), flush=True)
            record["state"] = "completed"
            context["finished"] = time.perf_counter()
            record.pop("active_target", None)
        # This negative candidate is attached before its optional endpoint diagnostic.
        negative_record = {"state": "starting", "target_name": "clean_d2",
                           "bias": [0., 1e-10, 0., 0., 0., 0., 0.], "result": None}
        result["negative_control"] = negative_record
        bad_started = time.perf_counter()
        oracle = H.StrictOracle(budget)
        oracles.append(oracle)
        context = {"record": negative_record, "oracle": oracle, "fast": None, "started": bad_started}
        contexts.append(context)
        engine = H.S.TargetInverse(oracle)
        bias = np.zeros(7); bias[1] = 1e-10
        fast = H.FastObserver("r11_binary64", budget, observation_bias=bias)
        context["fast"] = fast
        fast_observers.append(fast)
        hybrid = H.HybridInverse(engine, fast)
        target = next(row for row in targets if row["name"] == "clean_d2")
        try:
            negative = hybrid.solve(target["target"])
            negative_record["result"] = negative
        finally:
            if hybrid.last_result is not None:
                negative_record["result"] = hybrid.last_result
        negative_record["state"] = "endpoint_diagnostic"
        apparent = None
        if negative.get("candidate") is not None and H.S.in_box(negative["candidate"]):
            values = fast.observe(negative["candidate"], "biased_endpoint_diagnostic")
            delta = hybrid.A @ (np.asarray(target["target"], dtype=float) - values)
            apparent = float(np.max(np.abs(delta)))
        negative_record["approximate_preconditioned_endpoint_residual"] = apparent
        negative_record["state"] = "completed"
        context["finished"] = time.perf_counter()
        # Public bias input must reject complex/boolean/shape/nonfinite values before native setup.
        count_before = budget.fast_requests
        invalid = [np.zeros(7, dtype=np.complex128), [True] + [0.] * 6,
                   [float("nan")] + [0.] * 6, [0.] * 6]
        guards = []
        for value in invalid:
            with warnings.catch_warnings(record=True) as caught:
                warnings.simplefilter("always")
                try:
                    H.FastObserver("r11_binary64", budget, observation_bias=value)
                    rejected = False
                except ValueError:
                    rejected = True
            guards.append({"type": type(value).__name__, "rejected": rejected, "warnings": len(caught)})
        result["bias_input_guards"] = {"cases": guards, "new_fast_requests": budget.fast_requests-count_before}
        checks = {
            "three_modes_completed": len(result["modes"]) == 3,
            "strict_baseline_five_targets": all(row["accepted"] for row in result["modes"][0]["summary"][:5]),
            "binary64_five_targets": all(row["accepted"] for row in result["modes"][1]["summary"][:5]),
            "hia_five_targets": all(row["accepted"] for row in result["modes"][2]["summary"][:5]),
            "all_admission_controls_preserved": all(
                mode["summary"][5]["status"] == "self_map_not_verified"
                and mode["summary"][6]["status"] == "proved_no_root_in_box"
                and all(row["new_strict_calls"] == 0 and row["new_fast_calls"] == 0 for row in mode["summary"][5:])
                for mode in result["modes"]),
            "biased_candidate_rejected_without_applying": negative["status"] == "rejected_by_strict_residual"
                and not negative["applied"] and negative["committed_coordinates"] == list(H.S.ZERO),
            "biased_apparent_residual_below_tolerance": apparent is not None and apparent <= float(H.TOLERANCE),
            "bias_inputs_rejected_before_queries": all(row["rejected"] and row["warnings"] == 0 for row in guards)
                and budget.fast_requests == count_before,
            "source_bytes_unchanged": inventory() == before,
            "within_frozen_budget": budget.strict_requests <= 60 and budget.fast_requests <= 40
                and time.perf_counter() - budget.started <= 180,
        }
        result["checks"] = checks
        result["accepted"] = all(checks.values())
    except Exception as error:
        result["failure"] = {"type": type(error).__name__, "message": str(error),
                             "traceback": traceback.format_exc()}
        result["accepted"] = False
    # All completed and failed requests remain reachable even if a mode ended halfway.
    for context in contexts:
        record, oracle, fast = context["record"], context["oracle"], context["fast"]
        record["strict_calls"] = oracle.calls
        record["strict_attempt_log"] = oracle.attempt_log
        record["strict_completed_calls"] = len(oracle.calls)
        record["fast_calls"] = [] if fast is None else fast.calls
        record["fast_attempt_log"] = [] if fast is None else fast.attempt_log
        record["fast_completed_calls"] = 0 if fast is None else len(fast.calls)
        record["gaussian_calls"] = None if fast is None else {
            "cdf": fast.cdf_calls, "logcdf": fast.logcdf_calls,
            "native_calls": None if fast.native is None else fast.native.calls,
            "maximum_abs_argument": fast.maximum_abs_gaussian_argument,
        }
        record["seconds_including_shared_centers"] = context.get("finished", time.perf_counter())-context["started"]
        record["time_scope"] = "Elapsed interval for this mode, including shared centers, initialization, queries and logging; completed modes exclude later modes."
    result["strict_attempted_requests"] = budget.strict_requests
    result["fast_attempted_requests"] = budget.fast_requests
    result["strict_completed_requests"] = sum(len(oracle.calls) for oracle in oracles)
    result["fast_completed_requests"] = sum(len(observer.calls) for observer in fast_observers)
    result["runtime_seconds"] = time.perf_counter() - started
    result["environment"] = {"python": platform.python_version(), "numpy": np.__version__,
        "scipy": scipy.__version__, "mpmath": mp.__version__, "system": platform.system(),
        "machine": platform.machine(), "openblas_threads": os.environ.get("OPENBLAS_NUM_THREADS"),
        "omp_threads": os.environ.get("OMP_NUM_THREADS")}
    (output / "RESULTS.json").write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
    print(json.dumps({k: result.get(k) for k in
                     ("execution_id", "accepted", "checks", "strict_attempted_requests",
                      "fast_attempted_requests", "runtime_seconds", "failure")}))
    return 0 if result["accepted"] else 1


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--source-commit", required=True)
    args = parser.parse_args()
    if len(args.source_commit) != 40 or any(c not in "0123456789abcdef" for c in args.source_commit):
        raise ValueError("Full lowercase source commit required")
    raise SystemExit(main(args.output_dir, args.source_commit))
