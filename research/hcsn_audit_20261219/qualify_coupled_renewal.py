"""Freeze then qualify the new coupled scalar renewal collocation reference.

--prepare writes protocol/source identities without scientific execution.
--run requires the exact published manifest hash and creates a new result folder.
The manufactured external input is fixed from an independent affine finite sum;
nonzero feedback remains inside the numerical solve. This is no task benchmark.
"""

import argparse
import ast
import hashlib
import json
import math
import platform
import sys
import time
from pathlib import Path

import numpy as np
import scipy
from scipy.special import ndtr

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
from research.hcsn_continuation_20261218.affine_renewal import state
from coupled_renewal import affine_flux, boundary_at, controller, history_rhs, solve, stability_constants
from reset_source import source_density, source_mass_right

PROTOCOL = {
    "schema": "hcsn.coupled-renewal.manufactured-qualification.v1",
    "scope": "Two deterministic manufactured affine solutions with nonzero closed-loop weights; no task training, stochastic path feedback, or general nonlinear-boundary qualification.",
    "grids": [16, 32, 64, 128], "gauss_order": 24, "independent_rule_order": 48,
    "interior_cell_fractions": [0.25, 0.5, 0.75],
    "cases": [
        {"name": "positive_flux_feedback", "x0": 0.45, "xr": 0.32, "sigma": 0.65,
         "delay": 0.37, "horizon": 1.6, "drift": 0.12, "target_speed": 0.17,
         "speed_limit": 0.35, "b0": 0.1, "boundary_weight": 0.2,
         "flux_weight": 0.16, "boundary_scale": 0.8},
        {"name": "negative_flux_feedback", "x0": 0.35, "xr": 0.5, "sigma": 0.5,
         "delay": 0.29, "horizon": 1.2, "drift": 0.04, "target_speed": -0.08,
         "speed_limit": 0.3, "b0": -0.05, "boundary_weight": 0.15,
         "flux_weight": -0.2, "boundary_scale": 0.7},
    ],
    "reference": "Cold affine renewal finite sum for J, prescribed affine b, existing independent positive-cohort state density and mass formulas.",
    "density_queries": "linspace(0,2.4,33) union [-.03,-.001] union xr+[-.01,-.001,0,.001,.01], in the exact terminal boundary frame",
    "stability_domain": {"maximum_absolute_rate": 4.0, "maximum_absolute_rate_integral": 6.0,
                         "rate_lower": -0.01, "weight_search": [0.5*2**k for k in range(13)],
                         "target_block_contraction": 0.75},
    "acceptance": {"last_error_order_minimum": 1.7,
                   "error_order_channels": ["flux_sup_sample", "boundary_sup_sample", "density_sup_queries"],
                   "node_equation_residual_absolute": 2e-11,
                   "gauss_rule_difference_absolute": 2e-9,
                   "negative_flux_tolerance": 1e-12},
    "limits": ["Sampled residual maxima are not certified continuous-interval suprema.",
               "Gauss-rule and adaptive-quadrature differences are diagnostics, not interval bounds.",
               "The manufactured true path is affine; feedback weights are nonzero, but this is not an autonomous or general nonaffine trajectory test.",
               "Theoretical contraction mesh condition is sufficient and is reported even when a coarse grid does not satisfy it.",
               "No finite-grid VJP or training-time advantage is claimed."],
}


def dump(path, value):
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False, allow_nan=False)+"\n")


def identity(path):
    data = path.read_bytes()
    return {"path": str(path.relative_to(ROOT)), "bytes": len(data),
            "sha256": hashlib.sha256(data).hexdigest()}


def source_paths():
    return [Path(__file__), HERE/"coupled_renewal.py", HERE/"reset_source.py",
            HERE/"COUPLED_RENEWAL_STABILITY_ZH.md", HERE/"THEORY_ZH.md",
            ROOT/"research/hcsn_continuation_20261218/affine_renewal/state.py",
            ROOT/"research/hcsn_continuation_20261218/affine_renewal/operator.py",
            ROOT/"research/hcsn_moving_boundary_20261218/moving_boundary.py",
            ROOT/"research/hcsn_moving_boundary_20261218/renewal_transport.py"]


def prepare(folder):
    folder.mkdir(parents=True, exist_ok=False)
    dump(folder/"protocol.json", PROTOCOL)
    syntax = []
    for path in source_paths():
        if path.suffix == ".py":
            ast.parse(path.read_text(), filename=str(path))
            syntax.append(str(path.relative_to(ROOT)))
    manifest = {"schema": "hcsn.coupled-renewal.source-freeze.v1",
                "protocol": identity(folder/"protocol.json"),
                "files": [identity(p) for p in source_paths()],
                "static_checks": {"ast_parse_passed": syntax, "scientific_grid_executions": 0}}
    dump(folder/"manifest.json", manifest)
    return identity(folder/"manifest.json")


def verify_manifest(folder, expected):
    if identity(folder/"manifest.json")["sha256"] != expected:
        raise ValueError("Manifest differs from the explicitly published identity")
    manifest = json.loads((folder/"manifest.json").read_text())
    for record in [manifest["protocol"], *manifest["files"]]:
        if identity(ROOT/record["path"]) != record:
            raise ValueError("Frozen protocol or source identity changed: "+record["path"])
    if json.loads((folder/"protocol.json").read_text()) != PROTOCOL:
        raise ValueError("Protocol bytes disagree with the runner's frozen specification")


def absolute_rate_integral(times, values):
    left, right = values[:-1], values[1:]
    magnitude = abs(left)+abs(right)
    cross = left*right < 0
    denominator = np.where(cross, magnitude, 1.0)
    twice_average = np.where(cross, (left*left+right*right)/denominator, magnitude)
    return float(np.sum(np.diff(times)*twice_average/2))


def density_record(p, times, j, w):
    horizon, delay, sigma, mu = (p[k] for k in ("horizon", "delay", "sigma", "drift"))
    relative = np.unique(np.r_[np.linspace(0, 2.4, 33), [-0.03, -0.001],
                                  p["xr"]+np.array([-.01, -.001, 0, .001, .01])])
    positions = relative+p["b0"]+p["target_speed"]*horizon
    args = (p["x0"], p["xr"], mu-p["target_speed"], sigma, delay, horizon)
    reference = np.zeros_like(relative)
    live = relative >= 0
    reference[live] = state.density(relative[live], *args)
    limit = horizon-delay
    shifted = times-delay
    reset_times = np.unique(np.r_[0.0, times[(times > 0) & (times < limit)],
                                      shifted[(shifted > 0) & (shifted < limit)], limit])
    reset_j = np.interp(reset_times, times, j)
    absorption_centers = boundary_at(times, times, w, p["b0"])
    reset_centers = boundary_at(reset_times+delay, times, w, p["b0"])+p["xr"]
    absorption, aq = source_density(positions, times, j, absorption_centers, sigma, mu)
    reset, rq = source_density(positions, reset_times, reset_j, reset_centers, sigma, mu)
    initial = (np.exp(-.5*((positions-p["b0"]-p["x0"]-mu*horizon)
                          /(sigma*math.sqrt(horizon)))**2)/(sigma*math.sqrt(2*math.pi*horizon)))
    actual = initial-absorption+reset
    terminal = float(absorption_centers[-1])
    am, _ = source_mass_right(terminal, times, j, absorption_centers, sigma, mu)
    rm, _ = source_mass_right(terminal, reset_times, reset_j, reset_centers, sigma, mu)
    mass = float(ndtr((p["b0"]+p["x0"]+mu*horizon-terminal)/(sigma*math.sqrt(horizon)))-am+rm)
    refractory_times = np.r_[limit, times[(times > limit) & (times < horizon)], horizon]
    refractory = float(np.trapezoid(np.interp(refractory_times, times, j), refractory_times))
    mass_ref = state.masses(*args)
    return {"density_positions_absolute": positions, "density_reference": reference, "density_actual": actual}, {
        "density_sup_queries": float(np.max(abs(actual-reference))),
        "minimum_density_queries": float(actual.min()), "active_mass": mass,
        "active_mass_error": mass-mass_ref["active_mass"], "refractory_mass": refractory,
        "refractory_mass_error": refractory-mass_ref["refractory_mass"],
        "mass_balance_defect": mass+refractory-1,
        "reconstruction_quadrature_error_estimate": aq["quadrature_error_estimate_sum"]+rq["quadrature_error_estimate_sum"]}


def case(p, folder):
    records = []
    domain = PROTOCOL["stability_domain"]
    constants = [stability_constants(p, domain["maximum_absolute_rate"],
                    domain["maximum_absolute_rate_integral"], weight, domain["rate_lower"])
                 for weight in domain["weight_search"]]
    admissible = [row for row in constants if row["block_contraction"] < domain["target_block_contraction"]]
    selected = admissible[0] if admissible else None
    for intervals in PROTOCOL["grids"]:
        started = time.perf_counter()
        times, j, w, nodes = solve(p, intervals, PROTOCOL["gauss_order"])
        samples = np.unique(np.r_[times, *(times[:-1]+fraction*np.diff(times)
                           for fraction in PROTOCOL["interior_cell_fractions"]),
                           np.arange(1, math.ceil(p["horizon"]/p["delay"]))*p["delay"]])
        js, ws = np.interp(samples, times, j), np.interp(samples, times, w)
        bs = boundary_at(samples, times, w, p["b0"])
        exact_j = affine_flux(samples, p)
        exact_b = p["b0"]+p["target_speed"]*samples
        rhs = np.array([history_rhs(t, times, j, w, p, PROTOCOL["gauss_order"]) for t in samples])
        rhs_check = np.array([history_rhs(t, times, j, w, p, PROTOCOL["independent_rule_order"]) for t in samples])
        residual_j, residual_w = js-rhs_check, ws-controller(samples, bs, js, p)
        arrays, density = density_record(p, times, j, w)
        arrays.update({"times": times, "flux_nodes": j, "velocity_nodes": w,
                       "sample_times": samples, "flux_sample": js, "velocity_sample": ws,
                       "boundary_sample": bs, "reference_flux": exact_j, "reference_boundary": exact_b,
                       "sampled_flux_residual": residual_j, "sampled_velocity_residual": residual_w,
                       "rhs_primary_rule": rhs, "rhs_check_rule": rhs_check})
        np.savez_compressed(folder/f"{p['name']}_{intervals}.npz", **arrays)
        row = {"intervals": intervals, "h": p["horizon"]/intervals,
               "flux_sup_sample": float(np.max(abs(js-exact_j))),
               "velocity_sup_sample": float(np.max(abs(ws-p["target_speed"]))),
               "boundary_sup_sample": float(np.max(abs(bs-exact_b))),
               "sampled_flux_residual_max": float(np.max(abs(residual_j))),
               "sampled_velocity_residual_max": float(np.max(abs(residual_w))),
               "gauss_rule_difference_max": float(np.max(abs(rhs-rhs_check))),
               "minimum_flux": float(j.min()), "maximum_flux": float(j.max()),
               "flux_integral": float(np.trapezoid(j, times)),
               "absolute_flux_integral": absolute_rate_integral(times, j),
               "maximum_velocity": float(max(abs(w))), "nodes": nodes, **density,
               "elapsed_seconds": time.perf_counter()-started,
               "continuous_residual_sup_certified": False}
        row["candidate_domain_checked"] = bool(row["maximum_flux"] <= domain["maximum_absolute_rate"]
               and row["minimum_flux"] >= domain["rate_lower"]
               and row["absolute_flux_integral"] <= domain["maximum_absolute_rate_integral"]
               and row["maximum_velocity"] <= p["speed_limit"]+1e-12)
        row["sufficient_contraction_mesh_condition"] = bool(selected is not None
                 and row["h"] < selected["sufficient_mesh_width"])
        records.append(row)
        dump(folder/f"{p['name']}_{intervals}.json", row)
    orders = {name: [math.log(a[name]/b[name], 2) for a, b in zip(records[:-1], records[1:])]
              for name in PROTOCOL["acceptance"]["error_order_channels"]}
    gate = PROTOCOL["acceptance"]
    passed = (all(values[-1] >= gate["last_error_order_minimum"] for values in orders.values())
              and all(row["gauss_rule_difference_max"] <= gate["gauss_rule_difference_absolute"]
                      and row["minimum_flux"] >= -gate["negative_flux_tolerance"]
                      and row["candidate_domain_checked"] for row in records))
    return {"parameters": p, "records": records, "observed_orders": orders,
            "stability_constant_search": constants, "selected_stability_constants": selected,
            "passed": bool(passed)}


def run(freeze, expected, destination):
    verify_manifest(freeze, expected)
    destination.mkdir(parents=True, exist_ok=False)
    dump(destination/"execution_start.json", {"manifest_sha256": expected,
         "python": platform.python_version(), "numpy": np.__version__, "scipy": scipy.__version__,
         "new_scientific_execution": True, "device": "local-cpu",
         "scope": PROTOCOL["scope"]})
    results = []
    try:
        for parameters in PROTOCOL["cases"]:
            result = case(parameters, destination)
            results.append(result)
            dump(destination/(parameters["name"]+"_summary.json"), result)
        verify_manifest(freeze, expected)
        summary = {"status": "complete", "manifest_sha256": expected,
                   "passed": all(row["passed"] for row in results), "cases": results,
                   "scope": PROTOCOL["scope"], "limitations": PROTOCOL["limits"],
                   "frozen_sources_unchanged_after": True}
        dump(destination/"summary.json", summary)
        return {"status": summary["status"], "passed": summary["passed"],
                "orders": {row["parameters"]["name"]: row["observed_orders"] for row in results}}
    except Exception as error:
        dump(destination/"failure.json", {"status": "failed", "manifest_sha256": expected,
             "exception_type": type(error).__name__, "exception": str(error),
             "completed_cases": len(results), "partial_outputs_retained": True})
        raise


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument("--prepare", type=Path)
    action.add_argument("--run", type=Path)
    parser.add_argument("--expect-manifest-sha256")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    if args.prepare is not None:
        result = prepare(args.prepare.resolve())
    else:
        if args.expect_manifest_sha256 is None or args.output is None:
            parser.error("--run requires --expect-manifest-sha256 and a new --output")
        result = run(args.run.resolve(), args.expect_manifest_sha256, args.output.resolve())
    print(json.dumps(result, indent=2, ensure_ascii=False, allow_nan=False))
