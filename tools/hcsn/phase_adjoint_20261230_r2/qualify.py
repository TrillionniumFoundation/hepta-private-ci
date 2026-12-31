"""Bounded adjoint/variational/finite-difference checks and actual call accounting."""

import argparse
from datetime import datetime, timezone
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import platform
import time
import uuid

import numpy as np
import scipy

HERE, ROOT = Path(__file__).resolve().parent, Path(__file__).resolve().parents[3]
_SPEC = importlib.util.spec_from_file_location("phase_adjoint_qualification_cases", HERE / "cases.py")
cases = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(cases)
M = cases.M
STEPS = (2e-4, 5e-5)
MAX_CALLS, MAX_SECONDS = 260, 900.


def source_paths():
    return [HERE / "model.py", HERE / "cases.py", HERE / "qualify.py", M.FEATURE_SOURCE,
            M.FC.HERE / "model.py", M.FC.FEATURE_SOURCE, M.FC.FEATURE.SOURCE,
            M.FC.FEATURE.TIME.FLOW_SOURCE, M.FC.FEATURE.PF.SOURCE, cases.REFERENCE]


def errors(actual, reference):
    actual, reference = np.asarray(actual), np.asarray(reference)
    difference = actual - reference
    return {"max_abs": float(np.max(abs(difference))),
            "relative_l2": float(np.linalg.norm(difference) / max(1e-14, np.linalg.norm(reference)))}


class Calls:
    def __init__(self):
        self.started, self.rows = time.perf_counter(), []

    def evaluate(self, case, method, **changes):
        if len(self.rows) >= MAX_CALLS or time.perf_counter() - self.started > MAX_SECONDS:
            raise RuntimeError("Declared qualification budget exhausted before model call")
        data = {key: case[key] for key in ("eta", "inputs", "target", "initial")}
        data.update(changes)
        started = time.perf_counter()
        if method == "adjoint":
            result = M.PhaseAdjoint(case["adapter"]).loss(**data)
            nfev = result["metrics"]["total_flow_evaluations"]
        else:
            result = case["adapter"].loss(**data, gradient=method == "variational")
            nfev = result["nfev"]
        self.rows.append({"case": case["name"], "method": method,
                          "seconds": time.perf_counter() - started, "nfev": nfev})
        return result


def compare_gradients(left, right):
    return {"parameters_scaled": errors(left["gradient"] * cases.SCALES,
                                         right["gradient"] * cases.SCALES),
            "inputs": errors(left["input_gradient"], right["input_gradient"]),
            "initial": errors(left["initial_gradient"], right["initial_gradient"])}


def qualify_case(case, calls):
    first_call = len(calls.rows)
    actual = calls.evaluate(case, "adjoint")
    tangent = calls.evaluate(case, "variational")
    analytic = actual["gradient"] * cases.SCALES
    parameter_fd = []
    for step in STEPS:
        numeric = np.zeros_like(case["eta"])
        for index in np.ndindex(numeric.shape):
            delta = np.zeros_like(numeric)
            delta[index] = step * cases.SCALES[index[-1]]
            plus = calls.evaluate(case, "forward", eta=case["eta"] + delta)["loss"]
            minus = calls.evaluate(case, "forward", eta=case["eta"] - delta)["loss"]
            numeric[index] = (plus - minus) / (2 * step)
        parameter_fd.append({"step": step, "numeric_scaled": numeric,
                             **errors(analytic, numeric),
                             "per_layer": [errors(a, b) for a, b in zip(analytic, numeric)]})
    independent_fd = []
    if case["name"] == "short_nondefault_chart":
        for key, gradient_key in (("inputs", "input_gradient"), ("initial", "initial_gradient")):
            for step in STEPS:
                numeric = np.zeros_like(case[key])
                for index in np.ndindex(numeric.shape):
                    delta = np.zeros_like(numeric)
                    delta[index] = step
                    plus = calls.evaluate(case, "forward", **{key: case[key] + delta})["loss"]
                    minus = calls.evaluate(case, "forward", **{key: case[key] - delta})["loss"]
                    numeric[index] = (plus - minus) / (2 * step)
                independent_fd.append({"kind": key, "step": step, "numeric": numeric,
                                       **errors(actual[gradient_key], numeric)})
    else:
        for key, gradient_key, direction in (
                ("inputs", "input_gradient", np.cos(np.arange(len(case["inputs"])) + .3) / 3),
                ("initial", "initial_gradient", np.array([[.3, -.2], [.1, .4]]))):
            derivative = float(np.sum(actual[gradient_key] * direction))
            for step in STEPS:
                plus = calls.evaluate(case, "forward", **{key: case[key] + step * direction})["loss"]
                minus = calls.evaluate(case, "forward", **{key: case[key] - step * direction})["loss"]
                numeric = (plus - minus) / (2 * step)
                independent_fd.append({"kind": key + "_direction", "step": step,
                                       "direction": direction, "analytic": derivative, "numeric": numeric,
                                       **errors(derivative, numeric)})
    comparison = compare_gradients(actual, tangent)
    state_error = float(np.max(abs(actual["states"] - tangent["states"])))
    jump_error = max(float(np.max(abs(row["lambda_left"] - row["lambda_right"] - row["jump"])))
                     for row in actual["observation_jumps"])
    checks = {"all_gradient_blocks_match_variational": max(x["relative_l2"] for x in comparison.values()) < 3e-6,
              "same_observed_forward_trajectory": state_error < 2e-8,
              "all_14_parameter_fd_two_steps": all(max(row["relative_l2"], *(x["relative_l2"] for x in row["per_layer"])) < 3e-5 for row in parameter_fd),
              "input_initial_fd_two_steps": all(row["relative_l2"] < 3e-5 for row in independent_fd),
              "observation_jumps_applied": jump_error < 2e-14,
              "terminal_right_adjoint_zero": bool(np.array_equal(actual["observation_jumps"][-1]["lambda_right"], np.zeros(4))),
              "continuation_chart_admitted": bool(np.min(actual["guaranteed_log_distance_lower_bounds"]) > .01),
              "forward_dense_storage_recorded": actual["metrics"]["dense_storage"]["numpy_backing_array_bytes"] > 0}
    if case["name"] == "original_period":
        return_error = float(np.max(abs(actual["states"][-1, :2] - case["initial"][0])))
        checks["same_reference_cycle_lower_return"] = return_error < 5e-7
    else:
        return_error = None
    result = {"name": case["name"], "scope": case["scope"],
              "maturity": case["adapter"].chart.m_ref, "coupon_ref": case["adapter"].chart.coupon_ref,
              "segment_duration": case["adapter"].network.segment_duration,
              "horizon": len(case["inputs"]) * case["adapter"].network.segment_duration,
              "rtol": case["adapter"].network.rtol, "atol": case["adapter"].network.atol,
              "gains": case["adapter"].network.gains, "coupling": case["adapter"].network.coupling,
              "eta": case["eta"], "inputs": case["inputs"], "initial": case["initial"], "target": case["target"],
              "loss": actual["loss"], "states": actual["states"], "gradient": actual["gradient"],
              "input_gradient": actual["input_gradient"], "initial_gradient": actual["initial_gradient"],
              "variational_comparison": comparison, "state_max_abs_error": state_error,
              "parameter_finite_differences": parameter_fd, "input_initial_finite_differences": independent_fd,
              "observation_jumps": actual["observation_jumps"], "lower_return_max_abs_error": return_error,
              "guaranteed_lower_bounds": actual["guaranteed_log_distance_lower_bounds"],
              "minimum_sampled_log_distance": actual["minimum_sampled_log_distance"],
              "adjoint_metrics": actual["metrics"],
              "forward_variational_metrics": {"nfev": tangent["nfev"],
                  "timed_seconds": calls.rows[first_call + 1]["seconds"],
                  "integrated_state_dimension": 4 * (1 + 16 + len(case["inputs"]) + 4),
                  "returned_seven_chart_sensitivity_bytes": tangent["sensitivities"].nbytes},
              "checks": checks}
    return result, actual


def jump_and_coupling_controls(case, base, calls):
    records = []
    for name, index in (("terminal_only", len(case["inputs"]) - 1), ("internal_only", 1)):
        target = base["prediction"].copy()
        target[index] -= np.array([.03, -.02])
        actual = calls.evaluate(case, "adjoint", target=target)
        tangent = calls.evaluate(case, "variational", target=target)
        future = actual["input_gradient"][index + 1:]
        records.append({"name": name, "observation": index, "comparison": compare_gradients(actual, tangent),
                        "jump": actual["observation_jumps"][index]["jump"],
                        "expected_jump": np.r_[0., 0., np.array([.03, -.02]) / target.size],
                        "future_input_max_abs": float(np.max(abs(future))) if len(future) else 0.,
                        "preceding_input_norm": float(np.linalg.norm(actual["input_gradient"][:index + 1]))})
    coupling = case["adapter"].network.coupling
    try:
        case["adapter"].network.coupling = 0.
        detached = calls.evaluate(case, "adjoint")
        detached_tangent = calls.evaluate(case, "variational")
        direction = np.zeros_like(case["eta"])
        direction[0] = cases.SCALES * np.array([.3, -.2, .4, .1, -.3, .2, .2])
        rows = []
        for step in STEPS:
            plus = calls.evaluate(case, "forward", eta=case["eta"] + step * direction)["loss"]
            minus = calls.evaluate(case, "forward", eta=case["eta"] - step * direction)["loss"]
            rows.append({"step": step, "numeric_lower_layer_direction": (plus - minus) / (2 * step)})
    finally:
        case["adapter"].network.coupling = coupling
    checks = {"isolated_terminal_and_internal_jump": all(max(x["relative_l2"] for x in row["comparison"].values()) < 3e-6 and np.max(abs(row["jump"] - row["expected_jump"])) < 1e-14 for row in records),
              "internal_observation_has_no_future_input_gradient": records[1]["future_input_max_abs"] < 1e-14,
              "observation_controls_are_nontrivial": min(row["preceding_input_norm"] for row in records) > 1e-8,
              "coupled_lower_layer_gradient_nonzero": np.linalg.norm(base["gradient"][0] * cases.SCALES) > 1e-8,
              "detached_lower_parameters_and_initial_zero": max(np.max(abs(detached["gradient"][0])), np.max(abs(detached["initial_gradient"][0]))) < 1e-14,
              "detached_gradients_match_variational": max(x["relative_l2"] for x in compare_gradients(detached, detached_tangent).values()) < 3e-6,
              "detached_lower_direction_fd_zero": max(abs(row["numeric_lower_layer_direction"]) for row in rows) < 1e-10}
    return {"jump_controls": records, "detached_lower_gradient": detached["gradient"][0],
            "detached_lower_initial_gradient": detached["initial_gradient"][0],
            "detached_finite_differences": rows, "checks": checks}


def run(suite):
    started_at = datetime.now(timezone.utc).isoformat()
    fingerprint = lambda: {str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest() for p in source_paths()}
    before = fingerprint()
    frozen = {"model.py": "942d2365f16b9e818a661e46145481821ae840d2f258c82532239353abfab711",
              "feature_chart.py": "045465e951a6630b30b488ac4b47b871445e2bb2caebf95d5daff814bc9c710e"}
    for name, expected in frozen.items():
        if before[str((M.FC.HERE / name).relative_to(ROOT))] != expected:
            raise ValueError("Frozen source identity changed")
    calls, results = Calls(), []
    names = ["short_nondefault_chart"] + (["original_period", "three_reference_periods"] if suite == "full" else [])
    for name in names:
        case = cases.build_case(name)
        result, actual = qualify_case(case, calls)
        results.append(result)
        if name == "short_nondefault_chart":
            controls = jump_and_coupling_controls(case, actual, calls)
        if name == "three_reference_periods":
            refined = calls.evaluate(cases.build_case(name, tolerance_factor=.1), "adjoint")
            result["tenfold_tolerance_refinement"] = compare_gradients(refined, actual)
            result["checks"]["long_horizon_tolerance_refinement"] = max(x["relative_l2"] for x in result["tenfold_tolerance_refinement"].values()) < 3e-6
        print(json.dumps({"case": name, "checks": result["checks"], "completed_model_calls": len(calls.rows)}), flush=True)
    checks = {"all_case_checks": all(all(row["checks"].values()) for row in results),
              "all_jump_and_coupling_checks": all(controls["checks"].values()),
              "source_bytes_unchanged": before == fingerprint(),
              "declared_call_budget": len(calls.rows) <= MAX_CALLS}
    return {"schema": "hepta.hcsn.phase-adjoint.v1", "execution_id": str(uuid.uuid4()),
            "started_at_utc": started_at, "provider": os.environ.get("HCSN_EXECUTION_PROVIDER", "local audit CPU"),
            "suite": suite, "cases": results, "controls": controls, "source_sha256": before,
            "model_calls": calls.rows, "runtime_seconds": time.perf_counter() - calls.started,
            "budget": {"maximum_model_calls": MAX_CALLS, "maximum_seconds_checked_before_call": MAX_SECONDS},
            "performance_scope": "One sequential execution per comparison, not a statistical benchmark; dense trajectory storage grows with accepted forward steps.",
            "environment": {"python": platform.python_version(), "numpy": np.__version__, "scipy": scipy.__version__,
                            "openblas_threads": os.environ.get("OPENBLAS_NUM_THREADS"), "omp_threads": os.environ.get("OMP_NUM_THREADS")},
            "checks": checks, "acceptance": all(checks.values())}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--suite", choices=("short", "full"), default="short")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = run(args.suite)
    args.output.write_text(json.dumps(result, indent=2, allow_nan=False,
                                      default=lambda value: value.tolist() if isinstance(value, np.ndarray) else value.item()) + "\n")
    print(json.dumps({key: result[key] for key in ("execution_id", "suite", "acceptance", "checks", "runtime_seconds")}))
    raise SystemExit(0 if result["acceptance"] else 1)
