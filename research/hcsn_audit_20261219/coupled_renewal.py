"""Cold deterministic renewal / bounded feedback collocation reference.

J and boundary velocity are piecewise linear; boundary is their exact integral.
Only the new scalar history equation is solved. No frozen solver is modified.
Gaussian product integration uses age=u*u and fixed Gauss rules. Rule differences
are numerical diagnostics, not interval-certified quadrature error bounds.
"""

import math
from functools import lru_cache

import numpy as np
from scipy.optimize import root


def affine_flux(times, parameters):
    """Independent cold affine renewal finite sum, including fixed real delay."""
    t = np.asarray(times, dtype=float)
    x0, xr, sigma, delay = (parameters[k] for k in ("x0", "xr", "sigma", "delay"))
    relative = parameters["drift"] - parameters["target_speed"]
    result = np.zeros_like(t)
    for k in range(math.floor(float(t.max(initial=0)) / delay) + 1):
        age = t-k*delay
        active = age > 0
        x = x0+k*xr
        result[active] += (x / (sigma*np.sqrt(2*np.pi*age[active]**3))
                          * np.exp(-(x+relative*age[active])**2
                                   / (2*sigma*sigma*age[active])))
    return result


def boundary_at(times, knots, velocities, initial):
    """Exact time integral of linearly interpolated nodal velocities."""
    times = np.asarray(times, dtype=float)
    widths = np.diff(knots)
    nodes = np.r_[initial, initial+np.cumsum(widths*(velocities[:-1]+velocities[1:])/2)]
    index = np.clip(np.searchsorted(knots, times, side="right")-1, 0, len(widths)-1)
    offset = times-knots[index]
    return (nodes[index]+velocities[index]*offset
            + (velocities[index+1]-velocities[index])*offset**2/(2*widths[index]))


def controller(t, b, j, p):
    """Nonzero feedback with independently prescribed manufactured forcing."""
    exact_b = p["b0"]+p["target_speed"]*np.asarray(t)
    exact_j = affine_flux(t, p)
    forcing = (np.arctanh(p["target_speed"]/p["speed_limit"])
               - p["boundary_weight"]*np.tanh(exact_b/p["boundary_scale"])
               - p["flux_weight"]*exact_j/(1+exact_j))
    drive = (p["boundary_weight"]*np.tanh(b/p["boundary_scale"])
             + p["flux_weight"]*j/(1+j)+forcing)
    return p["speed_limit"]*np.tanh(drive)


@lru_cache(maxsize=8)
def _gauss(order):
    return np.polynomial.legendre.leggauss(order)


def _age_rule(t, cuts, order):
    nodes, weights = _gauss(order)
    lower, upper = np.sqrt(np.maximum(0.0, t-cuts[1:])), np.sqrt(t-cuts[:-1])
    u = ((upper+lower)[:, None]+(upper-lower)[:, None]*nodes)/2
    weight = (upper-lower)[:, None]*weights/2
    return u.ravel(), weight.ravel()


def history_rhs(t, knots, flux, velocities, p, order=24):
    """g0 + shared weak-singular K*J + delayed reset-g*J."""
    if t <= 0:
        return 0.0
    sigma, mu = p["sigma"], p["drift"]
    c = 1/(sigma*math.sqrt(2*math.pi))
    terminal = float(boundary_at(t, knots, velocities, p["b0"]))
    displacement = terminal-p["b0"]-mu*t
    distance = p["x0"]-displacement
    initial = distance/t*c/math.sqrt(t)*math.exp(-distance*distance/(2*sigma*sigma*t))
    cuts = np.unique(np.r_[0.0, knots[(knots > 0) & (knots < t)], t])
    u, weights = _age_rule(t, cuts, order)
    age, s = u*u, t-u*u
    displacement = terminal-boundary_at(s, knots, velocities, p["b0"])-mu*age
    absorption = (2*c*displacement/age
                  * np.exp(-displacement**2/(2*sigma*sigma*age))
                  * np.interp(s, knots, flux))
    result = initial+float(weights@absorption)
    limit = t-p["delay"]
    if limit > 0:
        shifted = knots-p["delay"]
        cuts = np.unique(np.r_[0.0, knots[(knots > 0) & (knots < limit)],
                                shifted[(shifted > 0) & (shifted < limit)], limit])
        u, weights = _age_rule(limit, cuts, order)
        age, s = u*u, limit-u*u
        displacement = terminal-boundary_at(s+p["delay"], knots, velocities, p["b0"])-mu*age
        distance = p["xr"]-displacement
        reset = (2*c*distance/age*np.exp(-distance**2/(2*sigma*sigma*age))
                 * np.interp(s, knots, flux))
        result += float(weights@reset)
    return result


def solve(p, intervals, order=24):
    """Node collocation, sequential implicit solve; no delayed-time rounding."""
    times = np.linspace(0, p["horizon"], intervals+1)
    j, w = np.zeros(intervals+1), np.zeros(intervals+1)
    w[0] = float(controller(0.0, p["b0"], 0.0, p))
    records = []
    for n in range(1, intervals+1):
        knots = times[:n+1]

        def residual(values):
            j[n], w[n] = values
            if j[n] <= -0.5:
                raise ArithmeticError("Implicit trial crossed the feedback denominator domain")
            b = float(boundary_at(times[n], knots, w[:n+1], p["b0"]))
            return np.array([j[n]-history_rhs(times[n], knots, j[:n+1], w[:n+1], p, order),
                             w[n]-controller(times[n], b, j[n], p)])

        answer = root(residual, [j[n-1], w[n-1]], method="hybr", options={"xtol": 1e-11})
        defect = residual(answer.x)
        checked = (np.isfinite(answer.x).all() and np.max(abs(defect)) <= 2e-11
                   and j[n] >= -1e-12 and abs(w[n]) <= p["speed_limit"]+1e-12)
        records.append({"n": n, "solver_success_flag": bool(answer.success),
                        "iterations_function_calls": answer.nfev,
                        "node_residual": defect.tolist(), "verified": bool(checked)})
        if not checked:
            raise ArithmeticError("Collocation node left the frozen numerical domain")
    return times, j, w, records


def kernel_constants(distance, sigma, relative_speed_bound):
    """Existing explicit real-analysis G_x and distance-derivative C_x bounds."""
    x, m = distance, relative_speed_bound
    c = 1/(sigma*math.sqrt(2*math.pi))
    a = x*x/(2*sigma*sigma)
    hp = lambda q: (q/(math.e*a))**q
    factor = math.exp(m*x/(sigma*sigma))*c
    g = factor*(x*hp(1.5)+m*hp(0.5))
    derivative = factor*((1+2*m*x/(sigma*sigma))*hp(1.5)
                         + x*x/(sigma*sigma)*hp(2.5)
                         + m*m/(sigma*sigma)*hp(0.5))
    return g, derivative


def stability_constants(p, rate_bound, absolute_rate_mass, weight, rate_lower=-0.01):
    """Two residual inequalities, with exactly stated candidate-domain bounds."""
    sigma, speed = p["sigma"], p["speed_limit"]+abs(p["drift"])
    c = 1/(sigma*math.sqrt(2*math.pi))
    gr, cr = kernel_constants(p["xr"], sigma, speed)
    _, c0 = kernel_constants(p["x0"], sigma, speed)
    a = speed*c*math.sqrt(math.pi/weight)+gr*math.exp(-weight*p["delay"])/weight
    b = ((c0+cr*absolute_rate_mass)/weight
         + 2*c*rate_bound*math.sqrt(math.pi/weight))
    lb = p["speed_limit"]*abs(p["boundary_weight"])/p["boundary_scale"]
    lj = p["speed_limit"]*abs(p["flux_weight"])/(1+rate_lower)**2
    scaling = math.sqrt(b/lj) if lj else max(1.0, 2*b)
    q = max(a+b/scaling, lb/weight+scaling*lj)
    denominator = 1-lb/weight-lj*b/(1-a) if a < 1 else None
    return {"weight": weight, "rate_bound": rate_bound, "absolute_rate_mass": absolute_rate_mass,
            "candidate_rate_lower": rate_lower, "A": a, "B": b, "L_b": lb, "L_J": lj,
            "block_scaling": scaling, "block_contraction": q,
            "residual_denominator": denominator,
            "sufficient_mesh_width": -math.log(q)/weight if 0 < q < 1 else 0.0,
            "log_unweighted_factor": weight*p["horizon"]}
