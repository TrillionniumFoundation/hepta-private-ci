"""Independent fixed-point Gaussian accuracy and isolated R11 integration qualification."""
import argparse
from datetime import datetime, timezone
import hashlib
import importlib.util
import json
import math
from pathlib import Path
import platform
import sys
import time
import uuid
import warnings

import mpmath as mp
import numpy as np
import scipy

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
KERNEL = ROOT / "tools/hcsn/calibrated_operator_r11_20261031/numerics/kernel.py"
KERNEL_SHA = "1a7fb9480bca8fd127241b2488834bc682626f817469f8a69e07097f74adf4b6"


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


COEFF = load("hcsn_gaussian_qualified_coefficients", HERE / "coefficients.py")
SERVICE = load("hcsn_gaussian_qualified_service", HERE / "service.py")


def isolated_kernel(name):
    if hashlib.sha256(KERNEL.read_bytes()).hexdigest() != KERNEL_SHA:
        raise ValueError("Frozen R11 source changed")
    return load(name, KERNEL)


def bind_gaussian(module, native):
    def cdf(x):
        value = native.evaluate(x.v)
        density = native.evaluate(x.v, derivative=True)
        return module.Dual(value, density * x.g)
    def logcdf(x):
        value = native.evaluate(x.v)
        density = native.evaluate(x.v, derivative=True)
        if value <= 0:
            raise ValueError("CDF underflow in admitted Gaussian profile")
        return module.Dual(math.log(value), density / value * x.g)
    module.Phi, module.logPhi = cdf, logcdf


def run(build):
    started = time.perf_counter()
    native = SERVICE.ServiceGaussian(build)
    table = COEFF.construct()
    mp.mp.dps = 100
    checks, records = {}, {}
    values = list(np.linspace(-8., 8., 2049))
    for k in range(-7, 8):
        values.extend([math.nextafter(float(k), -math.inf),
                       math.nextafter(float(k), math.inf)])
    values += [-math.nextafter(0., 1.), -0., 0., math.nextafter(0., 1.), .1]
    exact_bits = []
    for derivative in (False, True):
        mismatches = 0
        for value in values:
            actual = native.evaluate(value, derivative)
            expected = COEFF.evaluate(value, table, derivative)
            mismatches += SERVICE.bits(actual) != SERVICE.bits(expected)
        exact_bits.append(dict(derivative=derivative, samples=len(values), mismatches=int(mismatches)))
    records["native_host_horner"] = exact_bits
    checks["native_horner_bits_match"] = all(row["mismatches"] == 0 for row in exact_bits)
    grid = list(np.linspace(-8., 8., 801))
    grid += [x for k in range(-7, 8) for x in
             (math.nextafter(float(k), -math.inf), float(k), math.nextafter(float(k), math.inf))]
    independent = []
    for derivative in (False, True):
        worst, argument = mp.mpf(0), None
        for x in grid:
            exact = (mp.exp(-mp.mpf(float(x))**2/2)/mp.sqrt(2*mp.pi)
                     if derivative else mp.erfc(-mp.mpf(float(x))/mp.sqrt(2))/2)
            difference = abs(mp.mpf(native.evaluate(x, derivative)) - exact)
            if difference > worst:
                worst, argument = difference, float(x)
        bound = table["derivative_uniform_absolute_bound" if derivative else "cdf_uniform_absolute_bound"]
        independent.append(dict(derivative=derivative, samples=len(grid),
                                maximum_error_100digits=mp.nstr(worst, 45),
                                worst_argument=argument, declared_uniform_bound=bound,
                                sampled_within_bound=bool(worst <= mp.mpf(bound))))
    records["independent_mpmath"] = independent
    checks["independent_samples_within_derived_bounds"] = all(r["sampled_within_bound"] for r in independent)
    invalid = [complex(1, 2), np.complex64(1+2j), np.complex128(1+2j),
               np.array(1+2j), np.array(1.), float("nan"), float("inf"),
               float("-inf"), math.nextafter(8., math.inf)]
    guards = []
    for function in (native.evaluate, lambda x: COEFF.evaluate(x, table)):
        for x in invalid:
            with warnings.catch_warnings(record=True) as caught:
                warnings.simplefilter("always")
                try:
                    function(x)
                    rejected = False
                except ValueError:
                    rejected = True
            guards.append(dict(type=type(x).__name__, rejected=rejected, warnings=len(caught)))
    checks["invalid_host_scalars_rejected_without_coercion"] = all(r["rejected"] and not r["warnings"] for r in guards)
    records["host_scalar_guards"] = guards
    original = isolated_kernel("hcsn_gaussian_r11_original")
    qualified = isolated_kernel("hcsn_gaussian_r11_native")
    bind_gaussian(qualified, native)
    scales = np.array([.08, .02, .23, 1., 1., .01, 1., 6.39, 61.68])
    parameter_sets = [original.BASE.copy(),
        original.BASE + np.array([.001, -.0004, .003, -.004, .003, .0005, .02, .04, -.2]),
        original.BASE + np.array([-.0008, .0005, -.002, .003, -.002, -.0004, -.015, -.03, .15])]
    integration = []
    for index, theta in enumerate(parameter_sets):
        boundary = original.evaluate(theta, 0., coordinate="log_distance")[0][0]
        for distance in (-1e-6, 1e-6, .0009, .0015, .0021, .03, .25, .55, .8):
            asset = boundary * math.exp(distance)
            reference, derivative = original.evaluate(theta, asset)
            actual, tangent = qualified.evaluate(theta, asset)
            column_scale = np.r_[scales, asset]
            integration.append(dict(parameter_case=index, log_distance=distance,
                fixed_asset=asset, value_max_abs=float(np.max(abs(actual-reference))),
                jacobian_scaled_max_abs=float(np.max(abs(tangent-derivative)*column_scale)),
                value_error=(actual-reference).tolist(),
                jacobian_error=(tangent-derivative).tolist()))
    records["r11_integration"] = integration
    checks["isolated_r11_values"] = max(r["value_max_abs"] for r in integration) < 1e-9
    checks["isolated_r11_jacobians"] = max(r["jacobian_scaled_max_abs"] for r in integration) < 1e-7
    finite = []
    for distance in (.03, .25, .55):
        theta = original.BASE.copy()
        boundary = original.evaluate(theta, 0., coordinate="log_distance")[0][0]
        asset = boundary * math.exp(distance)
        vector, scale = np.r_[theta, asset], np.r_[scales, asset]
        _, tangent = qualified.evaluate(theta, asset)
        target = tangent * scale
        for step in (2e-5, 5e-6):
            numeric = np.zeros_like(target)
            for column in range(10):
                delta = np.zeros(10)
                delta[column] = scale[column] * step
                p, q = vector + delta, vector - delta
                numeric[:, column] = (qualified.evaluate(p[:9], p[9])[0]
                                      - qualified.evaluate(q[:9], q[9])[0])/(2*step)
            error = float(np.linalg.norm(numeric-target)/max(1., np.linalg.norm(target)))
            finite.append(dict(distance=distance, step=step, relative_l2=error,
                               max_scaled_component_error=float(np.max(abs(numeric-target)))))
    records["r11_finite_differences"] = finite
    checks["r11_native_derivatives_match_two_step_fd"] = all(row["relative_l2"] < 2e-5 for row in finite)
    checks["source_kernel_unchanged"] = hashlib.sha256(KERNEL.read_bytes()).hexdigest() == KERNEL_SHA
    return dict(schema="hepta.hcsn.gaussian-native-numerical-qualification.v1",
        execution_id=str(uuid.uuid4()), completed_at_utc=datetime.now(timezone.utc).isoformat(),
        runtime_seconds=time.perf_counter()-started,
        build=native.manifest, source_kernel_sha256=KERNEL_SHA,
        source_sha256={p.name: hashlib.sha256(p.read_bytes()).hexdigest()
                       for p in (HERE/"service.py",HERE/"coefficients.py",Path(__file__))},
        native_calls=native.calls, maximum_abs_native_argument=native.maximum_abs_argument,
        checks=checks, acceptance=all(checks.values()), records=records,
        versions=dict(python=platform.python_version(),numpy=np.__version__,
                      scipy=scipy.__version__,mpmath=mp.__version__),
        mathematical_scope="Derived uniform bounds assume faithful declared integer fixed-point arithmetic and nearest-even output encoding; finite native samples are independent execution evidence, not a compiler refinement proof.",
        derivative_scope="Derivative export approximates the smooth exact Gaussian derivative. It is not the global derivative of the rounded piecewise forward map.",
        r11_scope="Only Phi and logPhi value/tangent evaluations are replaced in an isolated copy. exp, log, sqrt, solver, state dynamics and parameter/readout computations remain on host; no frozen module was modified.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--build-directory", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = run(args.build_directory)
    with args.output.open("x", encoding="utf-8") as file:
        file.write(json.dumps(result, indent=2, allow_nan=False)+"\n")
    print(json.dumps({k:result[k] for k in ("execution_id","acceptance","checks","native_calls",
                                          "runtime_seconds","maximum_abs_native_argument")}))
    raise SystemExit(0 if result["acceptance"] else 1)
