"""Prospective fixed-clock score gate: deterministic quadrature, no sampler/RNG."""

import argparse
from fractions import Fraction as F
import hashlib
import json
import math
from pathlib import Path
import platform
import sys
import types

import numpy as np


PINS = {
    "source": (5494, "bdb5f25cdc8c89f9b239710b9dfdb59dab3881e7b8e842d759724edc11b30386"),
    "reference": (7663, "09195505f4d9d40155e1a52a5fff8b3ab5002c0b17ba14411269dbd9df4228ac"),
}
MUS = (-0.5, 0.0, 0.5)
GAP = SIGMA = CLOCK = 0.75
BARRIER = 1.25
ORDERS = (32, 64)
STEPS = (1e-5, 5e-6)
INTEGRAL_LIMIT = 5e-11
REFINEMENT_LIMIT = 5e-12
FD_LIMIT = 2e-8
TRACE = {}


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def max_error(actual, expected):
    difference = np.abs(np.asarray(actual) - np.asarray(expected))
    require(bool(np.isfinite(difference).all()), "nonfinite comparison")
    return float(np.max(difference))


def load_sources(paths):
    before, raw = {}, {}
    for name, path in paths.items():
        raw[name] = path.read_bytes()
        before[name] = identity(raw[name])
        if name in PINS:
            require((len(raw[name]), before[name]["sha256"]) == PINS[name],
                    name + " does not match frozen source")
    prefix = "_fixed_clock_gate"
    for name in (prefix, prefix + ".initial_gap_20261217", prefix + ".one_hit_clock"):
        package = types.ModuleType(name)
        package.__path__ = []
        sys.modules[name] = package
    modules = {}
    for key, name in (
        ("reference", prefix + ".initial_gap_20261217.initial_gap_kernel"),
        ("source", prefix + ".one_hit_clock.fixed_clock_score"),
    ):
        module = types.ModuleType(name)
        module.__file__ = str(paths[key])
        module.__package__ = name.rsplit(".", 1)[0]
        sys.modules[name] = module
        exec(compile(raw[key], str(paths[key]), "exec"), module.__dict__)
        modules[key] = module
    return modules, before


def cdf_reference(time, mu):
    if time == 0.0:
        return 0.0, np.zeros(4)
    root = math.sqrt(time)
    x = (mu * time - GAP) / (SIGMA * root)
    image = math.exp(2.0 * mu * GAP / SIGMA**2) * 0.5 * math.erfc(
        (GAP + mu * time) / (math.sqrt(2.0) * SIGMA * root))
    normal = math.exp(-0.5 * x * x) / math.sqrt(2.0 * math.pi)
    probability = 0.5 * math.erfc(-x / math.sqrt(2.0)) + image
    gradient = np.array([
        -2.0 * normal / (SIGMA * root) + 2.0 * mu * image / SIGMA**2,
        2.0 * GAP * image / SIGMA**2,
        2.0 * GAP * normal / (SIGMA**2 * root) - 4.0 * mu * GAP * image / SIGMA**3,
        0.0,
    ])
    return probability, gradient


def nodes(intervals, order):
    abscissas, weights = np.polynomial.legendre.leggauss(order)
    points, measures = [], []
    for left, right in intervals:
        points.append((right + left) / 2.0 + (right - left) * abscissas / 2.0)
        measures.append((right - left) * weights / 2.0)
    return np.concatenate(points), np.concatenate(measures)


def rational_tail_bounds():
    # e>2 and 1/sqrt(2*pi)<1 give phi(12)<2^-72; these bounds are exact rationals.
    phi = F(1, 2**72)
    i0, i1, i2 = phi / 12, phi, (12 + F(1, 12)) * phi
    hit = [6*i0, 6*(F(4, 3)*(i0+i2)+F(8, 9)*i0), 12*i0,
           8*(i2+F(8, 3)*i0), F(0), 24*i0, F(9, 2)*i0]
    survival = [i0, F(16, 9)*i1+F(4, 3)*i0, F(4, 3)*i1,
                F(4, 3)*(i2+3*i0), F(0), F(4, 3)*i2, F(3, 4)*i0]
    require(max(hit + survival) < F(1, 10**18), "tail bound exceeds frozen limit")
    return {"columns": ["mass", "score_g", "score_mu", "score_sigma", "score_b",
                        "fisher_mu_mu", "duration"],
            "hit": list(map(str, hit)), "survival": list(map(str, survival)),
            "is_quadrature_or_f64_error_bound": False}


def branch_integrals(api, hit, mu, order):
    intervals = ([(CLOCK / 2**(j+1), CLOCK / 2**j) for j in range(8)]
                 if hit else
                 [(j*(GAP-mu*CLOCK+12*SIGMA)/16,
                   (j+1)*(GAP-mu*CLOCK+12*SIGMA)/16) for j in range(16)])
    observed, weights = nodes(intervals, order)
    result = api(hit, observed, GAP, mu, SIGMA, BARRIER, clock=CLOCK)
    mass = weights * np.exp(result["log_density"])
    return np.concatenate((
        [np.sum(mass)],
        np.sum(mass[:, None] * result["score"], axis=0),
        [np.sum(mass * result["score"][:, 1]**2)],
        [np.sum(mass * result["state"][:, 0])],
    ))


def normalization_group(api):
    rows = TRACE["normalization_and_stopped_drift"] = []
    tails = rational_tail_bounds()
    for mu in MUS:
        probability, gradient = cdf_reference(CLOCK, mu)
        estimates = []
        for order in ORDERS:
            hit = branch_integrals(api, True, mu, order)
            survival = branch_integrals(api, False, mu, order)
            time, weight = nodes([(j*CLOCK/16, (j+1)*CLOCK/16) for j in range(16)], order)
            mean_duration = math.fsum(float(w)*(1.0-cdf_reference(float(t), mu)[0])
                                      for t, w in zip(time, weight, strict=True))
            row = {"mu": mu, "order": order, "hit": hit.tolist(),
                   "survival": survival.tolist(), "cdf": probability,
                   "cdf_derivative": gradient.tolist(), "cdf_mean_duration": mean_duration}
            rows.append(row)
            require(max_error(hit[:5], np.r_[probability, gradient]) <= INTEGRAL_LIMIT,
                    "hit mass/score integral disagrees with independent CDF")
            require(max_error(survival[:5], np.r_[1-probability, -gradient]) <= INTEGRAL_LIMIT,
                    "survival mass/score integral disagrees with independent CDF")
            require(abs(hit[0]+survival[0]-1.0) <= INTEGRAL_LIMIT, "joint normalization")
            require(max_error(hit[1:5]+survival[1:5], np.zeros(4)) <= INTEGRAL_LIMIT,
                    "joint mean score is nonzero")
            require(abs(hit[6]+survival[6]-mean_duration) <= INTEGRAL_LIMIT,
                    "joint duration versus independent CDF survival integral")
            require(abs(hit[5]+survival[5]-mean_duration/SIGMA**2) <= INTEGRAL_LIMIT,
                    "stopped-Ito drift Fisher identity")
            estimates.append(np.r_[hit, survival, mean_duration])
        require(max_error(*estimates) <= REFINEMENT_LIMIT, "quadrature refinement disagreement")
    return {"name": "normalization_and_stopped_drift", "profiles": 3, "orders": list(ORDERS),
            "tail_bounds": tails, "rows": rows}


def mixed_inputs():
    raw_mark = np.arange(24).reshape(3, 8) % 3 == 0
    raw_observed = np.where(raw_mark, 0.25, np.linspace(0.25, 1.75, 24).reshape(3, 8))
    physical = (np.full((3, 1), GAP), np.array(MUS).reshape(3, 1), np.array(SIGMA),
                np.array([1.0, 1.125, 1.25, 1.5]))
    return raw_mark[:, ::2], raw_observed[:, ::2], physical


def finite_difference_group(api, reference):
    rows = TRACE["fixed_observation_and_broadcast"] = []
    for mu in MUS:
        for hit, observed in ((True, 0.25), (False, 0.375)):
            physical = [GAP, mu, SIGMA, BARRIER]
            result = api(hit, observed, *physical, clock=CLOCK)
            for index in range(4):
                for step in STEPS:
                    plus, minus = physical.copy(), physical.copy()
                    plus[index] += step
                    minus[index] -= step
                    finite_difference = float((
                        api(hit, observed, *plus, clock=CLOCK)["log_density"]
                        - api(hit, observed, *minus, clock=CLOCK)["log_density"]) / (2*step))
                    expected = float(result["score"][index])
                    rows.append({"mu": mu, "hit": hit, "coordinate": index, "step": step,
                                 "finite_difference": finite_difference, "score": expected})
                    require(abs(finite_difference-expected) <= FD_LIMIT*(1+abs(expected)),
                            "fixed-observation score finite difference")
    mark, observed, physical = mixed_inputs()
    require(not mark.flags.c_contiguous and not observed.flags.c_contiguous, "noncontiguous fixture")
    result = api(mark, observed, *physical, clock=CLOCK)
    require(result["parameter_shapes"] == ((3, 1), (3, 1), (), (4,)), "physical input shapes")
    broadcast = np.broadcast_arrays(*physical)
    for index in np.ndindex(mark.shape):
        scalar = api(bool(mark[index]), float(observed[index]),
                     *(float(value[index]) for value in broadcast), clock=CLOCK)
        for name in ("log_density", "score", "state", "state_jacobian"):
            require(max_error(result[name][index], scalar[name]) <= 2e-14, "masked/scalar mismatch")
    old = reference.initial_gap_log_density_score(
        np.zeros(np.count_nonzero(~mark), dtype=np.int64), observed[~mark],
        *(value[~mark] for value in broadcast), CLOCK)
    require(np.array_equal(result["log_density"][~mark], old["log_density"]), "n=0 log-density wiring")
    require(np.array_equal(result["score"][~mark], old["score"][:, :4]), "n=0 score column wiring")
    return {"name": "fixed_observation_and_broadcast", "finite_differences": rows,
            "mixed_shape": list(mark.shape), "mixed_hit_count": int(mark.sum()),
            "n0_bitwise_equal": True, "mixed_result": {k: result[k].tolist()
            for k in ("log_density", "score", "state", "state_jacobian")}}


def reduce_to_shape(value, shape):
    while value.ndim > len(shape):
        value = value.sum(axis=0)
    for axis, size in enumerate(shape):
        if size == 1 and value.shape[axis] != 1:
            value = value.sum(axis=axis, keepdims=True)
    require(value.shape == shape, "broadcast VJP reduction shape")
    return value


def state_and_vjp_group(api):
    mark, observed, physical = mixed_inputs()
    result = api(mark, observed, *physical, clock=CLOCK)
    expected = np.zeros(mark.shape + (3, 4))
    expected[..., 1, 3], expected[..., 2, 3] = mark, ~mark
    require(np.array_equal(result["state_jacobian"], expected), "reset state Jacobian")
    a = (np.arange(12).reshape(3, 4)-5.5)/13
    c = np.array([0.125, -0.75, 0.5]) + np.arange(12).reshape(3, 4, 1)/100
    local = a[..., None]*result["score"] + np.einsum("...d,...di->...i", c, result["state_jacobian"])
    gradients = tuple(reduce_to_shape(local[..., j], value.shape) for j, value in enumerate(physical))
    raw_directions = [
        ([[.2], [-.1], [.3]], [[-.1], [.2], [-.2]], .15, [.2, -.3, .1, .4]),
        ([[-.2], [.25], [.1]], [[.3], [-.15], [.1]], -.1, [-.1, .2, .3, -.2]),
        ([[.1], [.1], [-.25]], [[-.25], [-.1], [.2]], .2, [.3, .1, -.2, .25]),
    ]
    rows = TRACE["state_paths_and_broadcast_vjp"] = []
    def objective(values):
        out = api(mark, observed, *values, clock=CLOCK)
        return float(np.sum(a*out["log_density"]) + np.sum(c*out["state"]))
    for number, raw in enumerate(raw_directions):
        direction = tuple(np.asarray(value, dtype=np.float64) for value in raw)
        analytic = sum(float(np.sum(g*d)) for g, d in zip(gradients, direction, strict=True))
        for step in STEPS:
            plus = tuple(v+step*d for v, d in zip(physical, direction, strict=True))
            minus = tuple(v-step*d for v, d in zip(physical, direction, strict=True))
            numeric = (objective(plus)-objective(minus))/(2*step)
            rows.append({"kind": "broadcast_vjp", "direction": number, "step": step,
                         "analytic": analytic, "finite_difference": numeric})
            require(abs(numeric-analytic) <= FD_LIMIT*(1+abs(analytic)), "broadcast VJP")
    for hit in (True, False):
        def next_objective(barrier):
            first = api(hit, 0.25 if hit else 0.625, GAP, 0.0, SIGMA, barrier, clock=CLOCK)
            second = api(False, 0.375, first["state"][1], 0.0, SIGMA, barrier, clock=CLOCK)
            return float(first["log_density"]+second["log_density"]+second["state"][2]), second
        _, second = next_objective(BARRIER)
        analytic = 1.0 + (float(second["score"][0]) if hit else 0.0)
        if hit:
            require(abs(analytic-1.0) > 0.25, "hit detach counterexample became vacuous")
        for step in STEPS:
            numeric = (next_objective(BARRIER+step)[0]-next_objective(BARRIER-step)[0])/(2*step)
            rows.append({"kind": "next_gap_path", "hit": hit, "step": step,
                         "analytic": analytic, "finite_difference": numeric,
                         "incorrect_hit_detach_prediction": 1.0 if hit else None})
            require(abs(numeric-analytic) <= FD_LIMIT*(1+abs(analytic)), "next gap barrier path")
    return {"name": "state_paths_and_broadcast_vjp", "rows": rows,
            "gradients": [v.tolist() for v in gradients]}


def rejection_group(api):
    base = dict(hit=True, observation=0.25, initial_gap=GAP, drift=0.0,
                sigma=SIGMA, barrier=BARRIER, clock=CLOCK)
    cases = [
        ("integer_mark", {"hit": 1}, "bool"),
        ("float32_observation", {"observation": np.float32(.25)}, "float64"),
        ("nonfinite_observation", {"observation": math.nan}, "finite"),
        ("zero_observation", {"observation": 0.0}, "0<s<clock"),
        ("hit_clock_boundary", {"observation": CLOCK}, "0<s<clock"),
        ("hit_after_clock", {"observation": 1.0}, "0<s<clock"),
        ("float32_physical", {"initial_gap": np.float32(GAP)}, "float64"),
        ("gap_domain", {"initial_gap": 0.03}, "profile"),
        ("drift_domain", {"drift": 2.0}, "profile"),
        ("sigma_domain", {"sigma": 0.49}, "profile"),
        ("barrier_domain", {"barrier": 0.24}, "profile"),
        ("zero_clock", {"clock": 0.0}, "clock"),
        ("nonfinite_clock", {"clock": math.inf}, "clock"),
        ("tensor_clock_type", {"clock": np.float64(CLOCK)}, "clock"),
        ("clock_domain", {"clock": 2.1}, "clock"),
        ("empty_mark", {"hit": np.array([], dtype=bool)}, "bool"),
        ("empty_physical", {"sigma": np.array([], dtype=np.float64)}, "nonempty"),
        ("broadcast_mismatch", {"hit": np.array([True, False]),
                                "initial_gap": np.full(3, GAP)}, "shape"),
        ("huge_survival", {"hit": False, "observation": 1e308}, "F64"),
        ("tiny_hit_time", {"observation": 1e-320}, ("F64", "subnormal")),
        ("tiny_clock", {"hit": False, "clock": 1e-320}, ("F64", "subnormal")),
    ]
    rows = TRACE["domain_and_boundary_rejections"] = []
    for name, change, fragment in cases:
        try:
            api(**(base | change))
        except (ValueError, TypeError, ArithmeticError) as error:
            rows.append({"name": name, "error_type": type(error).__name__, "error": str(error)})
            expected = (fragment,) if isinstance(fragment, str) else fragment
            require(any(part in str(error) for part in expected),
                    name + " rejected for an unrelated reason")
        else:
            raise AssertionError(name + " was accepted")
    return {"name": "domain_and_boundary_rejections", "count": len(rows), "rows": rows}


def safe_json(value):
    if isinstance(value, float) and not math.isfinite(value):
        return {"nonfinite": repr(value)}
    if isinstance(value, dict):
        return {key: safe_json(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [safe_json(item) for item in value]
    return value


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--reference", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    paths = {"source": args.source.resolve(), "reference": args.reference.resolve(),
             "verifier": Path(__file__).resolve()}
    report = {"schema": "hepta.fixed_clock_score_gate.v1", "status": "running",
              "python": platform.python_version(), "numpy": np.__version__,
              "python_optimization": sys.flags.optimize, "groups": [],
              "random_draws": 0, "sampler_calls": 0, "model_calls": 0, "training_steps": 0,
              "limits": {"integral_abs": INTEGRAL_LIMIT, "refinement_abs": REFINEMENT_LIMIT,
                         "fd_scaled": FD_LIMIT}, "source_before": {}, "source_after": {}}
    try:
        require(sys.flags.optimize == 0, "optimized Python is outside the gate profile")
        modules, report["source_before"] = load_sources(paths)
        api = modules["source"].fixed_clock_log_density_score
        for function, arguments in (
            (normalization_group, (api,)),
            (finite_difference_group, (api, modules["reference"])),
            (state_and_vjp_group, (api,)),
            (rejection_group, (api,)),
        ):
            report["groups"].append(function(*arguments))
        report["status"] = "passed"
    except Exception as error:
        report["status"] = "failed"
        report["error"] = {"type": type(error).__name__, "message": str(error)}
    finally:
        for name, path in paths.items():
            try:
                report["source_after"][name] = identity(path.read_bytes())
            except Exception as error:
                report["source_after"][name] = {"error": repr(error)}
        if report["source_before"] != report["source_after"]:
            report["status"] = "failed"
            report["source_changed_or_unreadable"] = True
        report["partial"] = TRACE
        args.output.write_text(json.dumps(safe_json(report), indent=2, allow_nan=False)+"\n")
    return 0 if report["status"] == "passed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
