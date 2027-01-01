"""Frozen direct-HX, derivative, rational admission and edit-bound checks."""
from fractions import Fraction
import hashlib
import importlib.util
import json
import math
from pathlib import Path
import platform
import time
import traceback

import mpmath as mp
import numpy as np
import scipy
from scipy.integrate import quad

import model

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]


def reference(x):
    r, delta, sigma, _, _, _, maturity, _, _ = map(mp.mpf, model.BASE)
    a = (r-delta-sigma*sigma/2)/(sigma*sigma)
    s = sigma*mp.sqrt(maturity)
    cdf = lambda z: mp.erfc(-z/mp.sqrt(2))/2
    return cdf(-x/s-a*s)+mp.exp(-2*a*x)*cdf(-x/s+a*s)


class Checks:
    def __init__(self):
        self.records = []

    def condition(self, name, passed, detail=None):
        self.records.append({"name": name, "passed": bool(passed), "detail": detail})

    def near(self, name, value, target, absolute, relative):
        value, target = np.asarray(value, float), np.asarray(target, float)
        finite = np.isfinite(value).all() and np.isfinite(target).all()
        ratio = float(np.max(np.abs(value-target)/(absolute+relative*np.abs(target)))) if finite else None
        self.condition(name, finite and ratio <= 1, {"max_error_over_tolerance": ratio})


def density_integral(x):
    r, delta, sigma, _, _, _, maturity, _, _ = model.BASE
    mu, variance = r-delta-sigma*sigma/2, sigma*sigma
    def integrand(t, derivative=False):
        if t == 0:
            return 0.
        density = x*math.exp(-(x+mu*t)**2/(2*variance*t))/(sigma*math.sqrt(2*math.pi*t**3))
        return density*(1/x-(x+mu*t)/(variance*t)) if derivative else density
    cuts = sorted({0., maturity, *[v for v in [x*x/variance*.1, x*x/variance, x*x/variance*10] if 0 < v < maturity]})
    values, errors = [], []
    for derivative in (False, True):
        parts = [quad(lambda t: integrand(t, derivative), a, b, epsabs=2e-13,
                      epsrel=2e-13, limit=200) for a, b in zip(cuts, cuts[1:])]
        values.append(sum(v for v, _ in parts))
        errors.append(sum(e for _, e in parts))
    return values, errors


def run(protocol, checks, report):
    mp.mp.dps = protocol["mp_dps"]
    rng, gates = np.random.default_rng(protocol["seed"]), protocol["gates"]
    source = ROOT/protocol["kernel_path"]
    raw = source.read_bytes()
    blob = hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()
    if blob != protocol["kernel_git_blob"]:
        raise ValueError("fixed financial kernel identity mismatch")
    spec = importlib.util.spec_from_file_location("hx_admission_reference", source)
    pinned = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(pinned)
    exact = tuple(Fraction(x) for x in model.BASE)
    a = (exact[0]-exact[1]-exact[2]**2/2)/exact[2]**2
    checks.condition("rational:parameter_bound", 0 <= a <= Fraction(2, 3) and exact[2]**2*exact[6] >= Fraction(1, 25))
    checks.condition("rational:lipschitz_constant", model.LIPSCHITZ == Fraction(11, 2)*Fraction(199, 200)/4)
    max_slope = 0.
    for k, x in enumerate(np.linspace(.005, 1, protocol["scalar_grid_count"])):
        value, derivative = model.first_hit(x)
        target, target_derivative = float(reference(mp.mpf(x))), float(mp.diff(reference, mp.mpf(x)))
        raw_values, jacobian = pinned.evaluate(pinned.BASE, float(x), coordinate="log_distance", mode="float64")
        checks.near(f"scalar:mp80:{k}", value, target, gates["scalar_value_abs"], gates["scalar_value_rel"])
        checks.near(f"scalar:derivative:{k}", derivative, target_derivative, gates["scalar_derivative_abs"], gates["scalar_derivative_rel"])
        checks.near(f"scalar:pinned:{k}", [value, derivative], [raw_values[2], jacobian[2, -1]], gates["scalar_derivative_abs"], gates["scalar_derivative_rel"])
        checks.condition(f"scalar:range_slope:{k}", 0 <= value <= 1 and -5.5 <= derivative <= 0)
        max_slope = max(max_slope, abs(float(derivative)))
    report["maximum_sampled_abs_F_prime"] = max_slope
    report["density_integrals"] = []
    for k, x in enumerate(protocol["density_integral_points"]):
        values, errors = density_integral(x)
        production = model.first_hit(x)
        checks.near(f"integral:{k}", production, values, gates["density_integral_abs"], gates["density_integral_rel"])
        report["density_integrals"].append({"x": x, "value_derivative": values, "quad_error_estimate": errors})
    for n in protocol["network_sizes"]:
        for k in range(protocol["network_cases_per_size"]):
            w, b, y = rng.normal(0, .4, (n, n)), rng.normal(0, 3, n), rng.uniform(size=n)
            if k < 3:
                b[:] = [-1000., 0., 1000.][k]
                y[:] = [0., .5, 1.][k]
            result = model.hazards(w, b, y)
            target = np.zeros((n, n))
            for i in range(n):
                pre = mp.mpf(b[i])+sum(mp.mpf(w[i, j])*mp.mpf(y[j]) for j in range(n))
                sigmoid = 1/(1+mp.exp(-pre))
                distance = mp.mpf(.005)+mp.mpf(.995)*sigmoid
                chain = mp.diff(reference, distance)*mp.mpf(.995)*sigmoid*(1-sigmoid)
                target[i] = [float(chain*mp.mpf(w[i, j])) for j in range(n)]
            checks.near(f"network:jac:{n}:{k}", result["memory_jacobian"], target, gates["network_derivative_abs"], gates["network_derivative_rel"])
            checks.condition(f"network:lipschitz:{n}:{k}", np.all(np.abs(result["memory_jacobian"]) <= float(model.LIPSCHITZ)*np.abs(w)+gates["finite_lipschitz_slack"]))
            other_w, other_b = w+rng.normal(0, .005, (n, n)), b+rng.normal(0, .005, n)
            eps = np.array(model.edit_bound(w, b, other_w, other_b), dtype=float)
            edited = model.hazards(other_w, other_b, y)
            checks.condition(f"network:edit:{n}:{k}", np.all(np.abs(result["hazard"]-edited["hazard"]) <= eps+gates["finite_lipschitz_slack"]))
        for k in range(protocol["projection_cases_per_size"]):
            w = rng.normal(size=(n, n))*[0., 1e-300, 1e-3, 1., 1e300][k % 5]
            result = model.radial_admission(w)
            checks.condition(f"projection:admitted:{n}:{k}", result["after"]["admitted"])
            checks.condition(f"projection:inward:{n}:{k}", all(abs(Fraction(float(result["weights"][i, j]))) <= abs(Fraction(float(w[i, j])))*result["column_scales"][j] for i in range(n) for j in range(n)))
            if result["before"]["admitted"]:
                checks.condition(f"projection:identity:{n}:{k}", np.array_equal(result["weights"], w))
    star = np.zeros((4, 4)); star[1:, 0] = .2
    true = model.admission(star)
    wrong_margins = .5-float(model.LIPSCHITZ)*np.abs(star).sum(axis=1)
    checks.condition("negative:wrong_row_gate", not true["admitted"] and float(wrong_margins.min()) > .1)
    report["wrong_row_control"] = {"true_min_column_margin": str(min(true["comparison_margins"])), "wrong_min_row_margin": float(wrong_margins.min())}
    invalid = [lambda: model.first_hit(-.1), lambda: model.first_hit(np.nan),
               lambda: model.hazards([[0]], [np.inf], [.5]),
               lambda: model.hazards([[0]], [0], [1.01]),
               lambda: model.admission([[np.nan]]), lambda: model.admission([[0]], 0),
               lambda: model.admission([[0]], .5), lambda: model.admission([[1, 2]]),
               lambda: model.edit_bound([[0]], [0], [[0, 0], [0, 0]], [0, 0])]
    for k, call in enumerate(invalid):
        rejected = False
        try:
            call()
        except (ValueError, TypeError):
            rejected = True
        checks.condition(f"invalid:{k}", rejected)


def main():
    started = time.perf_counter()
    protocol = json.loads((HERE/"PROTOCOL.json").read_text())
    version = 1
    while (HERE/f"RESULTS.local.v{version}.json").exists():
        version += 1
    path = HERE/f"RESULTS.local.v{version}.json"
    checks = Checks()
    report = {"schema": "hepta.hcsn.hx-feedback-admission.results.v1", "environment": {
        "python": platform.python_version(), "numpy": np.__version__, "scipy": scipy.__version__, "mpmath": mp.__version__, "execution": "local CPU"},
        "source_sha256": {name: hashlib.sha256((HERE/name).read_bytes()).hexdigest() for name in ["model.py", "qualify.py", "PROTOCOL.json"]}}
    try:
        run(protocol, checks, report)
    except Exception:
        report["execution_error"] = traceback.format_exc()
    report.update({"checks": checks.records, "check_count": len(checks.records),
                   "passed_count": sum(x["passed"] for x in checks.records),
                   "elapsed_seconds": time.perf_counter()-started})
    report["passed"] = all(x["passed"] for x in checks.records) and "execution_error" not in report
    with path.open("x") as handle:
        json.dump(report, handle, indent=2, allow_nan=False)
        handle.write("\n")
    print(json.dumps({"output": str(path), "passed": report["passed"], "checks": report["check_count"], "passed_count": report["passed_count"], "elapsed_seconds": report["elapsed_seconds"], "execution_error": report.get("execution_error")}))
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
