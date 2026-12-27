"""Execute the exact published true-QVI mean-field refinement protocol once."""

import argparse
import copy
import hashlib
import json
from pathlib import Path
import platform
import re
import sys
import time

import numpy as np
import scipy

from develop import serializable, write
import meanfield as model
import nonlinear


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
PROTOCOL = json.loads((HERE / "QUALIFICATION_PROTOCOL.json").read_text())
for key, value in {"target_residual": nonlinear.TARGET_RESIDUAL,
                   "maximum_iterations": nonlinear.MAX_ITERATIONS,
                   "maximum_backtracks": nonlinear.MAX_BACKTRACKS,
                   "armijo": nonlinear.ARMIJO}.items():
    if PROTOCOL["solver"][key] != value:
        raise ValueError("Frozen solver setting does not match protocol: " + key)
SOURCE_PATHS = [
    "research/hcsn_boundary_only_20261219/qvi_meanfield_v2/meanfield.py",
    "research/hcsn_boundary_only_20261219/qvi_meanfield_v2/nonlinear.py",
    "research/hcsn_boundary_only_20261219/qvi_meanfield_v2/develop.py",
    "research/hcsn_boundary_only_20261219/qvi_meanfield_v2/QUALIFICATION_PROTOCOL.json",
    "research/hcsn_boundary_only_20261219/qvi_meanfield_v2/run_qualification.py",
    "research/hcsn_boundary_only_20261219/qvi_meanfield_v1/QUALIFICATION_PROTOCOL.json",
    "research/hcsn_boundary_only_20261219/qvi_boundary_layer.py",
    "research/hcsn_audit_20261219/stationary_reset_qvi/two_regime_v1/two_regime.py",
    "research/hcsn_audit_20261219/stationary_reset_qvi/two_regime_v1/stationary_reset_qvi.py"
]


def max_error(left, right):
    return float(np.max(np.abs(np.asarray(left) - np.asarray(right))))


def assess(case, directory, protocol):
    p = copy.deepcopy(case)
    p["initial_centers"] = np.array([model.layer().inverse_boundary(physical, b)["center"]
                                     for physical, b in zip(p["physics"], p["initial_boundaries"])])
    static = copy.deepcopy(p)
    for key in ("bias", "call_weights", "risk_weights", "W", "input_amplitudes"):
        static[key] = np.zeros_like(static[key])
    records, fixed, dynamic = [], {}, {}
    call_index = 0

    def run(name, parameters, intervals, order, derivative):
        nonlocal call_index
        call_index += 1
        clock = time.perf_counter()
        try:
            trace = model.solve(parameters, intervals, order, sensitivities=derivative)
            elapsed = time.perf_counter() - clock
            write(directory / (name + ".json"), trace)
            records.append({"name": name, "seconds": elapsed, "intervals": intervals, "order": order,
                            "sensitivities": derivative, "history_evaluations": trace["history_evaluations"],
                            "completed": True})
            return trace
        except Exception as error:
            write(directory / (name + "_failure.json"), {"type": type(error).__name__, "message": str(error),
                 "partial_trace": getattr(error, "partial_trace", None), "seconds": time.perf_counter() - clock})
            raise
        finally:
            write(directory / f"call_{call_index}_receipt.json", {"name": name, "elapsed_seconds": time.perf_counter() - clock})

    for intervals in protocol["intervals"]:
        fixed[intervals] = run(f"fixed_N{intervals}", static, intervals, protocol["quadrature_order"], False)
        dynamic[intervals] = run(f"dynamic_N{intervals}", p, intervals, protocol["quadrature_order"], True)
    fixed_errors = []
    for intervals, trace in fixed.items():
        exact = np.stack([model.fixed_boundary_flux(trace["times"], p["initial_positions"][i] - trace["boundaries"][i, 0],
                physical["reset_level"] - trace["boundaries"][i, 0], physical) for i, physical in enumerate(p["physics"])])
        write(directory / f"fixed_N{intervals}_reference.json", {"exact_flux": exact})
        fixed_errors.append({"intervals": intervals, "maximum_flux_error": max_error(trace["flux"], exact),
                             "maximum_mass_residual": float(np.max(np.abs(trace["mass_residual"])))})
    state_keys = ("flux", "velocity", "boundaries", "moments")
    gradient_keys = ("flux_jacobian", "velocity_jacobian", "boundary_jacobian", "moment_jacobian")
    refinement = []
    for coarse, fine in zip(protocol["intervals"][:-1], protocol["intervals"][1:]):
        difference = {key: max_error(dynamic[coarse][key], dynamic[fine][key][:, ::fine // coarse])
                      for key in state_keys + gradient_keys}
        refinement.append({"coarse": coarse, "fine": fine, "differences": difference})
    specification = protocol["quadrature_comparison"]
    high_order = run("dynamic_quadrature_comparison", p, specification["intervals"], specification["order"], True)
    low_order = dynamic[specification["intervals"]]
    quadrature = {key: max_error(high_order[key], low_order[key]) for key in state_keys + gradient_keys}
    specification = protocol["directional_difference"]
    theta = model.parameter_vector(p)
    direction = specification["direction_amplitude"] * np.sin(np.arange(len(theta)) + specification["phase"])
    step, intervals = specification["step"], specification["intervals"]
    plus = run("directional_plus", model.with_parameters(p, theta + step * direction), intervals, protocol["quadrature_order"], False)
    minus = run("directional_minus", model.with_parameters(p, theta - step * direction), intervals, protocol["quadrature_order"], False)
    finite_difference = {}
    for key, jacobian in zip(state_keys, gradient_keys):
        fd = (plus[key] - minus[key]) / (2 * step)
        analytic = dynamic[intervals][jacobian] @ direction
        finite_difference[key] = {"finite_difference": fd, "analytic": analytic,
                                 "maximum_error": max_error(fd, analytic)}
    write(directory / "directional_comparison.json", {"direction": direction, "step": step, "comparisons": finite_difference})
    finest = dynamic[protocol["intervals"][-1]]
    tolerance = protocol["gates"]["probability_domain_tolerance"]
    domain = all(np.min(trace["flux"]) >= -tolerance and np.min(trace["moments"]) >= -tolerance
                 and np.max(trace["moments"][:, :, 2] - trace["moments"][:, :, 0]) <= tolerance
                 and np.min(trace["uniform_reset_gap_lower"]) > 0 for trace in dynamic.values())
    gate = protocol["gates"]
    first, last = refinement[0]["differences"], refinement[-1]["differences"]
    checks = {
        "fixed_flux_accuracy": fixed_errors[-1]["maximum_flux_error"] <= gate["finest_fixed_flux_error"],
        "fixed_flux_refines": all(b["maximum_flux_error"] < a["maximum_flux_error"] for a, b in zip(fixed_errors[:-1], fixed_errors[1:])),
        "fixed_mass": fixed_errors[-1]["maximum_mass_residual"] <= gate["finest_mass_residual"],
        "dynamic_mass": float(np.max(np.abs(finest["mass_residual"]))) <= gate["finest_mass_residual"],
        "dynamic_flux_difference": last["flux"] <= gate["finest_dynamic_flux_difference"],
        "dynamic_flux_refines": last["flux"] <= gate["dynamic_flux_difference_ratio"] * first["flux"],
        "flux_jacobian_difference": last["flux_jacobian"] <= gate["finest_flux_jacobian_difference"],
        "flux_jacobian_refines": last["flux_jacobian"] <= gate["flux_jacobian_difference_ratio"] * first["flux_jacobian"],
        "quadrature_state": max(quadrature[key] for key in state_keys) <= gate["quadrature_state_difference"],
        "quadrature_gradient": max(quadrature[key] for key in gradient_keys) <= gate["quadrature_gradient_difference"],
        "directional_gradient": max(item["maximum_error"] for item in finite_difference.values()) <= gate["finite_difference_error"],
        "probability_and_gap_domain": bool(domain)}
    report = {"case": case["name"], "config": p, "fixed_errors": fixed_errors, "refinement": refinement,
              "quadrature_differences": quadrature,
              "finite_difference_max_errors": {key: item["maximum_error"] for key, item in finite_difference.items()},
              "finest_dynamic_mass_residual": float(np.max(np.abs(finest["mass_residual"]))),
              "checks": checks, "passed": all(checks.values()), "solve_records": records,
              "solve_seconds_sum": sum(item["seconds"] for item in records)}
    write(directory / "summary.json", report)
    return report


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--source-manifest", type=Path, required=True)
    args = parser.parse_args()
    sources = {path: hashlib.sha256((ROOT / path).read_bytes()).hexdigest() for path in SOURCE_PATHS}
    frozen = json.loads(args.source_manifest.read_text())
    if frozen.get("files") != sources or not re.fullmatch("[0-9a-f]{40}", frozen.get("source_commit", "")):
        parser.error("Exact published source manifest is required")
    args.output.mkdir(parents=True, exist_ok=False)
    write(args.output / "freeze.json", {"published_source_manifest": frozen, "protocol": PROTOCOL,
         "versions": {"python": sys.version, "numpy": np.__version__, "scipy": scipy.__version__, "platform": platform.platform()}})
    for path in SOURCE_PATHS:
        destination = args.output / "source_snapshot" / path
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes((ROOT / path).read_bytes())
    started, cases = time.perf_counter(), []
    for case in PROTOCOL["cases"]:
        directory = args.output / case["name"]
        directory.mkdir()
        try:
            cases.append(assess(case, directory, PROTOCOL))
        except Exception as error:
            failure = {"case": case["name"], "passed": False, "type": type(error).__name__, "message": str(error)}
            write(directory / "case_failure.json", failure)
            cases.append(failure)
    summary = {"cases": cases, "passed": all(case["passed"] for case in cases),
               "science_and_persistence_seconds": time.perf_counter() - started,
               "scope": PROTOCOL["scope"]}
    write(args.output / "summary.json", summary)
    print(json.dumps({"passed": summary["passed"], "cases": [{"case": c["case"], "passed": c["passed"]} for c in cases],
                      "science_and_persistence_seconds": summary["science_and_persistence_seconds"]}))


if __name__ == "__main__":
    main()
