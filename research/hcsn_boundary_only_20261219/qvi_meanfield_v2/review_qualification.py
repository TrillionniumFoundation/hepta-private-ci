"""Independent read-only recomputation of a frozen mean-field qualification.

Does not fit, solve a new mean-field trajectory, rerun finite differences, or
change gates. First-passage references and piecewise-linear refractory masses
are rebuilt independently from retained arrays. QVI roots are checked with the
different, scalar implementation from the qualification's source snapshot.
"""

import argparse
import ast
import hashlib
import importlib.util
import json
import math
from pathlib import Path
import shutil
import sys
import time

import numpy as np


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write(path, value):
    with path.open("x") as stream:
        json.dump(value, stream, indent=2, allow_nan=False)
        stream.write("\n")


def independent_flux(times, gap, reset_gap, physics):
    """Log-density and compensated sum, separate from production implementation."""
    mu, sigma, delay = (physics[name] for name in ("drift", "diffusion", "refractory"))
    result = []
    for terminal in times:
        parts = []
        for count in range(math.floor(float(terminal) / delay) + 1):
            age, distance = float(terminal) - count * delay, gap + count * reset_gap
            if age > 0:
                exponent = (math.log(distance) - math.log(sigma) - .5 * math.log(2 * math.pi)
                            - 1.5 * math.log(age) - (distance + mu * age) ** 2 / (2 * sigma * sigma * age))
                parts.append(math.exp(exponent))
        result.append(math.fsum(parts))
    return np.array(result)


def independent_refractory(times, flux, delay):
    result = np.zeros(len(times))
    for node, terminal in enumerate(times):
        start = max(0., terminal - delay)
        pieces = []
        for j in range(node):
            left, right = max(start, times[j]), min(terminal, times[j + 1])
            if right > left:
                slope = (flux[j + 1] - flux[j]) / (times[j + 1] - times[j])
                pieces.append(flux[j] * (right - left) + .5 * slope *
                              ((right - times[j]) ** 2 - (left - times[j]) ** 2))
        result[node] = math.fsum(pieces)
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("input", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--mode", choices=("qualification", "old-development"), default="qualification")
    args = parser.parse_args()
    if args.output.resolve() == args.input.resolve() or args.input.resolve() in args.output.resolve().parents:
        parser.error("Review output must be outside the immutable raw input directory")
    args.output.mkdir(parents=True, exist_ok=False)
    own_source = Path(__file__).resolve()
    shutil.copy2(own_source, args.output / "review_source.py")
    clock = time.perf_counter()
    identities = {str(path.relative_to(args.input)): {"bytes": path.stat().st_size, "sha256": sha(path)}
                  for path in sorted(args.input.rglob("*")) if path.is_file()}
    write(args.output / "input_identities.json", identities)
    checks = []

    def check(name, condition, **details):
        checks.append({"name": name, "passed": bool(condition), **details})

    def equal(name, actual, expected, tolerance=5e-13):
        a, e = np.asarray(actual, dtype=float), np.asarray(expected, dtype=float)
        if a.shape != e.shape or not np.isfinite(a).all() or not np.isfinite(e).all():
            check(name, False, actual_shape=list(a.shape), expected_shape=list(e.shape))
            return float("inf")
        error = float(np.max(np.abs(a - e), initial=0.))
        check(name, error <= tolerance, maximum_error=error, tolerance=tolerance)
        return error

    if args.mode == "qualification":
        freeze = json.loads((args.input / "freeze.json").read_text())
        protocol = freeze["protocol"]
        manifest = freeze["published_source_manifest"]
        protocol_relative = "research/hcsn_boundary_only_20261219/qvi_meanfield_v2/QUALIFICATION_PROTOCOL.json"
        summary_name = "summary.json"
    else:
        freeze = json.loads((args.input / "development_freeze.json").read_text())
        protocol = freeze["old_protocol"]
        manifest = {"files": freeze["source_sha256"], "source_commit": None}
        protocol_relative = "research/hcsn_boundary_only_20261219/qvi_meanfield_v1/QUALIFICATION_PROTOCOL.json"
        summary_name = "development_summary.json"
        check("observed old cases labelled development", freeze["classification"] == "development_replay_of_observed_v1_cases"
              and freeze["new_qualification_run"] is False)
    for path, expected in manifest["files"].items():
        copied = args.input / "source_snapshot" / path
        check("source:" + path, copied.is_file() and sha(copied) == expected)
    saved_protocol = json.loads((args.input / "source_snapshot" / protocol_relative).read_text())
    check("protocol matches exact source snapshot", saved_protocol == protocol)
    if not all(item["passed"] for item in checks):
        write(args.output / "review.json", {"integrity_passed": False, "checks": checks})
        raise ValueError("Frozen source identity failed before code was loaded")
    scalar_path = args.input / "source_snapshot/research/hcsn_boundary_only_20261219/qvi_boundary_layer.py"
    previous_bytecode = sys.dont_write_bytecode
    try:
        sys.dont_write_bytecode = True
        spec = importlib.util.spec_from_file_location("_meanfield_independent_scalar_qvi", scalar_path)
        scalar = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(scalar)
        scalar.reference()
    finally:
        sys.dont_write_bytecode = previous_bytecode
    top = json.loads((args.input / summary_name).read_text())
    nonlinear_tree = ast.parse((args.input / "source_snapshot/research/hcsn_boundary_only_20261219/qvi_meanfield_v2/nonlinear.py").read_text())
    newton_settings = {target.id: ast.literal_eval(node.value) for node in nonlinear_tree.body if isinstance(node, ast.Assign)
                for target in node.targets if isinstance(target, ast.Name) and target.id in
                ("TARGET_RESIDUAL", "MAX_ITERATIONS", "MAX_BACKTRACKS", "ARMIJO")}
    state_keys = ("flux", "velocity", "boundaries", "moments")
    gradient_keys = ("flux_jacobian", "velocity_jacobian", "boundary_jacobian", "moment_jacobian")
    results = []
    for case in protocol["cases"]:
        directory, name = args.input / case["name"], case["name"]
        if not (directory / "summary.json").exists():
            failure = directory / "case_failure.json"
            check(name + ":failure retained", failure.is_file())
            results.append({"case": name, "completed": False, "scientific_passed": False})
            continue
        reported = json.loads((directory / "summary.json").read_text())
        p = reported["config"]
        n = len(case["physics"])
        for key, value in case.items():
            check(name + ":config:" + key, p[key] == value)
        c0 = [scalar.inverse_boundary(physical, b)["center"]
              for physical, b in zip(case["physics"], case["initial_boundaries"])]
        equal(name + ":initial QVI centers", p["initial_centers"], c0)
        traces = {}
        expected_calls = [f"{kind}_N{N}" for N in protocol["intervals"] for kind in ("fixed", "dynamic")]
        expected_calls += ["dynamic_quadrature_comparison", "directional_plus", "directional_minus"]
        check(name + ":all solve records", [r["name"] for r in reported["solve_records"]] == expected_calls)
        check(name + ":nonnegative solve clocks", all(r["seconds"] >= 0 for r in reported["solve_records"]))
        equal(name + ":solve clock sum", reported["solve_seconds_sum"], sum(r["seconds"] for r in reported["solve_records"]), 1e-9)
        for record in reported["solve_records"]:
            label, N = record["name"], record["intervals"]
            raw = json.loads((directory / (label + ".json")).read_text())
            trace = {key: np.asarray(value, float) if key in state_keys + gradient_keys +
                     ("times", "centers", "mass_residual", "refractory_mass", "uniform_reset_gap_lower") and value is not None else value
                     for key, value in raw.items()}
            traces[label] = trace
            times = trace["times"]
            equal(name + ":" + label + ":time grid", times, np.linspace(0., case["horizon"], N + 1), 0.)
            for key in state_keys:
                expected_shape = (n, N + 1, 3) if key == "moments" else (n, N + 1)
                check(name + ":" + label + ":shape:" + key, trace[key].shape == expected_shape and np.isfinite(trace[key]).all())
            refractory = np.stack([independent_refractory(times, trace["flux"][i], physical["refractory"])
                                  for i, physical in enumerate(case["physics"])])
            equal(name + ":" + label + ":real-delay refractory integral", trace["refractory_mass"], refractory)
            equal(name + ":" + label + ":mass arithmetic", trace["mass_residual"], trace["moments"][:, :, 0] + refractory - 1.)
            rebuilt_centers = np.asarray(c0)[:, None] + np.column_stack((np.zeros(n), np.cumsum(
                np.diff(times)[None, :] * (trace["velocity"][:, :-1] + trace["velocity"][:, 1:]) / 2, axis=1)))
            equal(name + ":" + label + ":integrated centers", trace["centers"], rebuilt_centers)
            rebuilt_boundary, slopes = [], []
            for physical, center_row in zip(case["physics"], rebuilt_centers):
                outputs = [scalar.boundary_map(physical, value) for value in center_row]
                rebuilt_boundary.append([value["boundary"] for value in outputs])
                slopes.append([value["center_derivative"] for value in outputs])
            equal(name + ":" + label + ":independent scalar QVI roots", trace["boundaries"], rebuilt_boundary, 2e-12)
            lower_gaps = [physical["reset_level"] - scalar.boundary_map(physical, center + speed * case["horizon"])["boundary"]
                          for physical, center, speed in zip(case["physics"], c0, case["speed_limits"])]
            equal(name + ":" + label + ":uniform reset gap", trace["uniform_reset_gap_lower"], lower_gaps, 2e-12)
            theta = np.r_[case["bias"], case["call_weights"], case["risk_weights"], np.asarray(case["W"]).ravel()]
            amplitude = np.asarray(case["input_amplitudes"])
            if label.startswith("fixed_"):
                theta, amplitude = np.zeros_like(theta), np.zeros_like(amplitude)
            elif label in ("directional_plus", "directional_minus"):
                settings = protocol["directional_difference"]
                direction = settings["direction_amplitude"] * np.sin(np.arange(len(theta)) + settings["phase"])
                theta += (1 if label == "directional_plus" else -1) * settings["step"] * direction
            drive = (theta[:n, None] - theta[n:2*n, None] * trace["moments"][:, :, 1]
                     + theta[2*n:3*n, None] * trace["moments"][:, :, 2]
                     + theta[3*n:].reshape(n, n) @ trace["boundaries"]
                     + amplitude[:, None] * np.sin(np.asarray(case["input_frequencies"])[:, None] * times
                                                   + np.asarray(case["input_phases"])[:, None]))
            controller_residual = trace["velocity"] - np.asarray(case["speed_limits"])[:, None] * np.tanh(drive)
            equal(name + ":" + label + ":controller equation", controller_residual, np.zeros_like(controller_residual), 3e-10)
            for node_record in raw["records"]:
                equal(name + ":" + label + f":controller residual at {node_record['node']}",
                      node_record["residual"][n:], controller_residual[:, node_record["node"]])
                node = node_record["node"]
                prefix = name + ":" + label + f":Newton node {node}"
                solver = node_record["nonlinear_solver"]
                check(prefix + ":method", solver["method"] == "damped_newton")
                equal(prefix + ":target", solver["target_residual"], newton_settings["TARGET_RESIDUAL"], 0.)
                steps = solver["iterations"]
                check(prefix + ":iteration budget", len(steps) <= newton_settings["MAX_ITERATIONS"])
                point = np.r_[trace["flux"][:, node - 1], trace["velocity"][:, node - 1]]
                evaluations = 1
                for index, iteration in enumerate(steps):
                    ip = prefix + f":iteration {index}"
                    check(ip + ":index", iteration["iteration"] == index)
                    equal(ip + ":initial point", iteration["x"], point, 0.)
                    residual = np.asarray(iteration["residual"], float)
                    jacobian = np.asarray(iteration["jacobian"], float)
                    direction = np.asarray(iteration["direction"], float)
                    equal(ip + ":Newton linear equation", jacobian @ direction + residual, np.zeros(2*n), 2e-12)
                    attempts = iteration["attempts"]
                    check(ip + ":backtrack budget", 1 <= len(attempts) <= newton_settings["MAX_BACKTRACKS"] + 1)
                    accepted = []
                    for j, attempt in enumerate(attempts):
                        ap = ip + f":trial {j}"
                        alpha = 2. ** (-j)
                        equal(ap + ":step length", attempt["alpha"], alpha, 0.)
                        trial = point + alpha * direction
                        equal(ap + ":trial point", attempt["x"], trial, 0.)
                        domain = (np.isfinite(trial).all() and np.min(trial[:n]) >= -1e-11
                                  and np.all(np.abs(trial[n:]) <= np.asarray(case["speed_limits"]) + 1e-11))
                        check(ap + ":candidate box", bool(domain) == attempt["domain_admitted"])
                        evaluations += int(domain)
                        if "residual" in attempt:
                            trial_norm = math.hypot(*attempt["residual"])
                            armijo_limit = math.sqrt(1 - 2*newton_settings["ARMIJO"]*alpha) * math.hypot(*residual)
                            equal(ap + ":residual norm", attempt["norm"], trial_norm, 2e-13)
                            equal(ap + ":Armijo limit", attempt["armijo_norm_limit"], armijo_limit, 2e-13)
                            check(ap + ":recorded Armijo decision", attempt["accepted"] ==
                                  (attempt["norm"] <= attempt["armijo_norm_limit"]))
                        else:
                            check(ap + ":no uncomputed acceptance", not attempt["accepted"])
                        if attempt["accepted"]:
                            accepted.append(j)
                    check(ip + ":at most one terminal acceptance", accepted == [] or accepted == [len(attempts) - 1])
                    if accepted:
                        equal(ip + ":selected alpha", iteration["accepted_alpha"], attempts[-1]["alpha"], 0.)
                        point = np.asarray(attempts[-1]["x"])
                equal(prefix + ":retained node endpoint", np.r_[trace["flux"][:, node], trace["velocity"][:, node]], point, 0.)
                check(prefix + ":evaluation accounting", node_record["function_evaluations"] == evaluations)
                if node_record["solver_success"]:
                    check(prefix + ":success requires inner residual target", solver["termination"] == "absolute_residual"
                          and max(abs(value) for value in node_record["residual"]) <= newton_settings["TARGET_RESIDUAL"])
            if record["sensitivities"]:
                dc = np.concatenate((np.zeros((n, 1, trace["velocity_jacobian"].shape[2])), np.cumsum(
                    np.diff(times)[None, :, None] * (trace["velocity_jacobian"][:, :-1] + trace["velocity_jacobian"][:, 1:]) / 2, axis=1)), axis=1)
                equal(name + ":" + label + ":QVI chain derivative", trace["boundary_jacobian"], np.asarray(slopes)[:, :, None] * dc, 2e-11)
            check(name + ":" + label + ":node admission records", len(raw["records"]) == N and all(
                row["admitted"] and max(abs(v) for v in row["residual"]) <= 2e-10 for row in raw["records"]))
        fixed_errors = []
        for N in protocol["intervals"]:
            trace = traces[f"fixed_N{N}"]
            reference = np.stack([independent_flux(trace["times"], case["initial_positions"][i] - trace["boundaries"][i, 0],
                physical["reset_level"] - trace["boundaries"][i, 0], physical) for i, physical in enumerate(case["physics"])])
            recorded = json.loads((directory / f"fixed_N{N}_reference.json").read_text())["exact_flux"]
            equal(name + f":N{N}:independent renewal sum", recorded, reference, 2e-13)
            fixed_errors.append({"intervals": N, "maximum_flux_error": float(np.max(np.abs(trace["flux"] - reference))),
                                 "maximum_mass_residual": float(np.max(np.abs(trace["mass_residual"])))})
        for actual, expected in zip(reported["fixed_errors"], fixed_errors):
            for key in ("maximum_flux_error", "maximum_mass_residual"):
                equal(name + f":N{actual['intervals']}:" + key, actual[key], expected[key])
        refinement = []
        for coarse, fine in zip(protocol["intervals"][:-1], protocol["intervals"][1:]):
            refinement.append({key: float(np.max(np.abs(traces[f"dynamic_N{coarse}"][key] - traces[f"dynamic_N{fine}"][key][:, ::(fine//coarse)])))
                               for key in state_keys + gradient_keys})
        for index, values in enumerate(refinement):
            for key, value in values.items():
                equal(name + f":refinement{index}:" + key, reported["refinement"][index]["differences"][key], value)
        N = protocol["quadrature_comparison"]["intervals"]
        quadrature = {key: float(np.max(np.abs(traces["dynamic_quadrature_comparison"][key] - traces[f"dynamic_N{N}"][key]))) for key in state_keys + gradient_keys}
        for key, value in quadrature.items():
            equal(name + ":quadrature:" + key, reported["quadrature_differences"][key], value)
        specification = protocol["directional_difference"]
        dimension = 3*n+n*n
        direction = specification["direction_amplitude"] * np.sin(np.arange(dimension) + specification["phase"])
        raw_directional = json.loads((directory / "directional_comparison.json").read_text())
        equal(name + ":direction frozen", raw_directional["direction"], direction, 0.)
        differences = {}
        for key, jacobian in zip(state_keys, gradient_keys):
            fd = (traces["directional_plus"][key] - traces["directional_minus"][key]) / (2*specification["step"])
            analytic = traces[f"dynamic_N{specification['intervals']}"][jacobian] @ direction
            differences[key] = float(np.max(np.abs(fd - analytic)))
            equal(name + ":directional FD arrays:" + key, raw_directional["comparisons"][key]["finite_difference"], fd, 1e-14)
            equal(name + ":directional analytic arrays:" + key, raw_directional["comparisons"][key]["analytic"], analytic, 1e-14)
            equal(name + ":directional error:" + key, reported["finite_difference_max_errors"][key], differences[key])
        finest = traces[f"dynamic_N{protocol['intervals'][-1]}"]
        gate, first, last = protocol["gates"], refinement[0], refinement[-1]
        tolerance = gate["probability_domain_tolerance"]
        domain = all(np.min(traces[f"dynamic_N{N}"]["flux"]) >= -tolerance
                     and np.min(traces[f"dynamic_N{N}"]["moments"]) >= -tolerance
                     and np.max(traces[f"dynamic_N{N}"]["moments"][:, :, 2] - traces[f"dynamic_N{N}"]["moments"][:, :, 0]) <= tolerance
                     and np.min(traces[f"dynamic_N{N}"]["uniform_reset_gap_lower"]) > 0 for N in protocol["intervals"])
        gates = {
            "fixed_flux_accuracy": fixed_errors[-1]["maximum_flux_error"] <= gate["finest_fixed_flux_error"],
            "fixed_flux_refines": all(b["maximum_flux_error"] < a["maximum_flux_error"] for a,b in zip(fixed_errors[:-1],fixed_errors[1:])),
            "fixed_mass": fixed_errors[-1]["maximum_mass_residual"] <= gate["finest_mass_residual"],
            "dynamic_mass": float(np.max(np.abs(finest["mass_residual"]))) <= gate["finest_mass_residual"],
            "dynamic_flux_difference": last["flux"] <= gate["finest_dynamic_flux_difference"],
            "dynamic_flux_refines": last["flux"] <= gate["dynamic_flux_difference_ratio"]*first["flux"],
            "flux_jacobian_difference": last["flux_jacobian"] <= gate["finest_flux_jacobian_difference"],
            "flux_jacobian_refines": last["flux_jacobian"] <= gate["flux_jacobian_difference_ratio"]*first["flux_jacobian"],
            "quadrature_state": max(quadrature[key] for key in state_keys) <= gate["quadrature_state_difference"],
            "quadrature_gradient": max(quadrature[key] for key in gradient_keys) <= gate["quadrature_gradient_difference"],
            "directional_gradient": max(differences.values()) <= gate["finite_difference_error"],
            "probability_and_gap_domain": bool(domain)}
        gates = {key: bool(value) for key, value in gates.items()}
        check(name + ":all gate decisions recomputed", gates == reported["checks"])
        check(name + ":scientific pass attribution", all(gates.values()) == reported["passed"])
        results.append({"case": name, "completed": True, "scientific_passed": all(gates.values()),
                        "gates": gates, "fixed_errors": fixed_errors, "refinement": refinement,
                        "quadrature": quadrature, "finite_difference_errors": differences})
    check("top-level scientific pass attribution", top["passed"] == all(row["scientific_passed"] for row in results))
    unchanged = {str(path.relative_to(args.input)): {"bytes": path.stat().st_size, "sha256": sha(path)}
                 for path in sorted(args.input.rglob("*")) if path.is_file()}
    check("raw input files unchanged", unchanged == identities)
    report = {"schema": "hcsn.true-qvi-meanfield.independent-review.v2",
              "mode": args.mode,
              "source_commit": manifest["source_commit"], "reviewer_source_sha256": sha(own_source),
              "integrity_passed": all(item["passed"] for item in checks),
              "checks_passed": sum(item["passed"] for item in checks), "checks_total": len(checks),
              "all_scientific_gates_passed": all(row["scientific_passed"] for row in results),
              "cases": results, "checks": checks, "audit_seconds": time.perf_counter() - clock,
              "scope": "Raw retained arrays and frozen gates independently recomputed; no new training, qualification solve, continuum theorem or all-coordinate FD claim."}
    write(args.output / "review.json", report)
    print(json.dumps({key: report[key] for key in ("integrity_passed", "checks_passed", "checks_total", "all_scientific_gates_passed", "audit_seconds")}))


if __name__ == "__main__":
    main()
