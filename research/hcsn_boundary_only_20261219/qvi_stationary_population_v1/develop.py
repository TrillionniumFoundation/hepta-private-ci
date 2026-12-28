"""Preserved independent Green/Poisson/high-precision development checks."""

import argparse
from dataclasses import asdict
import hashlib
import json
import math
from pathlib import Path
import platform
import shutil
import sys
import time
import traceback

import mpmath as mp
import numpy as np
from scipy.optimize import brentq
import scipy

from stationary import Parameters, evaluate, parameters_from_qvi


def write_json(path, value):
    path.write_text(json.dumps(value, indent=2, allow_nan=False) + "\n")


def references(parameters, gap):
    v, diffusion, lam, g, r = [mp.mpf(value) for value in asdict(parameters).values()]
    d = mp.mpf(gap)
    a = v + diffusion * lam

    def rewards(x):
        e = mp.exp(-lam * x)
        n = -mp.expm1(-lam * x)
        t = x / v
        fx = x * x / (2 * v) + diffusion * x / (v * v)
        fe = n / (lam * a)
        fc = g / lam * (fe - t + lam * fx)
        fp = (2 * v + 3 * diffusion * lam) * n / (lam * a * a) - x * e / a
        return t, fx, fe, fc, fp

    t, fx, fe, fc, fp = rewards(d)
    length = d + v * r
    call_mean = lambda x: rewards(x)[3] / (r + x / v)
    risk_mean = lambda x: rewards(x)[4] / (r + x / v)
    result = {
        "gap": d,
        "cycle_active_time": t,
        "cycle_total_time": r + t,
        "firing_rate": 1 / (r + t),
        "active_mass": t / (r + t),
        "refractory_mass": r / (r + t),
        "occupation_x": fx,
        "occupation_exp": fe,
        "occupation_call": fc,
        "occupation_risk": fp,
        "occupation_call_d": mp.diff(lambda x: rewards(x)[3], d),
        "occupation_call_dd": mp.diff(lambda x: rewards(x)[3], d, 2),
        "occupation_risk_d": mp.diff(lambda x: rewards(x)[4], d),
        "occupation_risk_dd": mp.diff(lambda x: rewards(x)[4], d, 2),
        "call_mean": call_mean(d),
        "risk_mean": risk_mean(d),
        "call_mean_d": mp.diff(call_mean, d),
        "risk_mean_d": mp.diff(risk_mean, d),
        "call_mean_b": -mp.diff(call_mean, d),
        "risk_mean_b": -mp.diff(risk_mean, d),
        "firing_rate_b": v / (length * length),
        "active_mass_b": -v * r / (length * length),
    }
    functions = (
        lambda x: mp.mpf(1),
        lambda x: x,
        lambda x: mp.exp(-lam * x),
        lambda x: g / lam * (mp.expm1(-lam * x) + lam * x),
        lambda x: (1 + lam * x) * mp.exp(-lam * x),
    )
    kappa = v / diffusion
    head = -mp.expm1(-kappa * d) / (v * kappa)
    green = []
    poisson = []
    for index, function in enumerate(functions):
        left = mp.quad(
            lambda t: -mp.expm1(-kappa * d * t) * function(d * t) * d / v,
            [0, 1],
        )
        right = head * mp.quad(
            lambda y: mp.exp(-y) * function(d + y / kappa), [0, 1, mp.inf]
        )
        expected = rewards(d)[index]
        green.append({
            "value": str(left + right),
            "relative_error": float(abs(left + right - expected) / abs(expected)),
        })
        value = lambda x: rewards(x)[index]
        residual = diffusion * mp.diff(value, d, 2) - v * mp.diff(value, d) + function(d)
        poisson.append({
            "residual": str(residual),
            "scaled_error": float(abs(residual) / max(1, abs(function(d)))),
            "zero_boundary_value": str(value(mp.mpf(0))),
        })
    return result, green, poisson


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    started = time.perf_counter()
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=False)
    here = Path(__file__).resolve().parent
    sources = output / "sources"
    sources.mkdir()
    identities = {}
    for path in sorted(here.iterdir()):
        if path.suffix in {".py", ".json", ".md"}:
            shutil.copy2(path, sources / path.name)
            identities[path.name] = hashlib.sha256(path.read_bytes()).hexdigest()
    protocol = json.loads((here / "DEVELOPMENT_PROTOCOL.json").read_text())
    write_json(output / "identity.json", {
        "role": "development_only",
        "argv": sys.argv,
        "python": sys.version,
        "platform": platform.platform(),
        "numpy": np.__version__,
        "scipy": scipy.__version__,
        "mpmath": mp.__version__,
        "sources_sha256": identities,
    })
    mp.mp.dps = protocol["mpmath_digits"]
    checks = []
    cases = []
    try:
        for case in protocol["cases"]:
            case_started = time.perf_counter()
            parameters = Parameters(**{key: case[key] for key in Parameters.__annotations__})
            d = case["gap"]
            result = evaluate(parameters, d)
            reference, green, poisson = references(parameters, d)
            errors = {}
            for key, expected in reference.items():
                denominator = max(1, abs(expected)) if key.endswith("mean_d") or key.endswith("mean_b") else abs(expected)
                error = float(abs(mp.mpf(result[key]) - expected) / denominator)
                errors[key] = error
                gate = protocol["gradient_scaled_gate"] if key.endswith("mean_d") or key.endswith("mean_b") else protocol["float_relative_gate"]
                checks.append({"name": case["name"] + ":" + key, "pass": error <= gate, "error": error, "gate": gate})
            for index, item in enumerate(green):
                checks.append({"name": f"{case['name']}:green_{index}", "pass": item["relative_error"] <= protocol["green_relative_gate"]})
            for index, item in enumerate(poisson):
                checks.append({"name": f"{case['name']}:poisson_{index}", "pass": item["scaled_error"] <= protocol["poisson_scaled_gate"] and mp.mpf(item["zero_boundary_value"]) == 0})
            scan = [evaluate(parameters, float(value)) for value in np.logspace(*protocol["shape_gap_log10_range"], protocol["shape_gap_count"])]
            checks.append({"name": case["name"] + ":call_shape", "pass": all(item["call_mean_d"] > 0 for item in scan)})
            checks.append({"name": case["name"] + ":mass_and_range", "pass": all(abs(item["active_mass"] + item["refractory_mass"] - 1) <= 3e-16 and 0 <= item["risk_mean"] <= item["active_mass"] + 3e-16 for item in scan)})
            lo = min(d, parameters.v * parameters.refractory, 1.0) * 1e-6
            hi = max(d, parameters.v * parameters.refractory, 1.0)
            expansions = 0
            while evaluate(parameters, hi)["risk_mean_d"] > 0:
                hi *= 2
                expansions += 1
                if expansions > 200:
                    raise RuntimeError("Risk peak bracket was not found")
            peak = brentq(lambda value: evaluate(parameters, value)["risk_mean_d"], lo, hi, xtol=1e-13, rtol=1e-14)
            peak_checks = evaluate(parameters, peak * 0.5)["risk_mean_d"] > 0 and evaluate(parameters, peak * 2)["risk_mean_d"] < 0
            checks.append({"name": case["name"] + ":risk_peak_sides", "pass": bool(peak_checks)})
            v, diffusion, lam, g, r = asdict(parameters).values()
            naive = g / lam * ((1 - math.exp(-lam * d)) / (lam * (v + diffusion * lam)) - d / v + lam * (d * d / (2 * v) + diffusion * d / (v * v)))
            record = {
                "case": case,
                "result": result,
                "reference": {key: str(value) for key, value in reference.items()},
                "relative_or_scaled_errors": errors,
                "green_quadrature": green,
                "poisson": poisson,
                "shape_scan": scan,
                "risk_peak": {"gap": peak, "derivative": evaluate(parameters, peak)["risk_mean_d"], "bracket_expansions": expansions},
                "naive_occupation_call": naive,
                "naive_call_relative_error": float(abs(mp.mpf(naive) - reference["occupation_call"]) / abs(reference["occupation_call"])),
                "seconds": time.perf_counter() - case_started,
            }
            cases.append(record)
            write_json(output / (case["name"] + ".json"), record)
            print(json.dumps({"case": case["name"], "seconds": record["seconds"], "max_float_error": max(errors.values())}), flush=True)
        physical = parameters_from_qvi(-0.31, 0.69, 0.84, 1.07, 0.27)
        root_residual = physical.diffusion * physical.lam**2 + physical.v * physical.lam - 0.84
        checks.append({"name": "physical_lambda_residual", "pass": abs(root_residual) <= 5e-15, "residual": root_residual})
        for mu in (0.0, 0.1):
            rejected = False
            try:
                parameters_from_qvi(mu, 0.69, 0.84, 1.07, 0.27)
            except ValueError:
                rejected = True
            checks.append({"name": "nonnegative_drift_rejected:" + str(mu), "pass": rejected})
        summary = {"role": "development_only", "all_pass": all(item["pass"] for item in checks), "check_count": len(checks), "checks": checks, "case_count": len(cases), "seconds": time.perf_counter() - started}
        write_json(output / "summary.json", summary)
        print(json.dumps({key: summary[key] for key in ("role", "all_pass", "check_count", "case_count", "seconds")}), flush=True)
        return 0 if summary["all_pass"] else 1
    except Exception:
        write_json(output / "failure.json", {"traceback": traceback.format_exc(), "seconds": time.perf_counter() - started, "completed_cases": len(cases), "checks": checks})
        raise


if __name__ == "__main__":
    sys.exit(main())
