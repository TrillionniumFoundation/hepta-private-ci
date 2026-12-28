"""Prespecified source-reconstruction qualification; preserves every grid/query."""

import argparse
import hashlib
import json
import math
import platform
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import mpmath as mp
import numpy as np
import scipy
from scipy.integrate import quad
from scipy.special import ndtr, erfc

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from research.hcsn_continuation_20261218.affine_renewal import state
from reset_source import source_density, source_mass_right, uniform_constants, weak_cosine

GRIDS = [16, 32, 64, 128]
PROTOCOL = {
    "name": "continuous_gaussian_reset_source_v1", "grids": GRIDS,
    "affine_parameters": [[0.45, 0.32, -0.05, 0.65, 0.4, 1.6],
                          [0.35, 0.5, 0.2, 0.5, 0.3, 1.2]],
    "affine_boundary_speed": 0.17,
    "affine_query_rule": "linspace(0,2.4,49) union xr+[-.01,-.001,0,.001,.01]",
    "nonaffine": {"L": 0.9, "r": 0.35, "xr": 0.3, "mu": -0.2,
                  "sigma": [0.35, 0.7], "boundary": ".15*t+.11*sin(2.3*t)",
                  "rate": ".4+.2*sin(1.7*s)+.1*s",
                  "query_rule": "linspace(-.6,1.8,17) union terminal_center+[-.01,-.001,0,.001,.01]"},
    "reference": "affine positive cohort closed form; nonaffine independent mpmath 60 digits",
    "acceptance": {"last_density_order_min": 1.75,
                   "nonaffine_uniform_bound_slack": 1e-9,
                   "weak_direction_fd_abs": 2e-8,
                   "cusp_formula_abs": 2e-10,
                   "old_reset_half_order_range": [0.35, 0.75]},
    "scope": "reconstruction with supplied exact flux/boundary nodes, not a feedback solver or speed trial",
}


def dump(path, value):
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False, allow_nan=False)+"\n")


def hashes():
    paths = [Path(__file__), Path(__file__).with_name("reset_source.py"),
             Path(__file__).with_name("THEORY_ZH.md"),
             ROOT / "research/hcsn_continuation_20261218/affine_renewal/state.py",
             ROOT / "research/hcsn_continuation_20261218/affine_renewal/operator.py",
             ROOT / "research/hcsn_moving_boundary_20261218/moving_boundary.py"]
    return {str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}


def flux(s, parameters):
    x0, xr, drift, sigma, refractory, _ = parameters
    s = np.asarray(s, dtype=float)
    result = np.zeros_like(s)
    for k in range(math.floor(float(s.max(initial=0))/refractory)+1):
        age = s-k*refractory
        live = age > 0
        x = x0+k*xr
        result[live] += x/(sigma*np.sqrt(2*np.pi*age[live]**3))*np.exp(-(x+drift*age[live])**2/(2*sigma*sigma*age[live]))
    return result


def orders(errors):
    return [math.log(a/b, 2) for a, b in zip(errors[:-1], errors[1:])]


def affine_case(index, params, out):
    x0, xr, a, sigma, refractory, horizon = params
    velocity, mu = PROTOCOL["affine_boundary_speed"], a+PROTOCOL["affine_boundary_speed"]
    y = np.unique(np.r_[np.linspace(0, 2.4, 49), xr+np.array([-.01, -.001, 0, .001, .01])])
    absolute_y, boundary = y+velocity*horizon, velocity*horizon
    reference = state.density(y, *params)
    mass_ref = state.masses(*params)
    initial = np.exp(-.5*((absolute_y-x0-mu*horizon)/(sigma*math.sqrt(horizon)))**2)/(sigma*math.sqrt(2*math.pi*horizon))
    rows, saved = [], {"positions_relative": y, "reference": reference}
    for n in GRIDS:
        absorption_time = np.linspace(0, horizon, n+1)
        reset_time = np.linspace(0, horizon-refractory, n+1)
        ja, jr = flux(absorption_time, params), flux(reset_time, params)
        ca, cr = velocity*absorption_time, velocity*(reset_time+refractory)+xr
        absorb, ae = source_density(absolute_y, absorption_time, ja, ca, sigma, mu)
        reset, re = source_density(absolute_y, reset_time, jr, cr, sigma, mu)
        observed = initial-absorb+reset
        am, _ = source_mass_right(boundary, absorption_time, ja, ca, sigma, mu)
        rm, _ = source_mass_right(boundary, reset_time, jr, cr, sigma, mu)
        active_mass = float(ndtr((x0+a*horizon)/(sigma*math.sqrt(horizon)))-am+rm)
        # Retain the original node-release negative control without half weights.
        h = horizon/n
        event_times = np.arange(1, round((horizon-refractory)/h))*h
        old = state._killed(y, x0, a, sigma, horizon)
        for s, rate in zip(event_times, flux(event_times, params)):
            old += h*rate*state._killed(y, xr, a, sigma, horizon-refractory-s)
        idx = int(np.argmin(abs(y-xr)))
        saved[f"density_{n}"] = observed
        saved[f"old_density_{n}"] = old
        rows.append({"n": n, "max_abs_density_error": float(max(abs(observed-reference))),
                     "reset_point_error": float(observed[idx]-reference[idx]),
                     "minimum_density": float(observed.min()),
                     "old_reset_point_error": float(old[idx]-reference[idx]),
                     "active_mass": active_mass,
                     "active_mass_error": active_mass-mass_ref["active_mass"],
                     "active_plus_exact_refractory_defect": active_mass+mass_ref["refractory_mass"]-1,
                     "quadrature_estimate": ae["quadrature_error_estimate_sum"]+re["quadrature_error_estimate_sum"]})
    density_orders = orders([r["max_abs_density_error"] for r in rows])
    old_orders = orders([abs(r["old_reset_point_error"]) for r in rows])
    np.savez_compressed(out/f"affine_{index}.npz", **saved)
    return {"type": "affine_full_density", "parameters": params, "rows": rows,
            "density_orders": density_orders, "old_reset_point_orders": old_orders,
            "passed": density_orders[-1] >= 1.75 and .35 <= old_orders[-1] <= .75}


def nonlinear_reference(positions, sigma):
    mp.mp.dps = 60
    l, r, xr, mu, sig = map(mp.mpf, (".9", ".35", ".3", "-.2", str(sigma)))
    def center(s):
        t = s+r
        return mp.mpf(".15")*t+mp.mpf(".11")*mp.sin(mp.mpf("2.3")*t)+xr
    def rate(s):
        return mp.mpf(".4")+mp.mpf(".2")*mp.sin(mp.mpf("1.7")*s)+mp.mpf(".1")*s
    result = []
    for y_float in positions:
        y = mp.mpf(str(float(y_float)))
        def f(u):
            if u == 0:
                return mp.mpf(0)
            age, s = u*u, l-u*u
            return 2*rate(s)/(sig*mp.sqrt(2*mp.pi))*mp.exp(-(y-center(s)-mu*age)**2/(2*sig*sig*age))
        scale = abs(y-center(l))/sig
        cuts = sorted(set([mp.mpf(0), mp.sqrt(l)]+[v*scale for v in (mp.mpf(".1"), mp.mpf(1), mp.mpf(10)) if 0 < v*scale < mp.sqrt(l)]))
        result.append(float(mp.quad(f, cuts)))
    return np.asarray(result)


def nonlinear_case(sigma, out):
    l, r, xr, mu = .9, .35, .3, -.2
    center = lambda s: .15*(s+r)+.11*np.sin(2.3*(s+r))+xr
    rate = lambda s: .4+.2*np.sin(1.7*s)+.1*s
    cdir = lambda s: np.sin(2.3*(s+r))
    y = np.unique(np.r_[np.linspace(-.6, 1.8, 17), center(l)+np.array([-.01, -.001, 0, .001, .01])])
    reference = nonlinear_reference(y, sigma)
    constants = uniform_constants(l, sigma, .15+.11*2.3, mu)
    b0, b1 = constants["density_rate_constant"], constants["density_center_constant"]
    rate_max, rate_second, center_second = .4+.2+.1*l, .2*1.7**2, .11*2.3**2
    frequency = .8
    def weak(s, derivative):
        age, phase = l-s, frequency*(center(s)+mu*(l-s))
        scale = math.exp(-.5*frequency**2*sigma**2*age)
        return (-rate(s)*frequency*cdir(s)*scale*math.sin(phase) if derivative
                else rate(s)*scale*math.cos(phase))
    weak_ref = [quad(lambda s: weak(s, k), 0, l, epsabs=1e-13, epsrel=1e-13)[0] for k in (0, 1)]
    rows, saved = [], {"positions": y, "reference": reference}
    for n in GRIDS:
        knots = np.linspace(0, l, n+1)
        j, c, dc = rate(knots), center(knots), cdir(knots)
        observed, qdiag = source_density(y, knots, j, c, sigma, mu)
        bound = (l/n)**2/8*(b0*rate_second+b1*rate_max*center_second)
        val = weak_cosine(knots, j, c, sigma, mu, frequency, center_direction=dc)
        fd_errors = []
        for eps in (1e-5, 5e-6):
            plus = weak_cosine(knots, j, c+eps*dc, sigma, mu, frequency)["value"]
            minus = weak_cosine(knots, j, c-eps*dc, sigma, mu, frequency)["value"]
            fd_errors.append(abs((plus-minus)/(2*eps)-val["directional_derivative"]))
        saved[f"density_{n}"] = observed
        rows.append({"n": n, "max_abs_density_error": float(max(abs(observed-reference))),
                     "proved_interpolation_bound": bound,
                     "minimum_density": float(observed.min()), "weak_value": val["value"],
                     "weak_derivative": val["directional_derivative"],
                     "weak_value_error": val["value"]-weak_ref[0],
                     "weak_derivative_error": val["directional_derivative"]-weak_ref[1],
                     "weak_fd_errors": fd_errors, **qdiag})
    dorders = orders([row["max_abs_density_error"] for row in rows])
    np.savez_compressed(out/f"nonlinear_{str(sigma).replace('.', '_')}.npz", **saved)
    return {"type": "nonaffine_supplied_source", "sigma": sigma, "constants": constants,
            "rows": rows, "density_orders": dorders,
            "weak_derivative_orders": orders([abs(row["weak_derivative_error"]) for row in rows]),
            "passed": dorders[-1] >= 1.75 and all(row["max_abs_density_error"] <= row["proved_interpolation_bound"]+1e-9
                and max(row["weak_fd_errors"]) <= 2e-8 for row in rows)}


def cusp_case():
    sigma, length = .5, 1.0
    widths = np.array([.01, .005, .001, .0005])
    positions = np.r_[0, widths, -widths]
    observed, diag = source_density(positions, [0, length], [1, 1], [0, 0], sigma)
    exact = math.sqrt(2*length/math.pi)/sigma*np.exp(-positions**2/(2*sigma*sigma*length))-abs(positions)/sigma**2*erfc(abs(positions)/(sigma*math.sqrt(2*length)))
    right, left = (observed[1:5]-observed[0])/widths, (observed[5:]-observed[0])/(-widths)
    return {"type": "reset_cusp_negative_control", "widths": widths.tolist(),
            "right_difference_quotients": right.tolist(), "left_difference_quotients": left.tolist(),
            "right_limit": -1/sigma**2, "left_limit": 1/sigma**2,
            "centered_differences": ((observed[1:5]-observed[5:])/(2*widths)).tolist(),
            "max_formula_error": float(max(abs(observed-exact))), **diag,
            "passed": bool(max(abs(observed-exact)) <= 2e-10 and right[-1] < -3.9 and left[-1] > 3.9)}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=False)
    before = hashes()
    dump(args.out/"protocol.json", PROTOCOL)
    dump(args.out/"sources_before.json", before)
    dump(args.out/"environment.json", {"started": datetime.now(timezone.utc).isoformat(),
         "head": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(),
         "python": sys.version, "platform": platform.platform(), "numpy": np.__version__,
         "scipy": scipy.__version__, "mpmath": mp.__version__})
    started, records = time.perf_counter(), []
    jobs = [(f"affine_{i}", lambda i=i, p=p: affine_case(i, p, args.out)) for i, p in enumerate(PROTOCOL["affine_parameters"])]
    jobs += [(f"nonlinear_{s}", lambda s=s: nonlinear_case(s, args.out)) for s in PROTOCOL["nonaffine"]["sigma"]]
    jobs += [("cusp", cusp_case)]
    for name, run in jobs:
        try:
            record = run()
        except Exception as exc:
            record = {"name": name, "passed": False, "error": repr(exc)}
        records.append(record)
        dump(args.out/(name+".json"), record)
        print(name, record["passed"], flush=True)
    after = hashes()
    dump(args.out/"sources_after.json", after)
    dump(args.out/"summary.json", {"passed": all(r["passed"] for r in records) and before == after,
         "records": records, "unchanged_sources": before == after,
         "wall_seconds": time.perf_counter()-started,
         "scope": PROTOCOL["scope"]})


if __name__ == "__main__":
    main()
