"""One preserved development check of the true Brownian history companion."""

import argparse
import hashlib
import json
import math
from pathlib import Path
import platform
import shutil
import time

import numpy as np
import scipy
from scipy.integrate import quad

import meanfield as model


def serializable(value):
    if isinstance(value, np.ndarray):
        return value.tolist()
    if isinstance(value, np.generic):
        return value.item()
    if isinstance(value, dict):
        return {key: serializable(item) for key, item in value.items()}
    if isinstance(value, (tuple, list)):
        return [serializable(item) for item in value]
    return value


def write(path, data):
    with path.open("x") as stream:
        json.dump(serializable(data), stream, indent=2, allow_nan=False)
        stream.write("\n")


def configuration(dynamic=True):
    physics = [{"drift": -.12, "diffusion": .55, "discount": .8,
                "refractory": .22, "reset_level": .45,
                "reward_slope": .8, "event_cost": .05},
               {"drift": .18, "diffusion": .65, "discount": .9,
                "refractory": .27, "reset_level": .6,
                "reward_slope": 1., "event_cost": .06}]
    b0 = np.array([0., .1])
    c0 = np.array([model.layer().inverse_boundary(p, b)["center"] for p, b in zip(physics, b0)])
    p = {"physics": physics, "initial_centers": c0,
         "initial_positions": np.array([.55, .75]), "speed_limits": np.array([.1, .12]),
         "horizon": .8, "bias": np.array([-.2, .15]),
         "call_weights": np.array([.4, .3]), "risk_weights": np.array([.5, .2]),
         "W": np.array([[.1, .2], [-.15, .05]]),
         "input_amplitudes": np.array([.1, .08]), "input_frequencies": np.array([2.5, 3.2]),
         "input_phases": np.array([.2, -.4])}
    if not dynamic:
        for name in ("bias", "call_weights", "risk_weights", "W", "input_amplitudes"):
            p[name] = np.zeros_like(p[name])
    return p


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    source = Path(__file__).resolve().parent
    sources = {}
    for filename in ("meanfield.py", "develop.py"):
        path = source / filename
        shutil.copy2(path, args.output / filename)
        sources[filename] = hashlib.sha256(path.read_bytes()).hexdigest()
    write(args.output / "freeze.json", {
        "sources": sources, "mode": "development", "fixed_intervals": 8,
        "dynamic_intervals": 8, "quadrature_order": 10,
        "difference_step": 2e-5, "gradient_absolute_gate": 3e-6,
        "scope": "Development of fixed-absolute-H continuous-law history collocation; not refinement qualification",
        "versions": {"python": platform.python_version(), "numpy": np.__version__, "scipy": scipy.__version__}})
    clock = time.perf_counter()
    try:
        p = configuration()
        roots = []
        for physical, initial in zip(p["physics"], p["initial_centers"]):
            centers = initial + np.array([-.12, -.02, 0., .02, .12])
            b, slope = model.boundary(centers, physical)
            reference = [model.layer().boundary_map(physical, c) for c in centers]
            roots.append({"centers": centers, "boundary": b, "slope": slope,
                          "reference_boundary": [item["boundary"] for item in reference],
                          "reference_slope": [item["center_derivative"] for item in reference]})
        write(args.output / "roots.json", roots)
        gaussian = []
        for mean in (-.3, .1, .6):
            for sd in (.1, .5):
                lam, gain = 1.7, .9
                actual, derivative = model.gaussian_channels(mean, sd, lam, gain)
                quadrature, errors = [], []
                for channel in range(3):
                    def integrand(y, differentiate=False):
                        density = math.exp(-.5 * ((y - mean) / sd) ** 2) / (sd * math.sqrt(2 * math.pi))
                        feature = (1. if channel == 0 else gain / lam * (math.expm1(-lam*y) + lam*y)
                                   if channel == 1 else (1 + lam*y)*math.exp(-lam*y))
                        return feature*density*((y-mean)/sd**2 if differentiate else 1.)
                    value, error = quad(integrand, 0., np.inf, epsabs=2e-12, epsrel=2e-12)
                    dvalue, derror = quad(lambda y: integrand(y, True), 0., np.inf, epsabs=2e-12, epsrel=2e-12)
                    quadrature.append([value, dvalue]);errors.append([error, derror])
                gaussian.append({"mean": mean, "sd": sd, "actual": actual, "derivative": derivative,
                                  "quadrature": quadrature, "quadrature_estimates": errors})
        write(args.output / "gaussian.json", gaussian)
        start = time.perf_counter()
        fixed_config = configuration(False)
        fixed = model.solve(fixed_config, 8, order=10)
        fixed_seconds = time.perf_counter() - start
        exact_flux = np.stack([model.fixed_boundary_flux(fixed["times"],
            fixed_config["initial_positions"][i] - fixed["boundaries"][i, 0],
            physical["reset_level"] - fixed["boundaries"][i, 0], physical)
            for i, physical in enumerate(p["physics"])])
        write(args.output / "fixed.json", {"config": fixed_config, "trace": fixed,
                                           "exact_flux": exact_flux, "seconds": fixed_seconds})
        start = time.perf_counter()
        dynamic = model.solve(p, 8, order=10, sensitivities=True)
        theta = model.parameter_vector(p)
        direction = .1 * np.sin(np.arange(len(theta)) + .4)
        step = 2e-5
        plus = model.solve(model.with_parameters(p, theta + step * direction), 8, order=10)
        minus = model.solve(model.with_parameters(p, theta - step * direction), 8, order=10)
        derivatives = {}
        for key, jacobian in (("flux", "flux_jacobian"), ("velocity", "velocity_jacobian"),
                              ("boundaries", "boundary_jacobian"), ("moments", "moment_jacobian")):
            fd = (plus[key] - minus[key]) / (2 * step)
            analytic = dynamic[jacobian] @ direction
            derivatives[key] = {"finite_difference": fd, "analytic": analytic,
                                 "maximum_absolute_error": float(np.max(np.abs(fd - analytic)))}
        write(args.output / "dynamic.json", {"config": p, "trace": dynamic,
                 "direction": direction, "step": step, "plus": plus, "minus": minus,
                 "derivatives": derivatives, "seconds": time.perf_counter() - start})
        summary = {"mode": "development", "root_max_error": max(np.max(np.abs(row["boundary"] - row["reference_boundary"])) for row in roots),
                   "slope_max_error": max(np.max(np.abs(row["slope"] - row["reference_slope"])) for row in roots),
                   "gaussian_max_error": max(np.max(np.abs(np.column_stack((row["actual"], row["derivative"])) - row["quadrature"])) for row in gaussian),
                   "fixed_flux_max_error_N8": float(np.max(np.abs(fixed["flux"] - exact_flux))),
                   "fixed_mass_max_residual_N8": float(np.max(np.abs(fixed["mass_residual"]))),
                   "dynamic_mass_max_residual_N8": float(np.max(np.abs(dynamic["mass_residual"]))),
                   "derivative_max_errors": {key: value["maximum_absolute_error"] for key, value in derivatives.items()},
                   "minimum_dynamic_reset_gap_lower": float(np.min(dynamic["uniform_reset_gap_lower"])),
                   "gradient_passed": all(value["maximum_absolute_error"] <= 3e-6 for value in derivatives.values()),
                   "science_seconds": time.perf_counter() - clock}
        write(args.output / "summary.json", summary)
        print(json.dumps(serializable(summary), indent=2))
    except Exception as error:
        write(args.output / "failure.json", {"type": type(error).__name__, "message": str(error),
                                             "partial_trace": getattr(error, "partial_trace", None),
                                             "seconds": time.perf_counter() - clock})
        raise


if __name__ == "__main__":
    main()
