"""Analytic full-law and moving-cap derivatives of one first-passage CE."""
import math
import sys
from dataclasses import fields
from pathlib import Path

import numpy as np
from scipy.integrate import quad_vec

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from first_passage_reference.kernel import Params, Value, evaluate


PARAMETERS = tuple(f"p.{f.name}" for f in fields(Params)) + tuple(
    f"{side}.{f.name}" for side in ("hit", "timeout") for f in fields(Value)
)
DIM = len(PARAMETERS) + 1
UNIT = np.eye(DIM)
AXIS = {name: UNIT[i] for i, name in enumerate(PARAMETERS)}


def remainder_ratios(h, a):
    """Return (h*exp(h)-expm1(h))/h^2 and L(a), L'(a).

    L(a)=(log1p(a)-a/(1+a))/a^2; analytic values are used at zero.
    Fixed series stabilize arithmetic; their finite tails are documented.
    """
    if abs(h) <= 0.125:
        term, terms = 0.5, [0.5]
        for n in range(2, 25):
            term *= h * n / ((n + 1) * (n - 1))
            terms.append(term)
        br = math.fsum(terms)
    else:
        br = (h * math.exp(h) - math.expm1(h)) / (h * h)
    if abs(a) <= 0.125:
        terms, derivatives = [], []
        for n in range(2, 27):
            coefficient = (-1.0 if n % 2 else 1.0) * (n - 1) / n
            terms.append(coefficient * a ** (n - 2))
            if n > 2:
                derivatives.append(coefficient * (n - 2) * a ** (n - 3))
        lr, dlr = math.fsum(terms), math.fsum(derivatives)
    else:
        lr = (math.log1p(a) - a / (1 + a)) / (a * a)
        dlr = (1 / (1 + a) ** 2 - 2 * lr) / a
    return br, lr, dlr


def value_partials(value, side, time, state, budget, dt, dx, db):
    z = state / value.state_scale
    tangent = math.tanh(z)
    sech2 = 1 - tangent * tangent
    result = value.at(time, state, budget)
    derivative = value.time_rate * dt + value.budget_rate * db
    derivative = derivative + value.state_tanh * sech2 / value.state_scale * dx
    derivative = derivative + AXIS[f"{side}.bias"]
    derivative = derivative + time * AXIS[f"{side}.time_rate"]
    derivative = derivative + budget * AXIS[f"{side}.budget_rate"]
    derivative = derivative + tangent * AXIS[f"{side}.state_tanh"]
    derivative = derivative - value.state_tanh * sech2 * state / value.state_scale**2 * AXIS[f"{side}.state_scale"]
    return result, derivative


def full_gradient(p, hit_value, timeout_value):
    """Return 25 total derivatives on a strict active-cap branch.

    The last internal tangent is a formal cap extension used only to expose
    the cap chain rule. It is not an additional admissible physical action.
    Existing reference validation is retained; zero cap and a cap tie are
    explicitly outside the classical-gradient API.
    """
    reference = evaluate(p, hit_value, timeout_value)
    T = p.T
    deadline = p.H - p.t
    budget_cap = (p.B - (p.e_B + p.k_B)) / p.c_B
    if T == 0 or deadline == budget_cap:
        raise ValueError("positive cap and one strict active branch required")
    if T < 1e-4 or (0 < p.rho < 1e-8) or p.rho > 4:
        raise ValueError("outside registered derivative time/risk envelope")
    if max(abs(getattr(p, f.name)) for f in fields(p)) > 100:
        raise ValueError("parameter magnitude exceeds derivative envelope")
    for value in (hit_value, timeout_value):
        if max(abs(getattr(value, f.name)) for f in fields(value)) > 10 or value.state_scale < 1e-3:
            raise ValueError("continuation outside derivative envelope")
    lower, upper = reference["payoff_bounds"]
    center = (lower + upper) / 2
    a = p.b - p.x
    sd = p.sigma * math.sqrt(T)
    A, D = a / sd, p.mu * T / sd
    e = lambda name: AXIS[f"p.{name}"]
    da = e("b") - e("x")
    active = "deadline" if deadline < budget_cap else "budget"
    dT = e("H") - e("t") if active == "deadline" else (e("B") - e("e_B") - e("k_B") - T * e("c_B")) / p.c_B
    cap_chain = dT.copy()
    dT = dT + UNIT[-1]
    dsd = sd * (e("sigma") / p.sigma + 0.5 * dT / T)
    dA = da / sd - A * dsd / sd
    dD = T / sd * e("mu") + D * (0.5 * dT / T - e("sigma") / p.sigma)

    def pack(density, score, q, dq):
        offset = q - center
        h = -p.rho * offset
        correction = -offset if p.rho == 0 else math.expm1(h) / p.rho
        br = remainder_ratios(h, 0.0)[0]
        return density * np.concatenate((
            [1.0], score, [correction, offset * offset * br],
            math.exp(h) * dq, -correction * score,
        ))

    def hit(v):
        if v <= 0:
            return np.zeros(3 + 3 * DIM)
        u, du = T * v, v * dT
        residual = a - p.mu * u
        log_density = math.log(a / p.sigma) - 0.5 * math.log(2 * math.pi * T) - 1.5 * math.log(v) - residual * residual / (2 * p.sigma**2 * u)
        if log_density < -745:
            return np.zeros(3 + 3 * DIM)
        score = (1 / a - residual / (p.sigma**2 * u)) * da
        score = score + residual / p.sigma**2 * e("mu")
        score = score + (-1 / p.sigma + residual * residual / (p.sigma**3 * u)) * e("sigma")
        score = score + (-0.5 + a * a / (2 * p.sigma**2 * u) - p.mu**2 * u / (2 * p.sigma**2)) * dT / T
        post_budget = math.fsum((p.B, -p.c_B * u, -p.k_B))
        db = e("B") - u * e("c_B") - p.c_B * du - e("k_B")
        value, dv = value_partials(hit_value, "hit", p.t + u, p.r, post_budget, e("t") + du, e("r"), db)
        discount = math.exp(-p.delta * u)
        q = -p.c_U * u - p.k_U + discount * value
        dq = -u * e("c_U") - p.c_U * du - e("k_U") + discount * (dv - value * (u * e("delta") + p.delta * du))
        return pack(math.exp(log_density), score, q, dq)

    def timeout(w):
        if w <= 0:
            return np.zeros(3 + 3 * DIM)
        z, exponent = A - D - w, 2 * A * w
        if z * z / 2 > 745:
            return np.zeros(3 + 3 * DIM)
        factor = -math.expm1(-exponent)
        density = math.exp(-z * z / 2) / math.sqrt(2 * math.pi) * factor
        score = -z * (dA - dD) + (2 * w * math.exp(-exponent) / factor) * dA
        state, dx = p.b - sd * w, e("b") - w * dsd
        post_budget = math.fsum((p.B, -p.c_B * T))
        db = e("B") - T * e("c_B") - p.c_B * dT
        value, dv = value_partials(timeout_value, "timeout", p.t + T, state, post_budget, e("t") + dT, dx, db)
        discount = math.exp(-p.delta * T)
        q = -p.c_U * T + discount * value
        dq = -T * e("c_U") - p.c_U * dT + discount * (dv - value * (T * e("delta") + p.delta * dT))
        return pack(density, score, q, dq)

    values, errors, evaluations = [], [], []
    for fun, lo, hi in ((hit, 0, 1), (timeout, 0, np.inf)):
        result, error, info = quad_vec(fun, lo, hi, epsabs=5e-12, epsrel=2e-11, limit=300, norm="max", full_output=True)
        if not info.success or not np.isfinite(result).all() or not math.isfinite(error):
            raise ArithmeticError("full-gradient quadrature unresolved")
        values.append(result)
        errors.append(float(error))
        evaluations.append(int(info.neval))
    total, error = values[0] + values[1], math.fsum(errors)
    mass, mass_gradient = total[0], total[1:1 + DIM]
    correction, risk_integral = total[1 + DIM:3 + DIM]
    path_num = total[3 + DIM:3 + 2 * DIM]
    law_num = total[3 + 2 * DIM:]
    moment = 1 + p.rho * correction
    if moment <= p.rho * error or moment <= 0:
        raise ArithmeticError("unresolved centered exponential moment")
    ce = float(center - correction if p.rho == 0 else center - math.log1p(p.rho * correction) / p.rho)
    path, law = path_num / moment, law_num / moment
    gradient = path + law
    _, lr, dlr = remainder_ratios(0.0, p.rho * correction)
    risk_gradient = float(correction * correction * lr - risk_integral / moment)
    gradient[PARAMETERS.index("p.rho")] = risk_gradient
    fixed_error = error * (1 + p.rho * float(np.max(np.abs(gradient)))) / (moment - p.rho * error)
    risk_error = error * (abs(2 * correction * lr + p.rho * correction**2 * dlr + p.rho * risk_integral / moment**2) + 1 / moment)
    if abs(mass - 1) > 3e-9 or np.max(np.abs(mass_gradient)) > 3e-8:
        raise ArithmeticError("raw mass or total law-derivative identity failed")
    if abs(ce - reference["ce"]) > 3e-8 or max(fixed_error, risk_error) > 3e-7:
        raise ArithmeticError("registered value or derivative error gate failed")
    named = lambda array: {name: float(array[i]) for i, name in enumerate(PARAMETERS)}
    return {
        "ce": ce, "reference_ce": reference["ce"], "T": T, "active_cap": active,
        "gradient": named(gradient), "payoff_path_contribution": named(path),
        "law_contribution": named(law), "risk_contribution": {"p.rho": risk_gradient},
        "cap_chain_contribution": named(gradient[-1] * cap_chain),
        "formal_cap_partial": float(gradient[-1]), "raw_mass": float(mass),
        "raw_hit_mass": float(values[0][0]), "raw_timeout_mass": float(values[1][0]),
        "raw_mass_gradient": named(mass_gradient),
        "formal_cap_mass_derivative": float(mass_gradient[-1]),
        "quadrature_error_estimate": error,
        "gradient_first_order_error_estimate": max(fixed_error, risk_error),
        "quadrature_evaluations": evaluations, "renormalized": False,
    }
