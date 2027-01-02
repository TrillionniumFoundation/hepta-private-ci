#!/usr/bin/env python3
"""Fixed-roster qualification of the complete HX regenerative composition."""
import os
for _thread_key in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[_thread_key] = "1"

import argparse
from dataclasses import asdict
from datetime import datetime, timezone
from functools import lru_cache
import hashlib
import json
import math
from pathlib import Path
import platform
import sys
import time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT))

import mpmath as mp
import numpy as np
import scipy

from hx_exact_reference import Parameters
from hx_price_gradient_v3 import NAMES
from hx_regenerative_cell.cell import PHYSICAL_PARAMETERS, evaluate_cell
from finite_renewal.renewal import Model, causal_reference
from qualify_hx_price_gradient_v3_exact_binary import ExactBinaryCell, MAPPING, load


BASE = dict(r=.08, delta=.02, sigma=.23, coupon=6.39, principal=61.68,
            recovery=.6, tax=.27)
CASES = (
    ("positive_drift", Parameters(**BASE, maturity=.2, liquidity=.01), .02, .1, .2037),
    ("default_negative_drift", Parameters(), .05, .15, .2),
    ("negative_equity_control", Parameters(**BASE, maturity=.02, liquidity=.2), .02, .1, .2037),
)
SCALAR_NAMES = ("free_boundary", "physical_safety_margin", "equity", "reset_equity", "matched_cost", "applied_cost",
                "first_hit_transform", "reset_first_hit_transform", "discount_factor",
                "renewal_denominator", "policy_value", "discounted_firing_count",
                "boundary_policy_value", "boundary_log_margin_slope")
GRADIENT_OUTPUTS = ("policy_value", "discounted_firing_count", "matched_cost",
                    "free_boundary", "physical_safety_margin")
ORIGINAL = None


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def verify_manifest(expected):
    manifest_path = HERE / "SOURCE_MANIFEST.json"
    if sha256(manifest_path) != expected:
        raise ValueError("Source manifest identity changed")
    manifest = json.loads(manifest_path.read_text())
    for relative, digest in manifest["source_sha256"].items():
        if sha256(ROOT / relative) != digest:
            raise ValueError("Frozen source changed: " + relative)
    return manifest


@lru_cache(maxsize=512)
def independent_cell(values, working_precision):
    # Precision is part of the cache identity because mp.diff raises it.
    parameters = ORIGINAL.Parameters(**{MAPPING[name]: value for name, value in zip(NAMES, values)})
    return ExactBinaryCell(parameters)


def oracle_cell(coordinates):
    return independent_cell(tuple(coordinates[name] for name in NAMES), mp.mp.prec)


def oracle_scalars(coordinates, semantic, mode):
    cell = oracle_cell(coordinates)
    rate, sigma = coordinates["r"], coordinates["sigma"]
    drift = rate - coordinates["delta"] - sigma * sigma / 2
    x = (coordinates["input"] if semantic == "fixed_log_margin"
         else mp.log(coordinates["input"] / cell.boundary))
    a, tau = coordinates["reset_gap"], coordinates["refractory_delay"]
    beta = (drift + mp.sqrt(drift * drift + 2 * sigma * sigma * rate)) / (sigma * sigma)
    first_hit, reset_hit = mp.exp(-beta * x), mp.exp(-beta * a)
    discount = mp.exp(-rate * tau)
    rho = -mp.expm1(-rate * tau - beta * a)
    equity, reset_equity = cell.equity(x), cell.equity(a)
    matched_cost = discount * reset_equity
    cost = matched_cost if mode == "matched" else coordinates["intervention_cost"]
    boundary_value = (matched_cost - cost) / rho
    return {
        "free_boundary": cell.boundary,
        "physical_safety_margin": cell.boundary * mp.expm1(x),
        "equity": equity, "reset_equity": reset_equity,
        "matched_cost": matched_cost, "applied_cost": cost,
        "first_hit_transform": first_hit, "reset_first_hit_transform": reset_hit,
        "discount_factor": discount, "renewal_denominator": rho,
        "policy_value": equity + first_hit * boundary_value,
        "discounted_firing_count": first_hit / rho,
        "boundary_policy_value": boundary_value,
        "boundary_log_margin_slope": -beta * boundary_value,
    }


def oracle_activity(coordinates, semantic, observation):
    sigma = coordinates["sigma"]
    drift = coordinates["r"] - coordinates["delta"] - sigma * sigma / 2
    x = (coordinates["input"] if semantic == "fixed_log_margin"
         else mp.log(coordinates["input"] / oracle_cell(coordinates).boundary))
    reset, delay = coordinates["reset_gap"], coordinates["refractory_delay"]
    density, count = mp.mpf(0), mp.mpf(0)
    normal = lambda value: mp.erfc(-value / mp.sqrt(2)) / 2
    for generation in range(int(mp.floor(observation / delay)) + 1):
        elapsed = observation - generation * delay
        if elapsed <= 0:
            continue
        gap = x + generation * reset
        width = sigma * mp.sqrt(elapsed)
        q, v = -(gap + drift * elapsed) / width, (drift * elapsed - gap) / width
        density += gap * mp.exp(-q*q/2) / (sigma * mp.sqrt(2*mp.pi) * elapsed**mp.mpf("1.5"))
        count += normal(q) + mp.exp(-2*drift*gap/sigma**2) * normal(v)
    return {"density": density, "count": count}


def changed(coordinates, name, value):
    updated = coordinates.copy()
    updated[name] = value
    return updated


def discrepancy(actual, reference):
    value = mp.mpf(float(actual))
    error = abs(value - reference)
    return {"actual": float(actual), "reference_80digits": mp.nstr(reference, 75),
            "absolute": float(error), "normalized": float(error / (1 + abs(reference))),
            "relative": None if reference == 0 else float(error / abs(reference))}


def report_gradient(actual, coordinates, names, oracle, output):
    references, report = {}, {}
    for name in names:
        target = mp.diff(lambda value: oracle(changed(coordinates, name, value))[output],
                         coordinates[name])
        observed = actual["input_derivative"] if name == "input" else actual["parameter_gradient"][name]
        references[name] = target
        report[name] = discrepancy(observed, target)
    return references, report


def direction_for(semantic, mode):
    vector = dict(zip(NAMES, (.001, -.002, .01, .03, .2, .01, -.004, .003, .001)))
    vector.update(reset_gap=.002, refractory_delay=-.003,
                  input=.001 if semantic == "fixed_log_margin" else .03)
    if mode == "independent":
        vector["intervention_cost"] = .01
    return vector


def input_entries():
    entries = []
    for index, (name, parameters, margin, reset, delay) in enumerate(CASES):
        coordinates = {key: mp.mpf(float(value)) for key, value in asdict(parameters).items()}
        boundary = oracle_cell(coordinates).boundary
        physical = float(boundary * mp.exp(mp.mpf(float(margin))))
        for semantic, value in (("fixed_log_margin", margin), ("fixed_physical_value", physical)):
            entries.append(dict(case=index, name=name, parameters=parameters,
                                semantic=semantic, input=value, reset=reset, delay=delay,
                                near_boundary=False))
    name, parameters, _, reset, delay = CASES[0]
    coordinates = {key: mp.mpf(float(value)) for key, value in asdict(parameters).items()}
    physical = float(oracle_cell(coordinates).boundary * mp.exp(mp.mpf(float(1e-14))))
    entries.append(dict(case=0, name=name + "_near_boundary", parameters=parameters,
                        semantic="fixed_physical_value", input=physical,
                        reset=reset, delay=delay, near_boundary=True))
    return entries


def candidate(entry, mode, cost, times):
    return evaluate_cell(
        entry["parameters"], reset_gap=entry["reset"], refractory_delay=entry["delay"],
        **({"log_margin": entry["input"]} if entry["semantic"] == "fixed_log_margin"
           else {"physical_value": entry["input"]}),
        cost_mode=mode, intervention_cost=cost, times=times,
        direction=direction_for(entry["semantic"], mode))


def nonzero_relative_gate(error):
    return error["absolute"] <= 1e-28 if error["relative"] is None else error["relative"] <= 1e-8


def main():
    global ORIGINAL
    parser = argparse.ArgumentParser()
    parser.add_argument("--expected-manifest-sha", required=True)
    parser.add_argument("--out", type=Path, default=HERE / "result.json")
    args = parser.parse_args()
    if args.out.exists():
        raise FileExistsError("Create-only qualification output already exists")
    manifest = verify_manifest(args.expected_manifest_sha)
    wall, cpu = time.perf_counter(), time.process_time()
    started = datetime.now(timezone.utc).isoformat()
    mp.mp.dps = 80
    original_path = ROOT / ("history/upstream_951e/qualification/hcsn_reset_identification_20261204/"
                            "hx_reset_bridge/native_source/theory/he_xiong_reference.py")
    ORIGINAL = load("hx_regenerative_original_closed_reference", original_path)
    entries = input_entries()
    scalar_rows, activity_rows, semantic_checks, mesh_rows = [], [], [], []
    scalar_value_errors, scalar_gradient_errors, activity_value_errors, activity_gradient_errors = [], [], [], []
    cache_independent_gradients = {}
    for entry_index, entry in enumerate(entries):
        coordinates = {name: mp.mpf(float(value)) for name, value in asdict(entry["parameters"]).items()}
        coordinates.update(reset_gap=mp.mpf(float(entry["reset"])),
                           refractory_delay=mp.mpf(float(entry["delay"])),
                           input=mp.mpf(float(entry["input"])))
        times = [0., .01, entry["delay"], entry["delay"] + 1e-12, .51, 1.2]
        matched = candidate(entry, "matched", None, times)
        independent_at_match = matched["outputs"]["matched_cost"]["value"]
        treatments = (("matched", "matched", None), ("fixed_one", "independent", 1.),
                      ("fixed_at_matched_value", "independent", independent_at_match))
        point_results = {}
        for label, mode, cost in treatments:
            actual = matched if mode == "matched" else candidate(entry, mode, cost, times)
            point_results[label] = actual
            current = coordinates.copy()
            if mode == "independent":
                current["intervention_cost"] = mp.mpf(float(cost))
            names = tuple(actual["parameter_names"]) + ("input",)
            reference = oracle_scalars(current, entry["semantic"], mode)
            values = {name: discrepancy(actual["outputs"][name]["value"], reference[name])
                      for name in SCALAR_NAMES}
            scalar_value_errors.extend(values.values())
            derivatives, jvps = {}, {}
            for output in GRADIENT_OUTPUTS:
                if output != "policy_value" and (entry_index, output) in cache_independent_gradients:
                    references = cache_independent_gradients[(entry_index, output)].copy()
                    if mode == "independent":
                        references["intervention_cost"] = mp.mpf(0)
                    derivative = {
                        name: discrepancy(actual["outputs"][output]["input_derivative"] if name == "input"
                                          else actual["outputs"][output]["parameter_gradient"][name], references[name])
                        for name in names}
                else:
                    references, derivative = report_gradient(
                        actual["outputs"][output], current, names,
                        lambda point: oracle_scalars(point, entry["semantic"], mode), output)
                    if output != "policy_value":
                        cache_independent_gradients[(entry_index, output)] = references.copy()
                derivatives[output] = derivative
                scalar_gradient_errors.extend(derivative.values())
                direction = direction_for(entry["semantic"], mode)
                target = sum(references[name] * mp.mpf(float(direction.get(name, 0.))) for name in names)
                jvps[output] = discrepancy(actual["outputs"][output]["jvp"], target)
                scalar_gradient_errors.append(jvps[output])
            sign_preserved = all((actual["outputs"][name]["value"] < 0) == (reference[name] < 0)
                                 for name in ("equity", "reset_equity", "matched_cost"))
            necessary_control = (entry["case"] != 2 or (
                actual["financial_domain"]["boundary_cash"] > 0
                and actual["financial_domain"]["optimal_admissibility"] == "failed_necessary_check"
                and actual["outputs"]["equity"]["value"] < 0
                and actual["outputs"]["reset_equity"]["value"] < 0))
            near_gate = True
            if entry["near_boundary"] and mode == "matched":
                near_gate = (nonzero_relative_gate(values["policy_value"])
                             and nonzero_relative_gate(derivatives["policy_value"]["input"]))
            passed = (max(e["normalized"] for e in values.values()) <= 2e-9
                      and max(e["normalized"] for d in derivatives.values() for e in d.values()) <= 2e-7
                      and max(e["normalized"] for e in jvps.values()) <= 2e-7
                      and sign_preserved and necessary_control and near_gate)
            scalar_rows.append({
                "entry": entry_index, "case": entry["case"], "name": entry["name"],
                "semantic": entry["semantic"], "input": entry["input"],
                "near_boundary": entry["near_boundary"], "cost_treatment": label,
                "independent_cost": cost, "actual": actual,
                "value_errors": values, "gradient_errors": derivatives, "jvp_errors": jvps,
                "negative_sign_preserved": sign_preserved,
                "negative_control_failed_necessary_condition_preserved": necessary_control,
                "near_boundary_relative_gate": near_gate, "passed": bool(passed),
            })
        # Differentiate a matched point with K held fixed: prices alone cannot
        # distinguish it from differentiating the matching constraint.
        frozen = point_results["fixed_at_matched_value"]["outputs"]
        count = matched["outputs"]["discounted_firing_count"]["value"]
        identity_errors = {}
        for name in PHYSICAL_PARAMETERS:
            difference = (frozen["policy_value"]["parameter_gradient"][name]
                          - matched["outputs"]["policy_value"]["parameter_gradient"][name])
            expected = count * matched["outputs"]["matched_cost"]["parameter_gradient"][name]
            identity_errors[name] = discrepancy(difference, mp.mpf(expected))
        cost_identity = discrepancy(frozen["policy_value"]["parameter_gradient"]["intervention_cost"],
                                    -mp.mpf(count))
        activity_identical = all(
            point_results[label]["activity"][output]["value"] == matched["activity"][output]["value"]
            and all(value == 0. for value in point_results[label]["activity"][output]
                    ["parameter_gradient"]["intervention_cost"])
            for label in ("fixed_one", "fixed_at_matched_value") for output in ("density", "count"))
        matched_boundary_exact = (matched["outputs"]["boundary_policy_value"]["value"] == 0.
                                  and matched["outputs"]["boundary_log_margin_slope"]["value"] == 0.
                                  and matched["outputs"]["policy_value"] == matched["outputs"]["equity"])
        boundary_no_state_reset_dependence = all(
            point_results[label]["outputs"]["free_boundary"]["input_derivative"] == 0.
            and point_results[label]["outputs"]["free_boundary"]["parameter_gradient"]["reset_gap"] == 0.
            and point_results[label]["outputs"]["free_boundary"]["parameter_gradient"]["refractory_delay"] == 0.
            for label, _, _ in treatments)
        semantic_checks.append({"entry": entry_index,
            "fixed_cost_minus_matched_total_gradient": identity_errors,
            "partial_cost_equals_negative_discounted_count": cost_identity,
            "activity_cost_independent": activity_identical,
            "matched_value_and_boundary_identities": matched_boundary_exact,
            "free_boundary_no_state_or_reset_dependence": boundary_no_state_reset_dependence,
            "passed": bool(max(e["normalized"] for e in identity_errors.values()) <= 2e-7
                           and cost_identity["normalized"] <= 2e-7
                           and activity_identical and matched_boundary_exact
                           and boundary_no_state_reset_dependence)})

        # Activity is cost-independent, so qualify its complete financial chain
        # once per input rather than repeating the same 80-digit calculations.
        names = PHYSICAL_PARAMETERS + ("input",)
        direction = direction_for(entry["semantic"], "matched")
        for ti, observation in enumerate(times):
            reference = oracle_activity(coordinates, entry["semantic"], mp.mpf(float(observation)))
            values, derivatives, jvps = {}, {}, {}
            for output in ("density", "count"):
                actual = matched["activity"][output]
                values[output] = discrepancy(actual["value"][ti], reference[output])
                current_actual = {
                    "input_derivative": actual["input_derivative"][ti],
                    "parameter_gradient": {name: actual["parameter_gradient"][name][ti]
                                           for name in PHYSICAL_PARAMETERS}}
                references, derivative = report_gradient(
                    current_actual, coordinates, names,
                    lambda point: oracle_activity(point, entry["semantic"], mp.mpf(float(observation))), output)
                derivatives[output] = derivative
                target = sum(references[name] * mp.mpf(float(direction.get(name, 0.))) for name in names)
                jvps[output] = discrepancy(actual["jvp"][ti], target)
            activity_value_errors.extend(values.values())
            activity_gradient_errors.extend(e for d in derivatives.values() for e in d.values())
            activity_gradient_errors.extend(jvps.values())
            activity_rows.append({"entry": entry_index, "time": observation,
                "value_errors": values, "gradient_errors": derivatives, "jvp_errors": jvps,
                "passed": bool(max(e["normalized"] for e in values.values()) <= 1e-9
                               and max(e["normalized"] for d in derivatives.values() for e in d.values()) <= 1e-8
                               and max(e["normalized"] for e in jvps.values()) <= 1e-8)})

        if entry_index in (0, 2):
            process = matched["process"]
            model = Model(process["drift"], process["sigma"], process["initial_log_margin"],
                          process["reset_log_gap"], process["refractory_delay"])
            for step in (.02, .01, .005):
                history = causal_reference(model, 1.2, step)
                composed = candidate(entry, "matched", None, history["time"])["activity"]
                exact_flow = np.asarray(composed["density"]["value"])
                exact_count = composed["count"]["value"][-1]
                exact_delay = np.asarray(composed["density"]["parameter_gradient"]["refractory_delay"])
                mesh_rows.append({"entry": entry_index, "step": step,
                    "flow_normalized_error": float(np.max(abs(history["density"] - exact_flow) / (1 + abs(exact_flow)))),
                    "count_absolute_error": float(abs(np.trapezoid(history["density"], history["time"]) - exact_count)),
                    "delay_flow_normalized_error": float(np.max(abs(history["delay_tangent"] - exact_delay) / (1 + abs(exact_delay)))),
                    "delay_count": float(np.trapezoid(history["delay_tangent"], history["time"])),
                    "exact_delay_count": composed["count"]["parameter_gradient"]["refractory_delay"][-1],
                    "omitted_birth_tangent_max_absolute_difference": float(np.max(abs(history["omitted_birth_tangent"] - history["delay_tangent"])))})

    drift_signs = (scalar_rows[0]["actual"]["process"]["drift"] > 0
                   and scalar_rows[6]["actual"]["process"]["drift"] < 0)
    summary = {
        "input_entries": len(entries), "scalar_entries": len(scalar_rows),
        "time_observations": len(activity_rows),
        "passed_scalar_entries": sum(row["passed"] for row in scalar_rows),
        "passed_time_observations": sum(row["passed"] for row in activity_rows),
        "passed_semantic_checks": sum(row["passed"] for row in semantic_checks),
        "max_scalar_normalized_value_error": max(e["normalized"] for e in scalar_value_errors),
        "max_scalar_normalized_gradient_or_jvp_error": max(e["normalized"] for e in scalar_gradient_errors),
        "max_activity_normalized_value_error": max(e["normalized"] for e in activity_value_errors),
        "max_activity_normalized_gradient_or_jvp_error": max(e["normalized"] for e in activity_gradient_errors),
        "declared_drift_signs_retained": bool(drift_signs),
        "scope": "single fixed-half-line full-HX regenerative cell; no task or speed claim",
    }
    passed = (len(scalar_rows) == 21 and len(activity_rows) == 42
              and all(row["passed"] for row in scalar_rows + activity_rows + semantic_checks)
              and drift_signs)
    result = {
        "schema": "hepta.hcsn.hx-regenerative-cell-qualification.v1", "passed": bool(passed),
        "started_utc": started, "finished_utc": datetime.now(timezone.utc).isoformat(),
        "summary": summary,
        "cases": [dict(name=name, parameters=asdict(parameters), initial_margin=margin,
                       reset_gap=reset, refractory_delay=delay)
                  for name, parameters, margin, reset, delay in CASES],
        "scalar_rows": scalar_rows, "activity_rows": activity_rows,
        "derivative_semantics_checks": semantic_checks, "causal_renewal_comparisons": mesh_rows,
        "source_manifest_sha256": args.expected_manifest_sha,
        "source_sha256": manifest["source_sha256"],
        "oracle": "original closed HX resolvent plus independent reflection law, mp.diff, exact binary64 inputs",
        "oracle_digits": 80,
        "environment": dict(python=sys.version, platform=platform.platform(), numpy=np.__version__,
                            scipy=scipy.__version__, mpmath=mp.__version__),
        "compute_scope": "scalar mathematical qualification with oracle cost, not a throughput benchmark",
        "total_wall_seconds": time.perf_counter() - wall,
        "total_cpu_seconds": time.process_time() - cpu,
    }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open("x") as handle:
        json.dump(result, handle, indent=2, allow_nan=False)
        handle.write("\n")
    print(json.dumps(dict(passed=bool(passed), summary=summary,
                         total_wall_seconds=result["total_wall_seconds"],
                         total_cpu_seconds=result["total_cpu_seconds"]), indent=2))
    return 0 if passed else 2


if __name__ == "__main__":
    raise SystemExit(main())
