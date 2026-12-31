"""Bounded, predeclared two-shard qualification of phase-conditioned shooting."""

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
_SPEC = importlib.util.spec_from_file_location("phase_orbit_qualification_model", HERE / "model.py")
MODEL = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(MODEL)
SOURCE_PATHS = [
    "tools/hcsn/phase_orbit_20261230_r2/model.py",
    "tools/hcsn/phase_orbit_20261230_r2/qualify.py",
    "tools/hcsn/phase_orbit_20261230_r2/PROTOCOL_ZH.md",
    "tools/hcsn/phase_orbit_20261230_r2/REFINEMENT_ADDENDUM_ZH.md",
    "tools/hcsn/phase_network_20261230/model.py",
    "tools/hcsn/phase_network_20261230/feature_chart.py",
    "tools/hcsn/phase_network_20261230/PERIODIC_TRAINING.json",
    "tools/hcsn/feature_gauge_20261230/gauge.py",
    "tools/hcsn/parameter_gauge_20261230/gauge.py",
    "tools/hcsn/parameter_flow_20261230/model.py",
    "tools/hcsn/calibrated_operator_r11_20261031/numerics/kernel.py",
]
STEPS = (2e-4, 5e-5)
RELATIVE_LIMIT = 5e-4
REFINEMENT_VALUE_LIMIT = 2e-8
REFINEMENT_LOSS_LIMIT = 2e-10
REFINEMENT_DERIVATIVE_RELATIVE_LIMIT = 2e-6
REFINEMENT_DERIVATIVE_ABSOLUTE_LIMIT = 2e-7


def encode(value):
    if isinstance(value, np.ndarray):
        return value.tolist()
    if isinstance(value, np.generic):
        return value.item()
    raise TypeError(type(value).__name__)


def hashes():
    return {path: hashlib.sha256((ROOT / path).read_bytes()).hexdigest() for path in SOURCE_PATHS}


def comparison(analytic, numeric):
    analytic, numeric = np.asarray(analytic), np.asarray(numeric)
    absolute = np.linalg.norm(analytic - numeric)
    scale = max(float(np.linalg.norm(analytic)), float(np.linalg.norm(numeric)), 1e-14)
    return {"relative_l2_error": float(absolute / scale), "l2_absolute_error": float(absolute),
            "max_abs_error": float(np.max(abs(analytic - numeric))),
            "analytic_l2_norm": float(np.linalg.norm(analytic)), "numeric_l2_norm": float(np.linalg.norm(numeric))}


def brief_orbit(orbit):
    retained = ("unknown", "initial", "period", "residual", "residual_max_abs",
                "phase_crossing", "singular_values", "floquet", "guaranteed_lower_bounds",
                "minimum_sampled_log_distance", "trace")
    return {key: orbit[key] for key in retained}


def qualify(profile, output):
    output = Path(output)
    manifest = hashes()
    budget = MODEL.IntegrationBudget(maximum_calls=180, maximum_seconds=480.)
    solver = MODEL.PeriodicOrbit(budget)
    refined_solver = None
    columns = np.arange(7) if profile == "lower" else np.arange(7, 14)
    scales = np.tile(MODEL.SCALES, 2)
    result = {
        "schema": "hepta.hcsn.phase-orbit-qualification.v1",
        "execution_id": str(uuid.uuid4()),
        "started_at_utc": datetime.now(timezone.utc).isoformat(),
        "provider": os.environ.get("HCSN_EXECUTION_PROVIDER", "local CPU"),
        "source_commit": os.environ.get("HCSN_SOURCE_COMMIT"),
        "profile": profile, "columns": columns,
        "protocol_commit": "688991f83df2a966d7126a603f3ef5c7534a26b7",
        "refinement_addendum_commit": "03650f2f08a6ffd24f9155e97a57e4062bd85a03",
        "status": "running",
        "scope": "Local numerical branch qualification, not an interval proof of existence or uniqueness.",
        "versions": {"python": platform.python_version(), "numpy": np.__version__, "scipy": scipy.__version__},
        "source_sha256": manifest, "phases": MODEL.PHASES, "target": MODEL.TARGET,
        "financial_scales": MODEL.SCALES, "steps": STEPS,
        "budget": {"maximum_integrations": 180, "maximum_seconds_checked_before_call": 480,
                   "external_cloud_deadline_is_separate": True},
        "state_dimensions": {"physical": 4, "bordered_unknowns": 5,
                             "original_one_segment_variational": 88,
                             "original_four_segment_variational": 100},
        "perturbations": [], "comparisons": [], "checks": {},
    }

    def save():
        result.update(integrations=budget.calls, integration_count=len(budget.calls),
                      rhs_calls_total=sum(row["nfev"] or 0 for row in budget.calls),
                      point_flow_calls=solver.point_flow_calls + (refined_solver.point_flow_calls if refined_solver else 0),
                      elapsed_seconds=time.perf_counter() - budget.started)
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(json.dumps(result, default=encode, indent=2, allow_nan=False) + "\n")

    try:
        result["active_case"] = "base"
        base = solver.solve(solver.base_eta, label=profile + ":base")
        sample = solver.sample(solver.base_eta, base, label=profile + ":base_samples")
        result.update(base_orbit=base, base_samples=sample)
        multipliers = base["floquet"]
        near = [x["distance_to_one"] < 2e-7 for x in multipliers]
        checks = result["checks"]
        checks.update(base_closure=base["residual_max_abs"] <= MODEL.RESIDUAL_TOLERANCE,
                      phase_transverse=base["phase_crossing"] > .02,
                      bordered_resolved=base["singular_values"][-1] > 1e-5,
                      exactly_one_simple_unit_multiplier=sum(near) == 1
                      and all(x["distance_to_one"] > .1 for x, selected in zip(multipliers, near) if not selected),
                      triangular_upper_period_null=float(np.max(abs(base["period_gradient"][1]))) <= 1e-9)
        if not all(checks.values()):
            raise RuntimeError("Base branch did not meet the predeclared checks")
        initial_analytic = base["initial_jacobian"][:, columns] * scales[columns]
        period_analytic = base["period_gradient"].reshape(14)[columns] * scales[columns]
        phase_analytic = sample["phase_jacobian"][:, :, columns] * scales[columns]
        loss_analytic = sample["gradient"].reshape(14)[columns] * scales[columns]
        save()

        for step in STEPS:
            initial_fd, period_fd, phase_fd, loss_fd = [], [], [], []
            for column in columns:
                signed = []
                for sign in (1, -1):
                    case = {"step": step, "column": int(column), "sign": sign,
                            "seed": base["unknown"].copy(), "status": "running"}
                    result["perturbations"].append(case)
                    result["active_case"] = {"step": step, "column": int(column), "sign": sign}
                    eta = solver.base_eta.copy()
                    eta.reshape(14)[column] += sign * step * scales[column]
                    case["eta"] = eta.copy()
                    save()
                    label = profile + ":" + str(step) + ":" + str(column) + ":" + str(sign)
                    perturbed = solver.solve(eta, seed=base["unknown"], label=label)
                    observed = solver.sample(eta, perturbed, gradient=False, label=label + ":samples")
                    case.update(status="completed", orbit=brief_orbit(perturbed), samples=observed)
                    signed.append((perturbed, observed))
                    save()
                plus, minus = signed
                initial_fd.append((plus[0]["initial"].reshape(4) - minus[0]["initial"].reshape(4)) / (2 * step))
                period_fd.append((plus[0]["period"] - minus[0]["period"]) / (2 * step))
                phase_fd.append((plus[1]["states"] - minus[1]["states"]) / (2 * step))
                loss_fd.append((plus[1]["loss"] - minus[1]["loss"]) / (2 * step))
            initial_fd = np.stack(initial_fd, axis=-1)
            period_fd = np.asarray(period_fd)
            phase_fd = np.stack(phase_fd, axis=-1)
            loss_fd = np.asarray(loss_fd)
            row = {"step": step,
                   "numeric_initial_jacobian_scaled": initial_fd,
                   "numeric_period_gradient_scaled": period_fd,
                   "numeric_phase_jacobian_scaled": phase_fd,
                   "numeric_loss_gradient_scaled": loss_fd,
                   "initial": comparison(initial_analytic, initial_fd),
                   "period": comparison(period_analytic, period_fd),
                   "phase": comparison(phase_analytic, phase_fd),
                   "loss": comparison(loss_analytic, loss_fd),
                   "negative_controls": {}}
            for name in ("frozen_initial_gradient", "frozen_period_gradient",
                         "frozen_initial_and_period_gradient"):
                wrong = sample[name].reshape(14)[columns] * scales[columns]
                row["negative_controls"][name] = comparison(wrong, loss_fd)
            result["comparisons"].append(row)
            tag = str(step)
            checks["initial_fd_" + tag] = row["initial"]["relative_l2_error"] <= RELATIVE_LIMIT
            checks["phase_fd_" + tag] = row["phase"]["relative_l2_error"] <= RELATIVE_LIMIT
            checks["loss_fd_" + tag] = row["loss"]["relative_l2_error"] <= RELATIVE_LIMIT
            if profile == "lower":
                checks["period_fd_" + tag] = row["period"]["relative_l2_error"] <= RELATIVE_LIMIT
            else:
                checks["period_fd_null_" + tag] = float(np.max(abs(period_fd))) <= 2e-4
            save()

        if profile == "lower":
            result["active_case"] = "tenfold_ode_tolerance_refinement"
            refined_solver = MODEL.PeriodicOrbit(budget, tolerance_factor=.1)
            refined = refined_solver.solve(refined_solver.base_eta, seed=base["unknown"], label="refined:base")
            refined_sample = refined_solver.sample(refined_solver.base_eta, refined, label="refined:samples")
            result["tolerance_refinement"] = {
                "factor": .1, "shooting_residual_threshold_unchanged": MODEL.RESIDUAL_TOLERANCE,
                "orbit": brief_orbit(refined),
                "refined_samples": refined_sample,
                "refined_initial_jacobian": refined["initial_jacobian"],
                "refined_period_gradient": refined["period_gradient"],
                "phase_states_max_abs_change": float(np.max(abs(refined_sample["states"] - sample["states"]))),
                "loss_abs_change": abs(refined_sample["loss"] - sample["loss"]),
                "period_abs_change": abs(refined["period"] - base["period"]),
                "initial_max_abs_change": float(np.max(abs(refined["initial"] - base["initial"]))),
                "initial_derivatives": comparison(base["initial_jacobian"] * scales,
                                                   refined["initial_jacobian"] * scales),
                "period_derivatives": comparison(base["period_gradient"] * MODEL.SCALES,
                                                  refined["period_gradient"] * MODEL.SCALES),
                "phase_derivatives": comparison(sample["phase_jacobian"] * scales,
                                                 refined_sample["phase_jacobian"] * scales),
                "loss_derivatives": comparison(sample["gradient"] * MODEL.SCALES,
                                                refined_sample["gradient"] * MODEL.SCALES),
            }
            checks["tenfold_ode_tolerance_run_completed"] = True
            refinement = result["tolerance_refinement"]
            refinement["predeclared_limits"] = {
                "period_initial_phase_state_abs": REFINEMENT_VALUE_LIMIT,
                "loss_abs": REFINEMENT_LOSS_LIMIT,
                "scaled_derivative_relative_l2": REFINEMENT_DERIVATIVE_RELATIVE_LIMIT,
                "scaled_derivative_max_abs": REFINEMENT_DERIVATIVE_ABSOLUTE_LIMIT,
            }
            checks["refined_period_value_stable"] = refinement["period_abs_change"] <= REFINEMENT_VALUE_LIMIT
            checks["refined_initial_value_stable"] = refinement["initial_max_abs_change"] <= REFINEMENT_VALUE_LIMIT
            checks["refined_phase_values_stable"] = refinement["phase_states_max_abs_change"] <= REFINEMENT_VALUE_LIMIT
            checks["refined_loss_value_stable"] = refinement["loss_abs_change"] <= REFINEMENT_LOSS_LIMIT
            for name in ("initial_derivatives", "period_derivatives", "phase_derivatives", "loss_derivatives"):
                value = refinement[name]
                checks["refined_" + name + "_stable"] = (
                    value["relative_l2_error"] <= REFINEMENT_DERIVATIVE_RELATIVE_LIMIT
                    and value["max_abs_error"] <= REFINEMENT_DERIVATIVE_ABSOLUTE_LIMIT)
            checks["refined_root_admitted"] = (
                refined["residual_max_abs"] <= MODEL.RESIDUAL_TOLERANCE
                and refined["phase_crossing"] > .02
                and solver.inside_branch(refined["unknown"])
                and refined["singular_values"][-1] > 1e-5)
            checks["refined_samples_and_domain_admitted"] = (
                refined_sample["phase_sample_closure_max_abs"] <= MODEL.RESIDUAL_TOLERANCE
                and refined["minimum_sampled_log_distance"] > 0
                and refined_sample["minimum_sampled_log_distance"] > 0
                and np.min(refined["guaranteed_lower_bounds"]) > 0
                and np.min(refined_sample["guaranteed_lower_bounds"]) > 0)

        checks["all_28_perturbed_roots_completed"] = len(result["perturbations"]) == 28 and all(
            row["status"] == "completed" for row in result["perturbations"])
        checks["all_perturbed_roots_on_declared_branch"] = all(
            row["orbit"]["residual_max_abs"] <= MODEL.RESIDUAL_TOLERANCE
            and row["orbit"]["phase_crossing"] > .02
            and solver.inside_branch(row["orbit"]["unknown"]) for row in result["perturbations"])
        all_orbits = [base] + [row["orbit"] for row in result["perturbations"]]
        all_samples = [sample] + [row["samples"] for row in result["perturbations"]]
        checks["whole_asset_maps_in_continuation"] = all(
            np.min(row["guaranteed_lower_bounds"]) > 0 for row in all_orbits + all_samples)
        checks["all_sampled_margins_positive"] = all(
            row["minimum_sampled_log_distance"] > 0 for row in all_orbits + all_samples)
        checks["phase_sample_closures"] = all(
            row["phase_sample_closure_max_abs"] <= MODEL.RESIDUAL_TOLERANCE for row in all_samples)
        result.update(status="completed", active_case=None)
    except Exception as error:
        result.update(status="failed", error=type(error).__name__ + ": " + str(error),
                      traceback=traceback.format_exc())
        if isinstance(error, MODEL.OrbitFailure):
            result["failed_newton_trace"] = error.trace
        if result["perturbations"] and result["perturbations"][-1]["status"] == "running":
            result["perturbations"][-1].update(status="failed", error=result["error"])
    try:
        result["checks"]["source_bytes_unchanged"] = manifest == hashes()
    except Exception as error:
        result["checks"]["source_bytes_unchanged"] = False
        result["source_check_error"] = type(error).__name__ + ": " + str(error)
    result["acceptance"] = result["status"] == "completed" and all(result["checks"].values())
    save()
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--profile", choices=("lower", "upper"), required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    result = qualify(args.profile, args.output)
    print(json.dumps({"execution_id": result["execution_id"], "profile": args.profile,
                      "status": result["status"], "acceptance": result["acceptance"],
                      "integrations": result["integration_count"], "seconds": result["elapsed_seconds"],
                      "error": result.get("error")}))
    return 0 if result["acceptance"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
