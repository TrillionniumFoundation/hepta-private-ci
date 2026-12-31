"""Failure-retention regression for the frozen fast-inverse driver, using stubs only."""
import argparse
from contextlib import ExitStack, redirect_stdout
import hashlib
import importlib
import io
import json
import os
from pathlib import Path
import sys
import time
import uuid
import warnings
from unittest.mock import patch

import mpmath as mp
import numpy as np

FROZEN_COMMIT = "4174ad8c08018d41f873abb4448fe2b29d6d7a56"


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def run_case(Q, directory, scenario):
    H = Q.H
    targets = json.loads(Q.TARGETS.read_text())["targets"]
    target_indices = {H.S.vector(t["target"]): i for i, t in enumerate(targets)}
    state = {"mode": "strict_interval", "target": 0, "biased": False,
             "synthetic_point_calls": 0, "synthetic_fast_calls": 0}
    zeros = list(H.S.ZERO)

    def point_stub(z):
        state["synthetic_point_calls"] += 1
        if scenario == "mid_mode" and state["mode"] == "r11_binary64" and state["target"] == 1:
            raise RuntimeError("INJECTED_MID_MODE_STRICT_FAILURE")
        return [mp.iv.mpf(0) for _ in range(7)]

    class SyntheticEngine:
        def __init__(self, oracle):
            self.oracle = oracle
            self.q = mp.iv.mpf(".5")
            self.center_values = oracle.observe(H.S.ZERO, "synthetic_shared_center")

        def admission(self, target):
            state["target"] = target_indices[H.S.vector(target)]
            index = state["target"]
            status = ("self_map_not_verified" if index == 5 else
                      "proved_no_root_in_box" if index == 6 else "admitted")
            return {"status": status, "scope": "synthetic admission fixture"}

        def residual(self, target, values):
            entries = [mp.iv.mpf("1e-6" if state["biased"] and i == 0 else "0")
                       for i in range(7)]
            return entries, entries

        def solve(self, target, *, tolerance):
            gate = self.admission(target)
            if gate["status"] != "admitted":
                return {"status": gate["status"], "updates": 0, "new_oracle_calls": 0, "seconds": 0.}
            self.oracle.observe(H.S.ZERO, "synthetic_strict_update")
            return {"status": "converged", "updates": 1, "new_oracle_calls": 1,
                    "seconds": 0., "root_distance_simple_upper": 0.}

    class SyntheticFast:
        def __init__(self, mode, budget, *, observation_bias=None):
            self.mode, self.budget, self.native = mode, budget, None
            state["mode"] = mode
            state["biased"] = observation_bias is not None
            self.calls, self.attempt_log = [], []
            self.cdf_calls = self.logcdf_calls = 0
            self.maximum_abs_gaussian_argument = 0.

        def observe(self, z, purpose):
            self.budget.request("fast")
            attempt = {"purpose": purpose, "coordinates": list(z), "status": "started"}
            self.attempt_log.append(attempt)
            began = time.perf_counter()
            try:
                state["synthetic_fast_calls"] += 1
                if scenario == "negative_diagnostic" and purpose == "biased_endpoint_diagnostic":
                    raise RuntimeError("INJECTED_NEGATIVE_DIAGNOSTIC_FAILURE")
                # Return the current target as a fake observation. The real hybrid still
                # reuses its first cached center, so later candidates need not be zero.
                # This is only a record-retention fixture, not a finance model.
                values = np.asarray(targets[state["target"]]["target"], dtype=np.float64)
                self.calls.append({"purpose": purpose, "coordinates": list(z),
                                   "values": values.tolist(), "synthetic": True})
                attempt["status"] = "completed"
                return values
            except Exception as error:
                attempt.update(status="failed", error_type=type(error).__name__, error=str(error))
                raise
            finally:
                attempt["seconds"] = time.perf_counter() - began

    env = {"HCSN_EXECUTION_PROVIDER": "Synthetic failure-injection driver; zero financial evaluation",
           "HCSN_EXECUTION_ID": str(uuid.uuid4())}
    captured = io.StringIO()
    with ExitStack() as stack:
        stack.enter_context(patch.object(H.S.C, "point_observer", point_stub))
        stack.enter_context(patch.object(H.S, "TargetInverse", SyntheticEngine))
        stack.enter_context(patch.object(H, "FastObserver", SyntheticFast))
        stack.enter_context(patch.dict(os.environ, env))
        stack.enter_context(redirect_stdout(captured))
        return_code = Q.main(directory, FROZEN_COMMIT)
    raw = (directory / "RESULTS.json").read_text()
    result = json.loads(raw)
    records = list(result["modes"])
    if result["negative_control"] is not None:
        records.append(result["negative_control"])
    checks = {
        "driver_records_failure": return_code == 1 and result["accepted"] is False
            and result["failure"]["type"] == "RuntimeError",
        "all_attempt_counts_recoverable": sum(len(row["strict_attempt_log"]) for row in records)
            == result["strict_attempted_requests"]
            and sum(len(row["fast_attempt_log"]) for row in records) == result["fast_attempted_requests"],
        "all_completed_counts_recoverable": sum(len(row["strict_calls"]) for row in records)
            == result["strict_completed_requests"]
            and sum(len(row["fast_calls"]) for row in records) == result["fast_completed_requests"],
        "first_mode_completed_rows_preserved": len(result["modes"][0]["results"]) == 7
            and all(row["state"] == "completed" for row in result["modes"][0]["results"]),
    }
    if scenario == "mid_mode":
        active = result["modes"][1]
        partial = active["results"][-1]
        checks.update(
            correct_mid_mode_failure=result["failure"]["message"] == "INJECTED_MID_MODE_STRICT_FAILURE",
            completed_prior_target_preserved=len(active["summary"]) == 1
                and active["results"][0]["state"] == "completed",
            failed_active_target_identified=active["active_target"] == targets[1]["name"]
                and partial["state"] == "failed",
            real_hybrid_partial_candidate_retained=len(partial["result"]["trace"]) == 2
                and partial["result"]["trace"][-1]["proposed_coordinates"]
                    == active["strict_attempt_log"][-1]["coordinates"]
                and H.S.in_box(partial["result"]["trace"][-1]["proposed_coordinates"])
                and partial["result"]["applied"] is False,
            failed_real_strict_attempt_retained=active["strict_attempt_log"][-1]["status"] == "failed"
                and active["strict_attempt_log"][-1]["purpose"] == "hybrid_terminal"
                and result["strict_attempted_requests"] == result["strict_completed_requests"] + 1,
        )
    else:
        negative = result["negative_control"]
        candidate = negative["result"]
        checks.update(
            correct_diagnostic_failure=result["failure"]["message"] == "INJECTED_NEGATIVE_DIAGNOSTIC_FAILURE",
            all_three_modes_preserved=len(result["modes"]) == 3
                and all(row["state"] == "completed" and len(row["summary"]) == 7 for row in result["modes"]),
            rejected_candidate_retained=negative["state"] == "endpoint_diagnostic"
                and candidate["status"] == "rejected_by_strict_residual"
                and candidate["candidate"] == zeros and candidate["committed_coordinates"] == zeros
                and candidate["applied"] is False,
            failed_extra_fast_attempt_retained=negative["fast_attempt_log"][-1]["status"] == "failed"
                and negative["fast_attempt_log"][-1]["purpose"] == "biased_endpoint_diagnostic"
                and result["fast_attempted_requests"] == result["fast_completed_requests"] + 1,
            original_candidate_queries_preserved=len(negative["strict_calls"]) == 2
                and len(negative["fast_calls"]) == 2,
        )
    return {"scenario": scenario, "checks": checks, "accepted": all(checks.values()),
            "scientific_or_native_queries": 0, "synthetic_counts": state,
            "driver_result_sha256": digest(directory / "RESULTS.json"),
            "driver_result_path": str(directory / "RESULTS.json"),
            "driver_source_commit": result["source_commit"],
            "strict_attempted": result["strict_attempted_requests"],
            "strict_completed": result["strict_completed_requests"],
            "fast_attempted": result["fast_attempted_requests"],
            "fast_completed": result["fast_completed_requests"],
            "captured_stdout": captured.getvalue()}


def main(source_root, output):
    source_root = source_root.resolve(strict=True)
    output.mkdir(parents=True, exist_ok=False)
    sys.path.insert(0, str(source_root))
    Q = importlib.import_module("tools.hcsn.feature_fast_inverse_20261230_r2.qualify")
    H = Q.H
    before = Q.inventory()
    own_files = {str(path.relative_to(source_root)): digest(path)
                 for path in (H.HERE / "model.py", H.HERE / "qualify.py", H.HERE / "FROZEN_INPUTS.json")}
    manifest = json.loads((H.HERE / "FROZEN_INPUTS.json").read_text())
    expected = {row["path"]: row["sha256"] for row in manifest["files"] if row.get("sha256")}
    if any(before[p] != h for p, h in expected.items()):
        raise ValueError("Frozen runtime bytes differ")
    cases = [run_case(Q, output / name, name) for name in ("mid_mode", "negative_diagnostic")]

    invalid = [np.zeros(7, dtype=np.complex64), np.zeros(7, dtype=np.complex128),
               np.array(0j), [True] + [0.] * 6, [float("nan")] + [0.] * 6, [0.] * 6]
    guards = []
    native_initializations = []
    def native_forbidden(*args, **kwargs):
        native_initializations.append(True)
        raise AssertionError("Native initialization must not be reached by invalid bias")
    with patch.object(H.SERVICE, "ServiceGaussian", native_forbidden):
        for value in invalid:
            budget = H.Budget()
            with warnings.catch_warnings(record=True) as caught:
                warnings.simplefilter("always")
                try:
                    H.FastObserver("r11_hia_gaussian", budget, observation_bias=value)
                    rejected = False
                except ValueError:
                    rejected = True
            guards.append({"type": str(getattr(value, "dtype", type(value).__name__)),
                           "rejected": rejected, "warnings": len(caught),
                           "fast_requests": budget.fast_requests})

    valid = []
    for value in (np.zeros(7, dtype=np.float32), np.zeros(7, dtype=np.float64), [0] * 7):
        budget = H.Budget()
        observer = H.FastObserver("r11_binary64", budget, observation_bias=value)
        valid.append({"type": str(getattr(value, "dtype", type(value).__name__)),
                      "accepted_without_query": budget.fast_requests == 0 and not observer.calls})

    # Exercise the real FastObserver failure wrapper while replacing the constructor
    # before it can evaluate any financial expression.
    budget = H.Budget()
    observer = H.FastObserver("r11_binary64", budget)
    def constructor_failure(params):
        raise RuntimeError("INJECTED_BEFORE_FINANCIAL_CONSTRUCTION")
    with patch.object(observer.kernel, "FullHX", constructor_failure):
        try:
            observer.observe(H.S.ZERO, "synthetic_constructor_failure")
            caught_failure = False
        except RuntimeError as error:
            caught_failure = str(error) == "INJECTED_BEFORE_FINANCIAL_CONSTRUCTION"
    actual_wrapper = {"caught": caught_failure, "attempts": observer.attempt_log,
                      "completed": len(observer.calls), "budget_requests": budget.fast_requests,
                      "cdf_calls": observer.cdf_calls, "logcdf_calls": observer.logcdf_calls}
    after = Q.inventory()
    checks = {
        "both_driver_fault_cases_pass": all(case["accepted"] for case in cases),
        "invalid_bias_rejected_without_warning_or_native_setup": not native_initializations
            and all(row["rejected"] and row["warnings"] == 0 and row["fast_requests"] == 0 for row in guards),
        "finite_real_biases_remain_admitted_without_queries": all(row["accepted_without_query"] for row in valid),
        "real_fast_attempt_wrapper_retains_failure": caught_failure and budget.fast_requests == 1
            and len(observer.attempt_log) == 1 and observer.attempt_log[0]["status"] == "failed"
            and not observer.calls and observer.cdf_calls == 0 and observer.logcdf_calls == 0,
        "frozen_source_bytes_unchanged": before == after,
    }
    report = {
        "schema": "hepta.hcsn.fast-inverse.failure-injection-review.v1",
        "execution_id": str(uuid.uuid4()), "reviewer": "source_model",
        "reviewer_sha256": digest(Path(__file__)), "reviewed_commit": FROZEN_COMMIT,
        "reviewed_source_sha256": own_files, "runtime_dependency_sha256": before,
        "new_financial_queries": 0, "new_native_evaluations": 0,
        "scope": "Real frozen qualifier, HybridInverse, StrictOracle and FastObserver failure wrapper; synthetic observation/strict-solver substitutes. No scientific qualification.",
        "cases": cases, "invalid_bias_guards": guards, "valid_bias_guards": valid,
        "real_fast_failure_wrapper": actual_wrapper, "checks": checks,
        "accepted": all(checks.values()),
        "environment": {"python": sys.version.split()[0], "numpy": np.__version__,
                        "mpmath": mp.__version__},
    }
    (output / "FAILURE_INJECTION_REVIEW.json").write_text(json.dumps(report, indent=2, allow_nan=False) + "\n")
    print(json.dumps(report, allow_nan=False))
    return 0 if report["accepted"] else 1


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--source-root", type=Path, default=Path(__file__).resolve().parents[3])
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    raise SystemExit(main(args.source_root, args.output_dir))
