"""Run a protected periodic-response edit only after both gradient shards pass."""

import argparse
from datetime import datetime, timezone
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import platform
import time
import traceback
import uuid

import numpy as np
import scipy


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
ORBIT_COMMIT = "e4f92a0f14efe2f38e581cf4fc933f6e8f521f47"
PROTOCOL_COMMIT = "37f9927467a9e88f6ba181e278123c2fecc830cd"
PINNED_ORBIT = {
    "tools/hcsn/phase_network_20261230/model.py": "942d2365f16b9e818a661e46145481821ae840d2f258c82532239353abfab711",
    "tools/hcsn/phase_network_20261230/feature_chart.py": "045465e951a6630b30b488ac4b47b871445e2bb2caebf95d5daff814bc9c710e",
    "tools/hcsn/phase_network_20261230/PERIODIC_TRAINING.json": "393f61fd500e3213c4aadc4615cbaaa2c5e74157e16661bbe28cd91f3df9b93a",
    "tools/hcsn/feature_gauge_20261230/gauge.py": "d17a6e4ae20c6322c7ca06a5df54145074c0aeb6ee1ed9368cfded6002463e8d",
    "tools/hcsn/parameter_gauge_20261230/gauge.py": "8a0a4eb883512be0ac2c8809c186a1bd2b9d69bf8828cc99de55f51dfa0f76bb",
    "tools/hcsn/parameter_flow_20261230/model.py": "dad471364eb3a943b049916d43cc630b2933b9cc2f72ff62cb12c20244dd10f4",
    "tools/hcsn/calibrated_operator_r11_20261031/numerics/kernel.py": "1a7fb9480bca8fd127241b2488834bc682626f817469f8a69e07097f74adf4b6",
    "tools/hcsn/phase_orbit_20261230_r2/model.py": "e2fec176c85bc61273a80468391496cb26682504f570c1927fc6511737c53b64",
    "tools/hcsn/phase_orbit_20261230_r2/qualify.py": "b393fa725d9105c7e993ea5b57758046c05119c8edccc11ae7627bfdef138163",
    "tools/hcsn/phase_orbit_20261230_r2/PROTOCOL_ZH.md": "3c08b9a0434247afac8c045f38d0c2d1b0473b4ef26962cad9c93c64b18da7a3",
    "tools/hcsn/phase_orbit_20261230_r2/REFINEMENT_ADDENDUM_ZH.md": "a620e871fded0d4302cc3392ca0026c8d62a4c90d8be48a20bb5737108d151e2"
}
NEW_PATHS = [
    "tools/hcsn/phase_response_edit_20261230_r2/model.py",
    "tools/hcsn/phase_response_edit_20261230_r2/qualify.py",
    "tools/hcsn/phase_response_edit_20261230_r2/PROTOCOL_ZH.md",
    "tools/hcsn/phase_response_edit_20261230_r2/THEOREM_ZH.md",
    "tools/hcsn/phase_response_edit_20261230_r2/PREREQUISITE_ADDENDUM_ZH.md",
]


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


EDIT = load_module("periodic_response_linear_editor", HERE / "model.py")
ORBIT = load_module("periodic_response_frozen_orbit", HERE.parent / "phase_orbit_20261230_r2/model.py")


class PrerequisiteRejected(ValueError):
    pass


def encode(value):
    if isinstance(value, np.ndarray):
        return value.tolist()
    if isinstance(value, np.generic):
        return value.item()
    raise TypeError(type(value).__name__)


def source_hashes():
    return {path: hashlib.sha256((ROOT / path).read_bytes()).hexdigest()
            for path in list(PINNED_ORBIT) + NEW_PATHS}


def prerequisite(path, profile):
    path = Path(path)
    raw = path.read_bytes()
    result = json.loads(raw)
    expected_columns = list(range(7)) if profile == "lower" else list(range(7, 14))
    predicates = {
        "correct_schema": result.get("schema") == "hepta.hcsn.phase-orbit-qualification.v1",
        "correct_profile": result.get("profile") == profile,
        "correct_columns": result.get("columns") == expected_columns,
        "fixed_source_commit": result.get("source_commit") == ORBIT_COMMIT,
        "fixed_refinement_addendum": result.get("refinement_addendum_commit") == "03650f2f08a6ffd24f9155e97a57e4062bd85a03",
        "fixed_dependency_bytes": result.get("source_sha256") == PINNED_ORBIT,
        "complete_acceptance": result.get("acceptance") is True and result.get("status") == "completed",
        "all_recorded_checks_pass": bool(result.get("checks")) and all(v is True for v in result.get("checks", {}).values()),
        "all_28_periodic_resolves": len(result.get("perturbations", [])) == 28
        and all(row.get("status") == "completed" for row in result.get("perturbations", [])),
        "both_predeclared_steps": result.get("steps") == [.0002, .00005]
        and len(result.get("comparisons", [])) == 2,
        "named_execution": isinstance(result.get("execution_id"), str) and bool(result.get("execution_id")),
    }
    if profile == "lower":
        refinement_checks = (
            "tenfold_ode_tolerance_run_completed",
            "refined_period_value_stable", "refined_initial_value_stable",
            "refined_phase_values_stable", "refined_loss_value_stable",
            "refined_initial_derivatives_stable", "refined_period_derivatives_stable",
            "refined_phase_derivatives_stable", "refined_loss_derivatives_stable",
            "refined_root_admitted", "refined_samples_and_domain_admitted",
        )
        predicates["all_lower_refinement_gates"] = all(
            result.get("checks", {}).get(name) is True for name in refinement_checks)
    if not all(predicates.values()):
        raise PrerequisiteRejected(profile + " qualification not admitted: " +
                                   ", ".join(key for key, passed in predicates.items() if not passed))
    return {
        "profile": profile, "path": str(path), "sha256": hashlib.sha256(raw).hexdigest(),
        "execution_id": result["execution_id"], "source_commit": result["source_commit"],
        "provider": result.get("provider"), "checks": predicates,
    }


def short_orbit(root):
    retained = ("unknown", "initial", "period", "residual_max_abs", "phase_crossing", "singular_values",
                "floquet", "guaranteed_lower_bounds", "minimum_sampled_log_distance", "trace")
    return {key: root[key] for key in retained}


def qualify(lower_path, upper_path, output):
    output = Path(output)
    before = source_hashes()
    budget, solver = None, None
    result = {
        "schema": "hepta.hcsn.phase-response-edit.v1",
        "execution_id": str(uuid.uuid4()), "started_at_utc": datetime.now(timezone.utc).isoformat(),
        "provider": os.environ.get("HCSN_EXECUTION_PROVIDER", "local CPU"),
        "source_commit": os.environ.get("HCSN_SOURCE_COMMIT"), "protocol_commit": PROTOCOL_COMMIT,
        "source_sha256": before, "status": "blocked_pending_prerequisites", "acceptance": False,
        "scope": "Analytic-sensitivity local numeric response edit; no semantic knowledge or global learning claim.",
        "versions": {"python": platform.python_version(), "numpy": np.__version__, "scipy": scipy.__version__},
        "budget": {"maximum_integrations": 60, "maximum_seconds_checked_before_call": 240,
                   "external_deadline_is_separate": True},
        "target_increments": EDIT.ACTUAL_TARGET_INCREMENTS,
        "target_state": {"layer": "upper", "component": "z", "normalized_phase": .25,
                         "observation_scale": EDIT.STATE_TARGET_SCALE},
        "protection": "Lower seven parameters are fixed, protecting the lower autonomous periodic branch structurally.",
        "candidates": [], "checks": {},
    }

    def save():
        if budget is not None:
            result.update(integrations=budget.calls, integration_count=len(budget.calls),
                          rhs_calls_total=sum(row["nfev"] or 0 for row in budget.calls),
                          point_flow_calls=solver.point_flow_calls,
                          elapsed_seconds=time.perf_counter() - budget.started)
        else:
            result.update(integrations=[], integration_count=0, rhs_calls_total=0, point_flow_calls=0)
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(json.dumps(result, default=encode, indent=2, allow_nan=False) + "\n")

    def run_change(eta, seed, label, record):
        root = solver.solve(eta, seed=seed, label=label)
        record["orbit"] = short_orbit(root)
        sample = solver.sample(eta, root, gradient=False, label=label + ":samples")
        record.update(states=sample["states"], minimum_sampled_log_distance=sample["minimum_sampled_log_distance"],
                      guaranteed_lower_bounds=sample["guaranteed_lower_bounds"])
        if root["singular_values"][-1] <= 1e-5:
            raise EDIT.EditRejected("Edited bordered Jacobian fails the declared threshold")
        if np.min(root["guaranteed_lower_bounds"]) <= 0 or np.min(sample["guaranteed_lower_bounds"]) <= 0:
            raise EDIT.EditRejected("Edited asset map is outside strict continuation")
        return root, sample

    try:
        if any(before[path] != expected for path, expected in PINNED_ORBIT.items()):
            raise PrerequisiteRejected("Current periodic model or qualification bytes differ from the admitted source")
        result["prerequisites"] = [prerequisite(lower_path, "lower"), prerequisite(upper_path, "upper")]
        if result["prerequisites"][0]["execution_id"] == result["prerequisites"][1]["execution_id"]:
            raise PrerequisiteRejected("Two independent shard execution IDs are required")
        result["status"] = "running"
        budget = ORBIT.IntegrationBudget(maximum_calls=60, maximum_seconds=240.)
        solver = ORBIT.PeriodicOrbit(budget)
        base = solver.solve(solver.base_eta, label="edit:base")
        samples = solver.sample(solver.base_eta, base, label="edit:base_samples")
        scales = np.tile(ORBIT.SCALES, 2)
        c = samples["phase_jacobian"][0, 2] * scales / EDIT.STATE_TARGET_SCALE
        result.update(base_orbit=base, baseline_states=samples["states"], target_row=c,
                      coordinate_scales=scales, initial_target_value=float(samples["states"][0, 2]))
        result["checks"].update(
            base_bordered_resolved=base["singular_values"][-1] > 1e-5,
            base_continuation=np.min(base["guaranteed_lower_bounds"]) > 0,
        )
        if not all(result["checks"].values()):
            raise RuntimeError("Base no longer meets the declared periodic branch")
        save()

        for increment in EDIT.ACTUAL_TARGET_INCREMENTS:
            candidate = {"increment": increment, "status": "running", "seed": base["unknown"].copy()}
            result["candidates"].append(candidate)
            save()
            try:
                edit = EDIT.protected_minimum_norm(c, increment / EDIT.STATE_TARGET_SCALE)
                eta = solver.base_eta + (scales * edit["scaled_change"]).reshape(2, 7)
                candidate.update(linear_edit=edit, eta=eta.copy())
                root, sample = run_change(eta, base["unknown"], "edit:" + str(increment), candidate)
                changes = sample["states"] - samples["states"]
                residual = float(changes[0, 2] - increment)
                period_change = float(root["period"] - base["period"])
                lower_change = float(np.max(abs(changes[:, :2])))
                candidate.update(
                    status="completed", all_phase_state_changes=changes, raw_target_residual=residual,
                    raw_target_abs_error=abs(residual), relative_target_error=abs(residual) / increment,
                    normalized_squared_target_error=.5 * (residual / EDIT.STATE_TARGET_SCALE) ** 2,
                    before_normalized_squared_target_error=.5 * (increment / EDIT.STATE_TARGET_SCALE) ** 2,
                    lower_phase_max_abs_change=lower_change, period_change=period_change,
                    checks={"target_error": abs(residual) <= .15 * increment,
                            "lower_phase_protected": lower_change <= 5e-8,
                            "period_protected": abs(period_change) <= 5e-8,
                            "lower_parameters_identical": np.array_equal(eta[0], solver.base_eta[0]),
                            "positive_sampled_margin": sample["minimum_sampled_log_distance"] > 0},
                )
            except (EDIT.EditRejected, ORBIT.OrbitFailure, ValueError) as error:
                candidate.update(status="rejected", error=type(error).__name__ + ": " + str(error))
                if isinstance(error, ORBIT.OrbitFailure):
                    candidate["failed_newton_trace"] = error.trace
            save()

        result["negative_control"] = {"increment": EDIT.ACTUAL_TARGET_INCREMENTS[0], "status": "running"}
        negative = result["negative_control"]
        save()
        try:
            increment = EDIT.ACTUAL_TARGET_INCREMENTS[0]
            edit = EDIT.unprotected_minimum_norm(c, increment / EDIT.STATE_TARGET_SCALE)
            eta = solver.base_eta + (scales * edit["scaled_change"]).reshape(2, 7)
            negative.update(linear_edit=edit, eta=eta.copy(), seed=base["unknown"].copy(),
                            violates_lower_parameter_constraint=not np.array_equal(edit["scaled_change"][:7], np.zeros(7)))
            root, sample = run_change(eta, base["unknown"], "edit:unprotected_control", negative)
            changes = sample["states"] - samples["states"]
            negative.update(status="completed", all_phase_state_changes=changes,
                            raw_target_residual=float(changes[0, 2] - increment),
                            period_change=float(root["period"] - base["period"]),
                            lower_phase_max_abs_change=float(np.max(abs(changes[:, :2]))))
        except (EDIT.EditRejected, ORBIT.OrbitFailure, ValueError) as error:
            negative.update(status="rejected", error=type(error).__name__ + ": " + str(error))
            if isinstance(error, ORBIT.OrbitFailure):
                negative["failed_newton_trace"] = error.trace

        try:
            EDIT.protected_minimum_norm(np.r_[np.ones(7), np.zeros(7)], .005)
            result["degenerate_linear_control"] = {"rejected": False}
        except EDIT.EditRejected as error:
            result["degenerate_linear_control"] = {
                "rejected": True, "error": str(error),
                "scope": "Synthetic algebraic target restricted entirely to protected directions; not a financial orbit sample.",
            }
        checks = result["checks"]
        complete = len(result["candidates"]) == 3 and all(row["status"] == "completed" for row in result["candidates"])
        checks["all_three_edits_completed"] = complete
        checks["all_target_and_protection_conditions"] = complete and all(
            all(row["checks"].values()) for row in result["candidates"])
        checks["negative_control_preserved"] = negative["status"] in ("completed", "rejected")
        checks["degenerate_linear_target_rejected"] = result["degenerate_linear_control"]["rejected"]
        if complete:
            errors = [row["raw_target_abs_error"] for row in result["candidates"]]
            result["residual_scaling"] = []
            for index in (0, 1):
                previous, current = errors[index:index + 2]
                threshold = .4 * previous + 5e-9
                row = {"larger_increment": EDIT.ACTUAL_TARGET_INCREMENTS[index],
                       "smaller_increment": EDIT.ACTUAL_TARGET_INCREMENTS[index + 1],
                       "larger_error": previous, "smaller_error": current,
                       "ratio_if_larger_nonzero": current / previous if previous > 0 else None,
                       "threshold": threshold, "numeric_floor": 5e-9,
                       "above_numeric_floor": previous > 5e-9 and current > 5e-9,
                       "passes_declared_inequality": current <= threshold}
                result["residual_scaling"].append(row)
                checks["residual_halving_" + str(index)] = row["passes_declared_inequality"]
        result["status"] = "completed"
    except (PrerequisiteRejected, FileNotFoundError) as error:
        result.update(status="blocked_pending_prerequisites", error=type(error).__name__ + ": " + str(error))
    except Exception as error:
        result.update(status="failed", error=type(error).__name__ + ": " + str(error),
                      traceback=traceback.format_exc())
        if isinstance(error, ORBIT.OrbitFailure):
            result["failed_newton_trace"] = error.trace
    try:
        result["checks"]["source_bytes_unchanged"] = before == source_hashes()
    except Exception as error:
        result["checks"]["source_bytes_unchanged"] = False
        result["source_check_error"] = type(error).__name__ + ": " + str(error)
    result["acceptance"] = result["status"] == "completed" and all(result["checks"].values())
    save()
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--lower-qualification", required=True)
    parser.add_argument("--upper-qualification", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    result = qualify(args.lower_qualification, args.upper_qualification, args.output)
    print(json.dumps({"execution_id": result["execution_id"], "status": result["status"],
                      "acceptance": result["acceptance"], "integrations": result["integration_count"],
                      "error": result.get("error")}))
    return 0 if result["acceptance"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
