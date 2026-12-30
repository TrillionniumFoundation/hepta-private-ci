"""Frozen-grid high-precision and independent integration qualification."""
import hashlib
import importlib.util
import itertools
import json
import math
from pathlib import Path
import sys
import time

import mpmath as mp
import numpy as np
from scipy.integrate import quad_vec
from scipy.linalg import expm
from scipy.special import erfcx

from model import common_clock_pair, one_time_mean

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]


def high_precision(h, rho, a, t):
    h, rho, a, t = map(mp.mpf, (h, rho, a, t))
    s, e = h+rho, rho/(h+rho)
    response = mp.exp(s*s*t)*mp.erfc(s*mp.sqrt(t))
    ready = e+(a-e)*response
    count = h*(e*2*mp.sqrt(t/mp.pi)+(a-e)*(1-response)/s)
    return mp.matrix([ready, count])


def pair_reference(first, second, date):
    h1, rho1, a1 = map(mp.mpf, first)
    h2, rho2, a2 = map(mp.mpf, second)
    t = mp.mpf(date)
    e1, e2 = rho1/(h1+rho1), rho2/(h2+rho2)
    r = lambda s: mp.exp(s*s*t)*mp.erfc(s*mp.sqrt(t))
    r1, r2, rs = r(h1+rho1), r(h2+rho2), r(h1+rho1+h2+rho2)
    m1, m2 = e1+(a1-e1)*r1, e2+(a2-e2)*r2
    both = e1*e2+e1*(a2-e2)*r2+e2*(a1-e1)*r1+(a1-e1)*(a2-e2)*rs
    return np.array([float(1-m1-m2+both), float(m2-both), float(m1-both), float(both)]), float(both-m1*m2)


def independent_integral(h, rho, initial, date):
    generator = np.array([[-h, rho, 0.], [h, -rho, 0.], [h, 0., 0.]])
    initial_vector = np.array([initial, 1-initial, 0.])
    def integrand(z):
        state = expm(generator*(2*math.sqrt(date)*z)) @ initial_vector
        return (2*math.exp(-z*z)/math.sqrt(math.pi))*state[[0, 2]]
    value, estimate = quad_vec(integrand, 0., 8., epsabs=1e-12, epsrel=1e-12)
    tail_bound = 2*math.sqrt(date/math.pi)*math.exp(-64)+math.erfc(8)
    return value, float(estimate), tail_bound


def forced_bank(protocol):
    path = ROOT / "tools/hcsn/theta_memory_20261229/memory.py"
    raw = path.read_bytes()
    blob = hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()
    if blob != protocol["memory_git_blob"]:
        raise ValueError("positive-memory source identity mismatch")
    spec = importlib.util.spec_from_file_location("theta_clock_memory_source", path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    bank = module.from_tolerance(protocol["positive_bank_tolerance"])
    settings = protocol["forced_inputs"]
    starts, values, initial = settings["boundaries"], settings["values"], settings["initial"]
    dates = np.unique(np.concatenate([np.linspace(0, settings["maximum_date"], 401), starts]))
    state, wrong = bank.initial(initial), bank.initial(initial)
    records, previous = [], 0.
    variation = sum(abs(b-a) for a, b in zip(values, values[1:]))
    bound = bank.uniform_error_bound*(abs(initial-values[0])+variation)
    increments = np.diff([0.]+values)
    for date in dates:
        idx = int(np.searchsorted(starts, previous, side="right")-1)
        state = bank.lowpass_step(state, date-previous, value=values[idx])
        wrong = bank.step(wrong, date-previous, drive=values[idx])
        exact = initial*float(erfcx(math.sqrt(date)))
        exact += sum(change*(1-float(erfcx(math.sqrt(date-start))))
                     for start, change in zip(starts, increments) if start <= date)
        records.append(dict(date=float(date), exact=exact, lowpass=float(bank.output(state)),
                            raw_kernel_wrong_law=float(bank.output(wrong))))
        previous = date
    return dict(modes=bank.size, real_arithmetic_error_bound=bound,
                max_observed_error=max(abs(x["lowpass"]-x["exact"]) for x in records),
                max_wrong_law_gap=max(abs(x["raw_kernel_wrong_law"]-x["exact"]) for x in records),
                maximum_box_violation=max(max(-x["lowpass"], x["lowpass"]-1, 0) for x in records),
                memory_source_sha256=hashlib.sha256(raw).hexdigest(), records=records)


def main():
    started = time.perf_counter()
    version = 1
    while (HERE/f"RESULTS.local.v{version}.json").exists():
        version += 1
    destination = HERE/f"RESULTS.local.v{version}.json"
    protocol = json.loads((HERE/"PROTOCOL.json").read_text())
    mp.mp.dps = protocol["mp_dps"]
    grid, gates = protocol["grid"], protocol["gates"]
    parameters = list(itertools.product(grid["hazards"], grid["recoveries"], grid["initial_ready"]))
    records, pair_records, integrals, failures = [], [], [], []
    maxima = dict(value=0., count_relative=0., jacobian=0., joint=0., covariance=0.)
    checked = 0
    for h, rho, initial in parameters:
        for date in grid["dates"]:
            result = one_time_mean(h, rho, initial, date)
            expected_mp = high_precision(h, rho, initial, date)
            expected = np.array([float(x) for x in expected_mp])
            jac = np.empty((2, 3))
            for output in range(2):
                for column in range(3):
                    values = [mp.mpf(h), mp.mpf(rho), mp.mpf(initial), mp.mpf(date)]
                    def derivative_function(x):
                        changed = list(values)
                        changed[column] = x
                        return high_precision(*changed)[output]
                    jac[output, column] = float(mp.diff(derivative_function, values[column]))
            checked += 1
            if not all(np.isfinite(x).all() for x in (result["value"], result["jacobian"], expected, jac)):
                failures.append([h, rho, initial, date, "nonfinite value/Jacobian",
                                 repr(result["value"]), repr(result["jacobian"])])
                continue
            error = float(np.max(np.abs(result["value"]-expected)/(1+np.abs(expected))))
            gradient_error = float(np.max(np.abs(result["jacobian"]-jac)/(1+np.abs(jac))))
            relative = float(abs((mp.mpf(float(result["value"][1]))-expected_mp[1])/expected_mp[1])) if expected_mp[1] else abs(float(result["value"][1]))
            maxima["value"] = max(maxima["value"], error)
            maxima["count_relative"] = max(maxima["count_relative"], relative)
            maxima["jacobian"] = max(maxima["jacobian"], gradient_error)
            checked += 4
            if error > gates["scaled_values"]:
                failures.append([h, rho, initial, date, "value", error])
            if relative > gates["nonzero_count_relative"]:
                failures.append([h, rho, initial, date, "count_relative", relative])
            if gradient_error > gates["scaled_parameter_jacobian"]:
                failures.append([h, rho, initial, date, "jacobian", gradient_error])
            if not -1e-14 <= result["value"][0] <= 1+1e-14 or result["value"][1] < 0:
                failures.append([h, rho, initial, date, "positivity"])
            records.append(dict(parameters=[h, rho, initial, date], value=result["value"].tolist(),
                jacobian=result["jacobian"].tolist(), value_error=error,
                nonzero_count_relative_error=relative, jacobian_error=gradient_error))
    for index, first in enumerate(parameters):
        second = parameters[(7*index+3) % len(parameters)]
        for date in grid["dates"]:
            actual = common_clock_pair(first, second, date)
            expected, cov = pair_reference(first, second, date)
            error = float(np.max(np.abs(actual["probability"]-expected)))
            covariance_error = abs(actual["covariance"]-cov)
            maxima["joint"] = max(maxima["joint"], error)
            maxima["covariance"] = max(maxima["covariance"], covariance_error)
            checked += 3
            if max(error, covariance_error) > gates["joint_probability_absolute"]:
                failures.append([first, second, date, "joint/covariance", error, covariance_error])
            if abs(float(actual["probability"].sum())-1) > 1e-13 or actual["probability"].min() < -1e-14:
                failures.append([first, second, date, "joint probability conservation"])
            if not np.all(np.isfinite(actual["probability"])) or not math.isfinite(actual["covariance"]):
                failures.append([first, second, date, "finite probability"])
            pair_records.append(dict(first=first, second=second, date=date,
                probability=actual["probability"].tolist(), covariance=actual["covariance"],
                probability_error=error, covariance_error=covariance_error))
    for initial, date in itertools.product((0., 1.), (.01, 1., 10.)):
        value, estimate, tail = independent_integral(.5, .5, initial, date)
        actual = one_time_mean(.5, .5, initial, date)["value"]
        error = float(np.max(np.abs(actual-value)))
        checked += 1
        if not np.isfinite(value).all() or not math.isfinite(error) or error > gates["independent_integral_absolute"]:
            failures.append([initial, date, "independent matrix integral", error])
        integrals.append(dict(initial=initial, date=date, error=error,
                              quadrature_estimate=estimate, omitted_tail_bound=tail))
    bank = forced_bank(protocol)
    checked += 2
    if bank["max_observed_error"] > bank["real_arithmetic_error_bound"]+2e-13:
        failures.append(["forced lowpass", bank["max_observed_error"]])
    if bank["maximum_box_violation"] > 1e-13:
        failures.append("forced lowpass box")
    exact = one_time_mean(1., .5, 1., 1.)
    mean_clock = 1/3+2/3*math.exp(-1.5*exact["clock_mean"])
    half = one_time_mean(1., .5, 1., .5)["value"][0]
    reset = one_time_mean(1., .5, float(half), .5)["value"][0]
    controls = dict(common_clock_product_gap=abs(common_clock_pair((1., .5, 1.), (1., .5, 1.), 1.)["covariance"]),
        mean_clock_gap=abs(float(exact["value"][0])-mean_clock),
        incorrect_restart_gap=abs(float(exact["value"][0])-float(reset)),
        raw_kernel_forcing_gap=bank["max_wrong_law_gap"])
    for name, gap in controls.items():
        checked += 1
        if not math.isfinite(gap) or gap <= 1e-3:
            failures.append(["negative control not detected", name, gap])
    result = dict(schema=protocol["schema"], qualification_runner_revision=2,
        checked=checked, failed=len(failures),
        all_checks_passed=not failures, failures=failures, maximum_errors=maxima,
        single_cell=records, paired_cells=pair_records, independent_integrals=integrals,
        forced_relaxation=bank, negative_controls=controls,
        source_sha256={name:hashlib.sha256((HERE/name).read_bytes()).hexdigest()
                       for name in ("PROTOCOL.json", "model.py", "qualify.py")},
        environment=dict(numpy=np.__version__, mpmath=mp.__version__),
        elapsed_seconds=time.perf_counter()-started,
        scope="One-date clock laws and deterministic BV forcing; no multi-time feedback/HJB claim")
    with destination.open("x") as stream:
        stream.write(json.dumps(result, indent=2)+"\n")
    print(json.dumps({k:result[k] for k in ("checked", "failed", "all_checks_passed", "maximum_errors", "negative_controls", "elapsed_seconds")}))
    if failures:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
