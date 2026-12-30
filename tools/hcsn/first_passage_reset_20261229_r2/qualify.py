"""Frozen count-law qualification; every science attempt has a new result file."""
import hashlib
import importlib.util
import itertools
import json
import math
from pathlib import Path
import platform
import sys
import time
import traceback

import mpmath as mp
import numpy as np
import scipy

import model
import oracles

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]


def clean(value):
    if isinstance(value, np.ndarray):
        return clean(value.tolist())
    if isinstance(value, (np.integer, np.floating)):
        return clean(value.item())
    if isinstance(value, dict):
        return {k: clean(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [clean(v) for v in value]
    if isinstance(value, mp.mpf):
        return str(value)
    if isinstance(value, float) and not math.isfinite(value):
        return repr(value)
    return value


def scaled(actual, expected):
    a, b = np.asarray(actual, dtype=float), np.asarray(expected, dtype=float)
    if not np.isfinite(a).all() or not np.isfinite(b).all():
        return math.inf
    return float(np.max(np.abs(a-b)/(1+np.abs(b))))


def run(protocol, check, report):
    mp.mp.dps = protocol["high_precision_digits"]
    config = protocol["small_cases"]
    largest = 0.
    small = []
    grid = itertools.product(config["initial_reset"], config["drifts"],
                             config["sigmas"], config["durations"], config["tilts"])
    for i, (pair, drift, sigma, date, tilt) in enumerate(grid):
        args = [*pair, drift, sigma, config["refractory"], date, tilt]
        result = model.evaluate(*args)
        target = oracles.evaluate(args)
        error = scaled(result["value"], target)
        largest = max(largest, error)
        check(f"values:{i}", error <= protocol["scaled_value_gate"], error)
        check(f"finite_derivatives:{i}", np.isfinite(result["jacobian"]).all())
        law = result["probabilities"]
        check(f"count_law:{i}", min(law) >= -2e-12 and abs(sum(law)-1) <= 2e-12
              and result["variance"] >= -2e-10
              and result["value"][2] >= tilt*result["value"][0]-2e-11)
        if tilt == 0:
            check(f"zero_tilt:{i}", result["value"][2] == 0
                  and result["jacobian"][2, 6] == result["value"][0])
        small.append({"inputs": args, "value": result["value"], "scaled_error": error})
    report["small_cases"] = small
    report["maximum_scaled_value_error"] = largest
    derivatives = []
    for i, args in enumerate(protocol["jacobian_cases"]):
        result = model.evaluate(*args)
        target = np.asarray(oracles.jacobian(args), dtype=float)
        error = scaled(result["jacobian"], target)
        check(f"mp80_jacobian:{i}", error <= protocol["scaled_jacobian_gate"], error)
        derivatives.append({"inputs": args, "observed": result["jacobian"],
                            "reference": target, "scaled_error": error,
                            "log_mgf": result["value"][2]})
    report["jacobian_cases"] = derivatives
    conv = []
    for i, args in enumerate(protocol["convolution_cases"]):
        reference = oracles.second_arrival_convolution(args)
        actual = model.evaluate(*args, 0.)["tails"][1]
        error = scaled(actual, reference)
        check(f"second_cycle_density_convolution:{i}", error <= protocol["quadrature_scaled_gate"], error)
        conv.append({"inputs": args, "direct": actual, "quadrature": str(reference), "scaled_error": error})
    report["convolution_cases"] = conv
    _boundaries(protocol, check, report)
    _source_and_controls(protocol, check, report)


def _boundaries(protocol, check, report):
    config = protocol["refractory_boundary"]
    rows = []
    for date in config["dates"]:
        result = []
        for shifted in [np.nextafter(date, -math.inf), date, np.nextafter(date, math.inf)]:
            args = [config["initial"], config["reset"], config["drift"], config["sigma"],
                    config["refractory"], float(shifted), config["tilt"]]
            output = model.evaluate(*args)
            error = scaled(output["value"], oracles.evaluate(args))
            check(f"integer_date:{date}:{shifted.hex()}", error <= protocol["scaled_value_gate"], error)
            result.append(output)
        gap = max(scaled(result[j]["jacobian"], result[1]["jacobian"]) for j in (0, 2))
        check(f"integer_date_gradient_continuity:{date}", gap <= protocol["scaled_jacobian_gate"], gap)
        rows.append({"date": date, "adjacent_gradient_scaled_gap": gap})
    report["refractory_boundaries"] = rows


def _source_and_controls(protocol, check, report):
    spec = protocol["source_kernel"]
    path = ROOT/spec["path"]
    raw = path.read_bytes()
    blob = hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()
    if blob != spec["git_blob"]:
        raise ValueError("Original financial HX source differs from the protocol")
    module_spec = importlib.util.spec_from_file_location("reset_original_hx", path)
    kernel = importlib.util.module_from_spec(module_spec)
    module_spec.loader.exec_module(kernel)
    base = kernel.BASE.copy()
    mu = base[0]-base[1]-base[2]**2/2
    rows = []
    for x in [.125, .25, 1., 2.]:
        value, jac = kernel.evaluate(base, x, coordinate="log_distance", mode="float64")
        log_f, dlog = model._hit(x, mu, base[2], base[6])
        f = math.exp(log_f)
        derivative = f*dlog
        check(f"source_F:{x}", scaled(f, value[2]) <= protocol["scaled_value_gate"])
        expected = [jac[2, -1], jac[2, 0], jac[2, 2]]
        actual = [derivative[0], derivative[1], derivative[2]-base[2]*derivative[1]]
        check(f"source_F_derivatives:{x}", scaled(actual, expected) <= protocol["scaled_jacobian_gate"])
        rows.append({"distance": x, "source_F": value[2], "actual_F": f})
    report["source_HX"] = {"git_blob": blob, "financial_log_drift": mu, "cases": rows,
                            "eventual_reset_quarter": model.long_time(.25, .25, mu, base[2], .25)}
    for drift in [-.25, 0., .25]:
        diagnostic = model.long_time(.25, .5, drift, .5, .25)
        check(f"long_time_regime:{drift}", diagnostic["eventual_cessation_almost_sure"] == (drift > 0))
    fixed = math.exp(model._hit(.25, .1, .5, 1.)[0])
    rate_prediction = -math.expm1(-fixed)
    check("negative:probability_as_hazard", abs(fixed-rate_prediction) > 1e-3)
    mean_only = math.exp(model._hit(.5, 0., .5, .1)[0])
    mixture = sum(math.exp(model._hit(x, 0., .5, .1)[0]) for x in [.25, .75])/2
    check("negative:mean_distance_restart", abs(mean_only-mixture) > 1e-3)
    moving = math.exp(model._hit(.25, .1-.5, .5, 1.)[0])
    check("negative:ignored_linear_boundary_velocity", abs(fixed-moving) > 1e-3)
    report["negative_controls"] = {"probability_as_hazard_gap": fixed-rate_prediction,
        "same_mean_distance_law_gap": mixture-mean_only, "ignored_boundary_velocity_gap": moving-fixed}
    invalids = [[.1,.5,0.,.5,.25,1.,0.], [.25,0.,0.,.5,.25,1.,0.],
                [.25,.5,0.,0.,.25,1.,0.], [.25,.5,0.,.5,0.,1.,0.],
                [.25,.5,0.,.5,.25,-1.,0.], [.25,.5,0.,.5,.25,1.,-1.],
                [.25,.5,math.nan,.5,.25,1.,0.], [True,.5,0.,.5,.25,1.,0.]]
    for i, values in enumerate(invalids):
        rejected = False
        try:
            model.evaluate(*values)
        except ValueError:
            rejected = True
        check(f"invalid:{i}", rejected)


def main():
    version = 1
    while (HERE/f"RESULTS.local.v{version}.json").exists():
        version += 1
    started = time.perf_counter()
    protocol = json.loads((HERE/"PROTOCOL.json").read_text())
    report = {"schema": "hepta.hcsn.first-passage-reset.results.v1",
              "environment": {"python": platform.python_version(), "numpy": np.__version__,
                              "scipy": scipy.__version__, "mpmath": mp.__version__},
              "source_sha256": {n: hashlib.sha256((HERE/n).read_bytes()).hexdigest()
                                for n in ["PROTOCOL.json", "model.py", "oracles.py", "qualify.py"]}}
    checks = []
    def check(name, predicate, detail=None):
        checks.append({"name": name, "passed": bool(predicate), "detail": clean(detail)})
    try:
        run(protocol, check, report)
    except Exception:
        report["execution_error"] = traceback.format_exc()
    report.update(checks=checks, check_count=len(checks),
                  passed=all(x["passed"] for x in checks) and "execution_error" not in report,
                  failed=[x for x in checks if not x["passed"]],
                  elapsed_seconds=time.perf_counter()-started)
    with (HERE/f"RESULTS.local.v{version}.json").open("x") as handle:
        json.dump(clean(report), handle, indent=2, allow_nan=False)
        handle.write("\n")
    print(json.dumps({k: report[k] for k in ["check_count", "passed", "failed", "elapsed_seconds"]}))
    if "execution_error" in report:
        print(report["execution_error"])
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
