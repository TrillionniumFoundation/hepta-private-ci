#!/usr/bin/env python3
"""Run the frozen finite qualification; never change a gate after execution.

All candidate exceptions and all oracle comparisons are retained. The output
must not exist. A failed qualification exits nonzero after writing its result.
"""
import argparse
from datetime import datetime, timezone
import hashlib
from importlib.metadata import version
import json
import math
from pathlib import Path
import platform
import sys
import time
import traceback

import mpmath as mp

from admissible_map import NumericalAdmissionError, PhysicalShape, evaluate
from oracle import Oracle, exact_float


HERE = Path(__file__).resolve().parent
OUTPUTS = ("P", "alpha", "b", "R")
INPUTS = ("C", "zeta", "z_alpha")
THRESHOLDS = {
    "value_relative": "5e-10",
    "jacobian_scaled": "2e-9",
    "jacobian_relative_meaningful": "2e-7",
    "meaningful_gradient_signal": "1e-7",
    "jvp_scaled": "2e-9",
    "oracle_scaled_consistency": "1e-35",
    "homogeneity_scaled": "5e-12",
}


def stamp():
    return datetime.now(timezone.utc).isoformat()


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def mptext(x):
    return mp.nstr(x, 80)


def number(x):
    y = float(x)
    return y if math.isfinite(y) else mptext(x)


def json_safe(value):
    """Preserve an unexpected nonfinite observation without invalid JSON."""
    if isinstance(value, float) and not math.isfinite(value):
        return {"nonfinite_float64": repr(value)}
    if isinstance(value, dict):
        return {key: json_safe(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [json_safe(item) for item in value]
    return value


def metric(checks, name, value, threshold, **context):
    checks.append({"name": name, **context, "value": number(value),
                   "threshold": threshold, "passed": bool(value <= mp.mpf(threshold))})


def assertion(checks, name, value, **context):
    checks.append({"name": name, **context, "passed": bool(value)})


def exact_shape(shape):
    return PhysicalShape(**{k: v for k, v in shape.items() if k != "name"})


def serialized_oracle(vals, internal, oracle):
    return {
        "values": dict(zip(OUTPUTS, map(mptext, vals))),
        "fixed_shape": {k: mptext(v) for k, v in oracle.f.items()},
        "internal": {k: ([mptext(t) for t in v] if k == "chain" else mptext(v))
                     for k, v in internal.items()},
    }


def final_domain(vals, internal):
    P, alpha, b, R = vals
    finite = all(mp.isfinite(x) for x in vals+tuple(internal[k] for k in ("N", "p", "g", "M_h")))
    return (finite and P > 0 and internal["N"] > 0 and b > 0 and 0 < alpha < 1
            and 0 < R < internal["M_h"] < min(internal["p"], internal["g"]))


def materialization_diagnostic(candidate, coords, y, internal, oracle):
    """Measure the separate financial-entry path; never gate or clip it."""
    f = oracle.f
    P64, alpha64 = exact_float(candidate.values[0]), exact_float(candidate.values[1])
    C64 = exact_float(coords[0])
    N = (P64/f["m"])*f["J"] + C64*f["n_C"]
    b = N/(f["A0"]+alpha64*f["I_G"]/f["m"])
    R = alpha64*b/f["m"]
    p, g = P64/f["m"], C64/(f["m"]*f["q"])
    mh = p*g/(p+g)
    original = {"N": internal["N"], "b": y[2], "R": y[3]}
    materialized = {"N": N, "b": b, "R": R}
    return {
        "diagnostic_only_not_a_gate": True,
        "exact_binary_P64": mptext(P64), "exact_binary_alpha64": mptext(alpha64),
        "values": {key: mptext(value) for key, value in materialized.items()},
        "N_sign": "positive" if N > 0 else "negative" if N < 0 else "zero",
        "relative_differences_from_latent": {
            key: number(abs(materialized[key]-original[key])/max(abs(original[key]), mp.mpf("1e-300")))
            for key in original},
        "signed_relative_differences_from_latent": {
            key: number((materialized[key]-original[key])/max(abs(original[key]), mp.mpf("1e-300")))
            for key in original},
        "materialized_final_strict_domain": bool(final_domain((P64, alpha64, b, R),
                                                               {"N": N, "p": p, "g": g, "M_h": mh})),
        "R_over_min_limit": mptext(R/min(p, g)),
    }


def check_derivative_oracle(checks, label, d64, d96, y, scales):
    for i, output in enumerate(OUTPUTS):
        den = max(abs(y[i]), mp.mpf("1e-300"))
        scale = scales[i]
        metric(checks, "oracle_64_96_scaled", abs(d64[i]-d96[i])*scale/den,
               THRESHOLDS["oracle_scaled_consistency"], derivative=label, output=output)
        metric(checks, "oracle_imaginary_scaled",
               max(abs(mp.im(d64[i])), abs(mp.im(d96[i])))*scale/den,
               THRESHOLDS["oracle_scaled_consistency"], derivative=label, output=output)


def qualify_main_case(shape, row, record):
    checks = record["checks"]
    coords = (row["C"], row["zeta"], row["z_alpha"])
    scales = tuple(exact_float(x) for x in (row["C"], row["zeta"], 1.0))
    oracle = Oracle(shape, row["epsilon"], dps=80)
    y, internal = oracle.values(coords)
    record["oracle"] = serialized_oracle(y, internal, oracle)
    assertion(checks, "oracle_final_strict_domain", final_domain(y, internal))
    chain = internal["chain"]
    assertion(checks, "oracle_intermediate_chain_strict",
              all(a < b for a, b in zip(chain, chain[1:])))

    candidate = None
    try:
        candidate = evaluate(*coords, shape=exact_shape(shape), epsilon=row["epsilon"])
        record["candidate"] = candidate.as_dict()
        assertion(checks, "candidate_admitted", True)
        # This gate independently inspects numeric outputs. Do not accept the
        # candidate's own success flag as evidence of its final inequalities.
        p = candidate.values[0] / shape["maturity"]
        g = row["C"] / (shape["maturity"]*(shape["r"]+shape["liquidity"]))
        independent_domain = {"N": candidate.diagnostics["N"], "p": p, "g": g,
                              "M_h": p*g/(p+g)}
        independently_valid = final_domain(candidate.values, independent_domain)
        record["independently_recomputed_candidate_domain"] = independent_domain
        assertion(checks, "candidate_final_strict_domain", independently_valid)
        assertion(checks, "candidate_domain_self_report_consistent",
                  candidate.diagnostics["strict_final_domain"] == independently_valid)
        record["separately_materialized_financial_parameters"] = materialization_diagnostic(
            candidate, coords, y, internal, oracle)
    except Exception as exc:
        record["candidate_exception"] = {"type": type(exc).__name__, "message": str(exc),
                                          "traceback": traceback.format_exc()}
        assertion(checks, "candidate_admitted", False)

    columns = []
    for j, input_name in enumerate(INPUTS):
        direction = tuple(1.0 if k == j else 0.0 for k in range(3))
        radius = scales[j] / 8
        d64 = oracle.derivative(coords, direction, radius, 64)
        d96 = oracle.derivative(coords, direction, radius, 96)
        columns.append(tuple(mp.re(d) for d in d96))
        record.setdefault("oracle_derivative_contours", []).append({
            "input": input_name, "radius": mptext(radius),
            "nodes_64": [[mptext(mp.re(d)), mptext(mp.im(d))] for d in d64],
            "nodes_96": [[mptext(mp.re(d)), mptext(mp.im(d))] for d in d96],
        })
        check_derivative_oracle(checks, input_name, d64, d96, y, (scales[j],)*4)

    record["oracle_jacobian"] = [[mptext(columns[j][i]) for j in range(3)] for i in range(4)]
    if candidate is not None:
        sensitivity = []
        for i, output in enumerate(OUTPUTS):
            den = max(abs(y[i]), mp.mpf("1e-300"))
            metric(checks, "value_relative", abs(exact_float(candidate.values[i])-y[i])/den,
                   THRESHOLDS["value_relative"], output=output)
            sensitivity_row = []
            for j, input_name in enumerate(INPUTS):
                reference = columns[j][i]
                actual = exact_float(candidate.jacobian[i][j])
                error = abs(actual-reference)
                signal = abs(reference)*scales[j]/den
                metric(checks, "jacobian_scaled", error*scales[j]/den,
                       THRESHOLDS["jacobian_scaled"], output=output, input=input_name)
                meaningful = signal >= mp.mpf(THRESHOLDS["meaningful_gradient_signal"])
                if meaningful:
                    metric(checks, "jacobian_relative_meaningful", error/abs(reference),
                           THRESHOLDS["jacobian_relative_meaningful"], output=output,
                           input=input_name, reference_scaled_signal=number(signal))
                sensitivity_row.append(number(signal))
            sensitivity.append(sensitivity_row)
        record["reference_scaled_sensitivity"] = sensitivity
        record["reference_scaled_row_sums"] = [number(mp.fsum(r)) for r in sensitivity]
        homogeneity = candidate.jvp((row["C"], row["zeta"], 0.0))
        target = (candidate.values[0], 0.0, candidate.values[2], candidate.values[3])
        record["homogeneity_jvp"] = list(homogeneity)
        for i, output in enumerate(OUTPUTS):
            den = max(abs(exact_float(candidate.values[i])), mp.mpf("1e-300"))
            metric(checks, "homogeneity_scaled", abs(exact_float(homogeneity[i])-exact_float(target[i]))/den,
                   THRESHOLDS["homogeneity_scaled"], output=output)
        assertion(checks, "structural_P_z_alpha_zero", candidate.jacobian[0][2] == 0.0)
        record["fixed_moment_relative_diagnostics"] = {
            key: number(abs(exact_float(candidate.diagnostics["fixed_shape"][key])-oracle.f[key])
                        /max(abs(oracle.f[key]), mp.mpf("1e-300")))
            for key in ("I_F", "I_G", "J", "A0", "n_C", "u", "v")
        }

    # Compute each direction once in binary float and use exactly those values
    # for both APIs. Do not mix exact rational and rounded direction inputs.
    directions = ((row["C"]/3.0, -row["zeta"]/4.0, 0.2),
                  (-row["C"]/5.0, row["zeta"]/6.0, -0.3))
    record["directional_checks"] = []
    for j, direction in enumerate(directions):
        d64 = oracle.derivative(coords, direction, mp.mpf(1)/8, 64)
        d96 = oracle.derivative(coords, direction, mp.mpf(1)/8, 96)
        label = "direction_" + str(j)
        check_derivative_oracle(checks, label, d64, d96, y, (mp.mpf(1),)*4)
        drecord = {"direction": list(direction),
                   "nodes_64": [[mptext(mp.re(d)), mptext(mp.im(d))] for d in d64],
                   "nodes_96": [[mptext(mp.re(d)), mptext(mp.im(d))] for d in d96]}
        if candidate is not None:
            actual = candidate.jvp(direction)
            drecord["candidate_jvp"] = list(actual)
            for i, output in enumerate(OUTPUTS):
                den = max(abs(y[i]), mp.mpf("1e-300"))
                metric(checks, "jvp_scaled", abs(exact_float(actual[i])-mp.re(d96[i]))/den,
                       THRESHOLDS["jvp_scaled"], direction=j, output=output)
        record["directional_checks"].append(drecord)
    record["passed"] = all(x["passed"] for x in checks)
    return record


def qualify_pressure(shape, row, record):
    checks = record["checks"]
    coords = (row["C"], row["zeta"], row["z_alpha"])
    oracle = Oracle(shape, row["epsilon"], dps=80)
    vals, internal = oracle.values(coords)
    record["oracle"] = serialized_oracle(vals, internal, oracle)
    assertion(checks, "oracle_final_strict_domain", final_domain(vals, internal))
    # Strictness of the intermediate chain can be below 80-digit resolution
    # for exp(-1000). Its analytic positivity proof still applies, but this
    # pressure gate deliberately checks only the final numerical domain.
    record["oracle_intermediate_chain_comparisons_diagnostic_only"] = [
        bool(a < b) for a, b in zip(internal["chain"], internal["chain"][1:])]
    try:
        result = evaluate(*coords, shape=exact_shape(shape), epsilon=row["epsilon"])
        record["candidate"] = result.as_dict()
        record["candidate_outcome"] = "admitted_unexpectedly"
        assertion(checks, "expected_numerical_admission_rejection", False)
    except NumericalAdmissionError as exc:
        record["candidate_outcome"] = "numerical_admission_rejection"
        record["candidate_exception"] = {"type": type(exc).__name__, "message": str(exc)}
        assertion(checks, "expected_numerical_admission_rejection", True)
    except Exception as exc:
        record["candidate_outcome"] = "unexpected_exception"
        record["candidate_exception"] = {"type": type(exc).__name__, "message": str(exc),
                                          "traceback": traceback.format_exc()}
        assertion(checks, "expected_numerical_admission_rejection", False)
    record["passed_as_pressure_diagnostic"] = all(c["passed"] for c in checks)
    record["qualified_map_point"] = False
    return record


def verify_manifest():
    path = HERE / "SOURCE_MANIFEST.json"
    manifest = json.loads(path.read_text())
    if manifest.get("state") != "frozen_after_independent_pre_execution_review":
        raise RuntimeError("source manifest has not been independently reviewed and frozen")
    checked = []
    for relative, expected in manifest["files"].items():
        actual = sha256(HERE / relative)
        if actual != expected:
            raise RuntimeError("source pin mismatch: " + relative)
        checked.append(relative)
    return {"manifest_sha256": sha256(path), "checked_relative_paths": checked,
            "file_sha256": manifest["files"]}


def build_summary(main, pressure):
    checks = [c for r in main+pressure for c in r.get("checks", [])]
    maxima = {}
    for check in checks:
        if "value" in check:
            value = mp.mpf(check["value"])
            key = check["name"]
            if key not in maxima or value > mp.mpf(maxima[key]["value"]):
                maxima[key] = {k: v for k, v in check.items() if k != "passed"}
    admitted = [r for r in main if "candidate" in r]
    constants = [r["candidate"]["diagnostics"]["fixed_shape"]["n_C"] for r in admitted]
    ratios = {key: [r["candidate"]["diagnostics"][key] for r in admitted]
              for key in ("R_over_M_h", "M_h_over_min_limit", "R_over_min_limit")}
    sensitivities = [r["reference_scaled_row_sums"] for r in admitted
                     if "reference_scaled_row_sums" in r]
    materialized = [r for r in admitted if "separately_materialized_financial_parameters" in r]
    return {
        "main_cases": len(main), "main_passed": sum(r.get("passed", False) for r in main),
        "main_admitted": len(admitted), "pressure_cases": len(pressure),
        "pressure_diagnostics_passed": sum(r.get("passed_as_pressure_diagnostic", False) for r in pressure),
        "pressure_points_added_to_qualified_domain": 0,
        "scalar_checks": len(checks), "scalar_checks_passed": sum(c["passed"] for c in checks),
        "maxima": maxima,
        "main_failures": [{"case": r["case"], "failed_checks": [c for c in r.get("checks", []) if not c["passed"]],
                           "fatal_exception": r.get("fatal_exception")}
                          for r in main if not r.get("passed", False)],
        "pressure_failures": [r["case"] for r in pressure if not r.get("passed_as_pressure_diagnostic", False)],
        "finite_envelope": {
            "scope": "These are finite-point sensitivity observations, not a whole-domain conditioning proof.",
            "n_C_range": [min(constants), max(constants)] if constants else None,
            "n_C_signs": sorted(set("positive" if x > 0 else "negative" if x < 0 else "zero" for x in constants)),
            "safety_ratio_ranges": {key: [min(v), max(v)] if v else None for key, v in ratios.items()},
            "scaled_jacobian_row_sum_ranges": {
                output: [min(row[i] for row in sensitivities), max(row[i] for row in sensitivities)]
                if sensitivities else None for i, output in enumerate(OUTPUTS)},
            "float64_intermediate_equalities_or_reversals": [
                {"case": r["case"], "strict_comparisons": r["candidate"]["diagnostics"]["intermediate_chain_strict"]}
                for r in admitted if not all(r["candidate"]["diagnostics"]["intermediate_chain_strict"])],
            "separately_materialized_financial_parameter_diagnostic": {
                "observed_cases": len(materialized),
                "diagnostic_only_not_a_gate": True,
                "nonpositive_numerators": [r["case"] for r in materialized
                    if r["separately_materialized_financial_parameters"]["N_sign"] != "positive"],
                "final_domain_failures": [r["case"] for r in materialized
                    if not r["separately_materialized_financial_parameters"]["materialized_final_strict_domain"]],
                "max_relative_difference_from_latent": {
                    key: max(({"case": r["case"], "value":
                               r["separately_materialized_financial_parameters"]["relative_differences_from_latent"][key]}
                              for r in materialized), key=lambda item: mp.mpf(item["value"]))
                    if materialized else None for key in ("N", "b", "R")},
            },
        },
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    if args.output.exists():
        raise FileExistsError("create-only qualification output already exists")
    started = stamp()
    wall_start, cpu_start = time.perf_counter(), time.process_time()
    pins = verify_manifest()
    roster = json.loads((HERE / "ROSTER.json").read_text())
    result = {
        "schema": "hepta.hcsn.hx-admissible-map.qualification.v1",
        "started_utc": started, "source_pins": pins,
        "scope": {"input_coordinates": list(INPUTS), "output_coordinates": list(OUTPUTS),
                  "fixed": ["r", "delta", "sigma", "maturity", "tax", "liquidity", "epsilon"],
                  "full_physical_parameter_jacobian": False, "candidate_autodiff": False,
                  "candidate_finite_differences": False, "training_or_remote_compute": False,
                  "historical_seven_case_labels_changed": False},
        "thresholds": THRESHOLDS,
        "environment": {"python": sys.version.split()[0], "system": platform.system(),
                        "machine": platform.machine(), "mpmath": version("mpmath"),
                        "numpy": version("numpy"), "scipy": version("scipy")},
        "main_cases": [], "pressure_cases": [],
    }
    with mp.workdps(80):
        for shape in roster["physical_shapes"]:
            for row in roster["coordinate_rows"]:
                record = {"case": shape["name"]+"/"+row["name"], "shape": shape,
                          "coordinates": row, "passed": False, "checks": []}
                try:
                    qualify_main_case(shape, row, record)
                except Exception as exc:
                    record["passed"] = False
                    record["fatal_exception"] = {"type": type(exc).__name__, "message": str(exc),
                                                 "traceback": traceback.format_exc()}
                result["main_cases"].append(record)
            print(json.dumps({"completed_shape": shape["name"],
                              "completed_main_cases": len(result["main_cases"])}), flush=True)
        shapes = {s["name"]: s for s in roster["physical_shapes"]}
        for row in roster["pressure_cases"]:
            record = {"case": row["name"], "shape": shapes[row["shape"]], "coordinates": row,
                      "checks": [], "passed_as_pressure_diagnostic": False}
            try:
                qualify_pressure(shapes[row["shape"]], row, record)
            except Exception as exc:
                record["passed_as_pressure_diagnostic"] = False
                record["fatal_exception"] = {"type": type(exc).__name__, "message": str(exc),
                                             "traceback": traceback.format_exc()}
            result["pressure_cases"].append(record)
        try:
            result["summary"] = build_summary(result["main_cases"], result["pressure_cases"])
        except Exception as exc:
            # The original records remain intact even if postprocessing fails.
            result["summary"] = {"fatal_exception": {"type": type(exc).__name__, "message": str(exc),
                                                       "traceback": traceback.format_exc()}}
    result["passed"] = (result["summary"].get("main_cases") == 45
                        and result["summary"].get("main_passed") == 45
                        and result["summary"].get("pressure_cases") == 4
                        and result["summary"].get("pressure_diagnostics_passed") == 4)
    result["finished_utc"] = stamp()
    result["wall_seconds"] = time.perf_counter()-wall_start
    result["process_cpu_seconds"] = time.process_time()-cpu_start
    with args.output.open("x", encoding="utf-8") as f:
        json.dump(json_safe(result), f, indent=2, allow_nan=False)
        f.write("\n")
    print(json.dumps(json_safe({"passed": result["passed"], "summary": result["summary"],
                      "wall_seconds": result["wall_seconds"], "result_sha256": sha256(args.output)}),
                     allow_nan=False), flush=True)
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
