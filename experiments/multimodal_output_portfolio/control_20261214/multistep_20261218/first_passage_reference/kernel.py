"""One finite-budget first-passage action; fixed-law continuation derivatives only."""
import math
from dataclasses import dataclass, fields
from numbers import Real

import numpy as np
from scipy.integrate import quad
from scipy.special import log_ndtr


def scalar(value, name):
    if isinstance(value, (bool, np.bool_)) or not isinstance(value, Real):
        raise ValueError(f"{name}: finite real scalar required")
    if not math.isfinite(value) or abs(value) > 1e6:
        raise ValueError(f"{name}: outside finite scalar envelope")


@dataclass(frozen=True)
class Params:
    x: float = 0
    b: float = 1
    r: float = -0.25
    mu: float = 1
    sigma: float = 1
    t: float = 0.5
    H: float = 3.5
    B: float = 2
    c_B: float = 0.75
    k_B: float = 0.25
    e_B: float = 1
    c_U: float = 0.5
    k_U: float = 0.2
    rho: float = 1
    delta: float = 0

    def __post_init__(self):
        for field in fields(self):
            scalar(getattr(self, field.name), field.name)
        if not self.x < self.b or not self.r < self.b:
            raise ValueError("strictly interior initial and reset states required")
        if self.sigma < 1e-6 or self.c_B < 1e-6:
            raise ValueError("positive diffusion and physical work rate >=1e-6 required")
        if min(self.t, self.k_B, self.e_B, self.c_U, self.k_U, self.rho, self.delta) < 0:
            raise ValueError("time, costs, discount and risk must be nonnegative")
        if self.H < self.t or self.B < self.e_B + self.k_B:
            raise ValueError("deadline or reserved physical budget infeasible")
        if 0 < self.rho < 1e-12:
            raise ValueError("positive risk below registered numerical envelope")

    @property
    def T(self):
        return min(self.H - self.t, (self.B - (self.e_B + self.k_B)) / self.c_B)


@dataclass(frozen=True)
class Value:
    bias: float = 0
    time_rate: float = 0
    budget_rate: float = 0
    state_tanh: float = 0
    state_scale: float = 1

    def __post_init__(self):
        for field in fields(self):
            scalar(getattr(self, field.name), field.name)
        if self.state_scale < 1e-6:
            raise ValueError("state_scale must be >=1e-6")

    def at(self, time, state, budget):
        return self.bias + self.time_rate * time + self.budget_rate * budget + self.state_tanh * math.tanh(state / self.state_scale)

    def bounds(self, times, budgets, state=None):
        ts = [self.time_rate * t for t in times]
        bs = [self.budget_rate * b for b in budgets]
        ss = [-abs(self.state_tanh), abs(self.state_tanh)] if state is None else [self.state_tanh * math.tanh(state / self.state_scale)]
        return self.bias + min(ts) + min(bs) + min(ss), self.bias + max(ts) + max(bs) + max(ss)


def probabilities(p):
    """Analytic physical masses; no clipping or conditioning on hit."""
    if p.T == 0:
        return 0.0, 1.0
    a, sd = p.b - p.x, p.sigma * math.sqrt(p.T)
    z1, z2 = (p.mu * p.T - a) / sd, (-p.mu * p.T - a) / sd
    reflected = 2 * p.mu * a / p.sigma**2 + float(log_ndtr(z2))
    first = float(log_ndtr(-z1))
    if reflected >= first:
        raise ArithmeticError("survival subtraction outside floating-point domain")
    hit = math.exp(float(np.logaddexp(log_ndtr(z1), reflected)))
    survival = math.exp(first) * -math.expm1(reflected - first)
    if not 0 < hit < 1 or not 0 < survival < 1:
        raise ArithmeticError("unresolved physical branch mass")
    return hit, survival


def evaluate(p, hit_value, timeout_value):
    """Return raw masses, atomic CE, and fixed-law bias derivatives with error estimates."""
    if type(p) is not Params or type(hit_value) is not Value or type(timeout_value) is not Value:
        raise ValueError("only the registered Params and bounded Value family are supported")
    T, a = p.T, p.b - p.x
    budgets = {"hit_at_zero": p.B - p.k_B, "hit_at_cap": math.fsum((p.B, -p.c_B * T, -p.k_B)), "timeout": math.fsum((p.B, -p.c_B * T)), "emit_reserve": p.e_B}
    if budgets["hit_at_cap"] < p.e_B or budgets["timeout"] < p.e_B + p.k_B:
        raise ValueError("floating-point budget endpoint violates the reserved physical support")
    if T == 0:
        q = timeout_value.at(p.t, p.x, p.B)
        scalar(q, "zero-cap payoff")
        return {"T": 0.0, "ce": q, "hit_mass": 0.0, "timeout_mass": 1.0, "mass": 1.0, "ce_error_estimate": 0.0, "hit_bias_gradient": 0.0, "timeout_bias_gradient": 1.0, "tilted_hit": 0.0, "tilted_timeout": 1.0, "budgets": budgets, "integrals": [], "quad_evaluations": 0, "moment_method": "deterministic_timeout"}
    sd = p.sigma * math.sqrt(T)
    if T < 1e-6 or not 0.025 <= a / sd <= 6 or abs(p.mu) * math.sqrt(T) / p.sigma > 6 or p.delta * T > 40:
        raise ValueError("outside registered time/diffusion/discount envelope")
    F, S = probabilities(p)
    if min(F, S) < 1e-12:
        raise ValueError("branch probability below registered numerical envelope")
    dh = math.exp(-p.delta * T)
    hl, hu = hit_value.bounds((p.t, p.t + T), (budgets["hit_at_cap"], budgets["hit_at_zero"]), p.r)
    nl, nu = timeout_value.bounds((p.t + T,), (budgets["timeout"],))
    corners = [hl, hu, dh * hl, dh * hu]
    lower = min(min(corners) - p.c_U * T - p.k_U, dh * nl - p.c_U * T)
    upper = max(max(corners) - p.k_U, dh * nu - p.c_U * T)
    scalar(lower, "payoff lower bound")
    scalar(upper, "payoff upper bound")
    span, center = upper - lower, (upper + lower) / 2
    if p.rho * span > 32:
        raise ValueError("risk times payoff range exceeds registered envelope")
    zmax, mean = (a - p.mu * T) / sd, p.x + p.mu * T
    integrals = []

    def hit_density(u):
        if u <= 0:
            return 0.0
        exponent = math.log(a / p.sigma) - 0.5 * math.log(2 * math.pi) - 1.5 * math.log(u) - (a - p.mu * u)**2 / (2 * p.sigma**2 * u)
        return math.exp(exponent)

    def killed_z(z):
        return math.exp(-z * z / 2) / math.sqrt(2 * math.pi) * -math.expm1(-2 * a / sd * (zmax - z))

    def qh(u):
        return -p.c_U * u - p.k_U + math.exp(-p.delta * u) * hit_value.at(p.t + u, p.r, math.fsum((p.B, -p.c_B * u, -p.k_B)))

    def qn(z):
        return -p.c_U * T + dh * timeout_value.at(p.t + T, mean + sd * z, budgets["timeout"])

    def integrate(label, branch, func, scale=1.0):
        density, lo, hi, probability = (hit_density, 0, T, F) if branch == "hit" else (killed_z, -np.inf, zmax, S)
        result = quad(lambda s: density(s) * func(s), lo, hi, epsabs=1e-13 * probability * scale, epsrel=2e-11, limit=200, full_output=1)
        if len(result) != 3 or not all(math.isfinite(x) for x in result[:2]):
            raise ArithmeticError(f"quadrature did not resolve {label}")
        value, error, info = result
        integrals.append({"name": label, "value": value, "error_estimate": error, "evaluations": info["neval"]})
        return value, error

    h, eh = integrate("physical_hit", "hit", lambda u: 1)
    s, es = integrate("physical_timeout", "timeout", lambda z: 1)
    if abs(h - F) > 3e-9 * F or abs(s - S) > 3e-9 * S or eh > 3e-9 * F or es > 3e-9 * S or abs(h + s - 1) > 3e-10:
        raise ArithmeticError("raw physical mass gate failed; no renormalization permitted")
    if p.rho == 0:
        hv, he = integrate("hit_expectation", "hit", qh, max(abs(lower), abs(upper), 1))
        nv, ne = integrate("timeout_expectation", "timeout", qn, max(abs(lower), abs(upper), 1))
        ce, error, wh, wn, moment, method = hv + nv, he + ne, h, s, 1.0, "physical_expectation"
        weight_h, weight_n = lambda u: 1.0, lambda z: 1.0
    else:
        weight_h = lambda u: math.exp(-p.rho * (qh(u) - center))
        weight_n = lambda z: math.exp(-p.rho * (qn(z) - center))
        scale = math.exp(-p.rho * span / 2)
        wh, ewh = integrate("weighted_hit", "hit", weight_h, scale)
        wn, ewn = integrate("weighted_timeout", "timeout", weight_n, scale)
        moment, em, method = wh + wn, ewh + ewn, "centered_exponential"
        if p.rho * span <= 0.125:
            ch, ech = integrate("expm1_hit", "hit", lambda u: math.expm1(-p.rho * (qh(u) - center)), p.rho * span)
            cn, ecn = integrate("expm1_timeout", "timeout", lambda z: math.expm1(-p.rho * (qn(z) - center)), p.rho * span)
            correction, em, method = ch + cn, ech + ecn, "analytic_one_plus_expm1"
            moment = 1 + correction
            log_moment = math.log1p(correction)
        else:
            log_moment = math.log(moment)
        if moment <= em or moment <= 0:
            raise ArithmeticError("unresolved exponential moment")
        ce, error = center - log_moment / p.rho, em / (p.rho * (moment - em))
    if not math.isfinite(ce) or error > 3e-8:
        raise ArithmeticError("CE error gate failed")
    gh = wh if p.delta == 0 else integrate("discounted_hit_weight", "hit", lambda u: weight_h(u) * math.exp(-p.delta * u))[0]
    gn = wn * dh
    return {"T": T, "ce": ce, "hit_mass": h, "timeout_mass": s, "mass": h + s, "analytic_hit": F, "analytic_timeout": S, "ce_error_estimate": error, "hit_bias_gradient": gh / moment, "timeout_bias_gradient": gn / moment, "tilted_hit": wh / moment, "tilted_timeout": wn / moment, "budgets": budgets, "payoff_bounds": [lower, upper], "integrals": integrals, "quad_evaluations": sum(i["evaluations"] for i in integrals), "moment_method": method}
