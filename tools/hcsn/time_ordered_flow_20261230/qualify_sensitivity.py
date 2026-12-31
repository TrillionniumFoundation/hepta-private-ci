"""Independent fixed-N derivative qualification; no model training."""
import argparse
from dataclasses import replace
from fractions import Fraction as F
import hashlib
import json
from pathlib import Path
import platform
import time

import mpmath as mp
import numpy as np
import scipy
from scipy.integrate import solve_ivp
from scipy.linalg import expm

from .flow import _difference, _norm, _product
from .sensitivity import budget, evaluate, prepare

HERE = Path(__file__).resolve().parent
P = json.loads((HERE/"SENSITIVITY_PROTOCOL.json").read_text())


def matrix(off_diagonal):
    rows = [[F(float(x)) for x in row] for row in off_diagonal]
    for i, row in enumerate(rows):
        row[i] = -sum((x for j, x in enumerate(row) if i != j), F())
    return tuple(tuple(row) for row in rows)


def augmented_ode(d, prior, tangent):
    size, tmax = len(prior), float(d.duration)
    a, b, ra, rb = (np.array(x, float) for x in (d.left, d.right, d.dleft, d.dright))
    def rhs(t, value):
        q, r = a+(b-a)*(t/tmax), ra+(rb-ra)*(t/tmax)
        p, s = value[:size], value[size:]
        return np.concatenate((p @ q, s @ q+p @ r))
    result = solve_ivp(rhs, (0., tmax), np.array(prior+tangent, float), method="DOP853",
                       rtol=P["ode_rtol"], atol=P["ode_atol"])
    if not result.success:
        raise ArithmeticError(result.message)
    return result.y[:size, -1], result.y[size:, -1], result.nfev


def fixed_state(d, prior, tangent, theta):
    p = np.array(prior, float)+float(theta)*np.array(tangent, float)
    h = d.duration/d.steps
    for k in range(d.steps):
        w = F(2*k+1, 2*d.steps)
        q = [[float(h*((1-w)*(a+theta*ra)+w*(b+theta*rb)))
              for a, b, ra, rb in zip(ar, br, rar, rbr)]
             for ar, br, rar, rbr in zip(d.left, d.right, d.dleft, d.dright)]
        p = p @ expm(q)
    return p


def high(value):
    return mp.mpf(value.numerator)/value.denominator


def high_two_state(d, prior, tangent):
    a0, a1 = high(d.left[0][1]), high(d.right[0][1])
    k0, k1 = a0+high(d.left[1][0]), a1+high(d.right[1][0])
    da0, da1 = high(d.dleft[0][1]), high(d.dright[0][1])
    dk0, dk1 = da0+high(d.dleft[1][0]), da1+high(d.dright[1][0])
    t, p0, s0 = high(d.duration), high(prior[1]), high(tangent[1])
    total, dtotal = (k0+k1)*t/2, (dk0+dk1)*t/2
    a = lambda u: a0+(a1-a0)*u/t
    da = lambda u: da0+(da1-da0)*u/t
    tail = lambda u: k0*(t-u)+(k1-k0)*(t*t-u*u)/(2*t)
    dtail = lambda u: dk0*(t-u)+(dk1-dk0)*(t*t-u*u)/(2*t)
    p1 = p0*mp.exp(-total)+mp.quad(lambda u: a(u)*mp.exp(-tail(u)), [0, t])
    s1 = (s0-p0*dtotal)*mp.exp(-total)+mp.quad(
        lambda u: (da(u)-a(u)*dtail(u))*mp.exp(-tail(u)), [0, t])
    return [1-p1, p1], [-s1, s1]


def pack(info):
    return {k: {"numerator": str(v.numerator), "denominator": str(v.denominator)}
            if type(v) is F else v for k, v in info.items()}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        parser.error("output exists; choose a new result path")
    started, cpu = time.perf_counter(), time.process_time()
    sources = {n: (HERE/n).read_bytes() for n in
               ("flow.py", "sensitivity.py", "qualify_sensitivity.py", "SENSITIVITY_PROTOCOL.json")}
    checks, failures, records, rejections = [], [], [], []
    def check(name, condition, detail=None):
        row = {"name": name, "passed": bool(condition), "detail": detail}
        checks.append(row)
        if not condition:
            failures.append(row)
    current_case = None
    try:
        check("frozen_flow_identity", hashlib.sha256(sources["flow.py"]).hexdigest() == P["flow_sha256"])
        horizon, delta = F(*P["duration"]), F(*P["finite_difference_step"])
        allowance = P["diagnostic_absolute_allowance"]
        specs = []
        for size in P["dimensions"]:
            rng = np.random.default_rng(P["seed"]+size)
            q = [matrix(rng.integers(1, 9, (size, size))/8) for _ in range(2)]
            r = [matrix(rng.integers(-4, 5, (size, size))/16) for _ in range(2)]
            prior, tangent = (F(1, size),)*size, (F(1, 8), F(-1, 8))+(F(),)*(size-2)
            specs.extend((f"random_d{size}_N{n}", prepare(*q, *r, horizon, n), prior, tangent)
                         for n in P["fixed_steps"])
        a, b, zero = matrix([[0, 1], [2, 0]]), matrix([[0, .5], [-.25, 0]]), matrix([[0, 0], [0, 0]])
        triple = tuple(tuple(3*x for x in row) for row in a)
        prior, tangent = (F(1, 2),)*2, (F(),)*2
        specs += [("counter_varying_Q", prepare(a, triple, b, b, horizon, 1), prior, tangent),
                  ("counter_varying_R", prepare(a, a, zero, b, horizon, 1), prior, tangent),
                  ("constant_exact", prepare(a, a, b, b, horizon, 4), prior, tangent),
                  ("zero_direction", prepare(a, triple, zero, zero, horizon, 4), prior, tangent)]
        for name, direction, prior, tangent in specs:
            current_case = name
            clock = time.perf_counter()
            actual = evaluate(direction, prior, tangent)
            elapsed = time.perf_counter()-clock
            info = actual["budget"]
            clock = time.perf_counter()
            ref_p, ref_s, nfev = augmented_ode(direction, prior, tangent)
            ode_seconds = time.perf_counter()-clock
            p_error = float(np.linalg.norm(actual["state"]-ref_p, 1))
            s_error = float(np.linalg.norm(actual["tangent"]-ref_s, 1))
            check("state_time_budget_plus_numeric_allowance", p_error <= float(info["state_l1_bound"])+allowance, name)
            check("tangent_time_budget_plus_numeric_allowance", s_error <= float(info["tangent_l1_bound"])+allowance, name)
            check("state_mass", abs(actual["state_mass_residual"]) <= P["mass_absolute_tolerance"], name)
            check("tangent_mass_zero", abs(actual["tangent_mass_residual"]) <= P["mass_absolute_tolerance"], name)
            clock = time.perf_counter()
            fd = (fixed_state(direction, prior, tangent, delta)-fixed_state(direction, prior, tangent, -delta))/(2*float(delta))
            fd_seconds = time.perf_counter()-clock
            fd_error = float(np.linalg.norm(fd-actual["tangent"], 1))
            check("fixed_N_finite_difference", fd_error <= P["finite_difference_absolute_tolerance"], name)
            radius = info["symmetric_parameter_radius"]
            check("finite_difference_stays_feasible", radius is None or delta < radius, name)
            row = {"name": name, "dimension": len(prior), "steps": direction.steps,
                "initial": list(map(str, prior)), "initial_tangent": list(map(str, tangent)),
                "Q0": [list(map(str, x)) for x in direction.left], "Q1": [list(map(str, x)) for x in direction.right],
                "R0": [list(map(str, x)) for x in direction.dleft], "R1": [list(map(str, x)) for x in direction.dright],
                "state": actual["state"].tolist(), "tangent": actual["tangent"].tolist(),
                "ODE_state": ref_p.tolist(), "ODE_tangent": ref_s.tolist(), "ODE_evaluations": nfev,
                "state_l1_error": p_error, "tangent_l1_error": s_error, "finite_difference_l1_error": fd_error,
                "raw_tangent_error_within_time_budget": s_error <= float(info["tangent_l1_bound"]),
                "error_budget_exact": pack(info), "numeric_allowance_separate": allowance,
                "state_mass_residual": actual["state_mass_residual"], "tangent_mass_residual": actual["tangent_mass_residual"],
                "frechet_calls": direction.steps, "finite_difference_expm_calls": 2*direction.steps,
                "frechet_seconds": elapsed, "ODE_seconds": ode_seconds, "finite_difference_seconds": fd_seconds}
            if len(prior) == 2:
                clock = time.perf_counter()
                with mp.workdps(P["two_state_digits"]):
                    hp, hs = high_two_state(direction, prior, tangent)
                    ep = sum(abs(mp.mpf(float(x))-y) for x, y in zip(actual["state"], hp))
                    es = sum(abs(mp.mpf(float(x))-y) for x, y in zip(actual["tangent"], hs))
                    check("high_precision_state", ep <= high(info["state_l1_bound"])+allowance, name)
                    check("high_precision_tangent", es <= high(info["tangent_l1_bound"])+allowance, name)
                    row["high_precision"] = {"state": list(map(str, hp)), "tangent": list(map(str, hs)),
                                             "state_error": str(ep), "tangent_error": str(es)}
                row["high_precision_seconds"] = time.perf_counter()-clock
            if name.startswith("counter_"):
                comm_q = _norm(_difference(_product(direction.left, direction.right), _product(direction.right, direction.left)))
                comm_r = _norm(_difference(_product(direction.left, direction.dright), _product(direction.dright, direction.left)))
                check("forward_zero_is_not_a_gradient_bound", comm_q == 0 and comm_r > 0
                      and p_error <= allowance and s_error > P["counterexample_tangent_error_minimum"], name)
                row["counterexample"] = {"Q_commutator_norm": str(comm_q), "Q_R_commutator_norm": str(comm_r)}
            records.append(row)
        d = prepare(a, a, b, b, horizon, 1)
        ambient = budget(prepare(zero, zero, b, b, horizon, 1), (F(1, 2),)*2, (F(),)*2)
        initial_boundary = budget(d, (F(), F(1)), (F(1, 8), F(-1, 8)))
        check("mixed_sign_zero_rates_are_only_ambient", ambient["symmetric_parameter_radius"] == 0
              and ambient["direction_status"].startswith("ambient"))
        check("initial_boundary_limits_two_sided_family", initial_boundary["symmetric_parameter_radius"] == 0)
        broken = ((F(), F(1)), (F(1), F(-1)))
        negative = matrix([[0, -.5], [.5, 0]])
        huge = tuple(tuple(F() for _ in range(17)) for _ in range(17))
        bad = [lambda: prepare(broken, a, b, b, horizon, 1),
            lambda: prepare(negative, a, b, b, horizon, 1), lambda: prepare(a, a, broken, b, horizon, 1),
            lambda: prepare(a, a, b[:1], b, horizon, 1), lambda: prepare(huge, huge, huge, huge, horizon, 1),
            lambda: prepare(a, a, b, b, F(), 1), lambda: prepare(a, a, b, b, float("nan"), 1),
            lambda: prepare(a, a, b, b, horizon, True), lambda: prepare(a, a, b, b, horizon, 0),
            lambda: prepare(a, a, b, b, horizon, 129), lambda: prepare(a, a, b, b, F(1, 1 << 129), 1),
            lambda: prepare(a, a, b, b, F(1000), 1),
            lambda: budget(d, (F(1), F(1)), (F(),)*2),
            lambda: budget(d, (F(-1, 8), F(9, 8)), (F(),)*2),
            lambda: budget(d, (F(1, 2),)*2, (F(1, 8),)*2),
            lambda: budget(d, (.1, .9), (F(),)*2), lambda: evaluate(replace(d, steps=0), (F(1, 2),)*2, (F(),)*2)]
        for index, callback in enumerate(bad):
            try:
                callback()
            except ValueError as exc:
                rejections.append({"case": index, "reason": str(exc)})
                check("reject_invalid", True, index)
            else:
                check("reject_invalid", False, index)
    except Exception as exc:
        check("qualification_exception", False, {"case": current_case, "type": type(exc).__name__, "message": str(exc)})
    check("sources_unchanged", all((HERE/n).read_bytes() == v for n, v in sources.items()))
    result = {"schema": "hepta.hcsn.fixed-grid-sensitivity-result.v1", "protocol": P,
        "checks": len(checks), "check_records": checks, "failures": failures, "all_passed": not failures,
        "cases": records, "rejections": rejections,
        "source_sha256": {n: hashlib.sha256(v).hexdigest() for n, v in sources.items()},
        "environment": {"python": platform.python_version(), "numpy": np.__version__,
            "scipy": scipy.__version__, "mpmath": mp.__version__, "platform": platform.platform()},
        "elapsed_seconds": time.perf_counter()-started, "cpu_seconds": time.process_time()-cpu,
        "scope": P["scope"]}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x") as handle:
        json.dump(result, handle, indent=2, allow_nan=False)
        handle.write("\n")
    print(json.dumps({"checks": len(checks), "failures": failures, "elapsed_seconds": result["elapsed_seconds"]}))
    return int(bool(failures))


if __name__ == "__main__":
    raise SystemExit(main())
