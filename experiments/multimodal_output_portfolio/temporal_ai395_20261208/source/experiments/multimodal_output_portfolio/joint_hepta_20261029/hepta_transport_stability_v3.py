"""Near-barrier scalar survivor transport without subtracting two near-one CDFs.

Analytic truncation/quadrature bounds assume exact arithmetic and exact input
mass/derivatives. Float64 roundoff is NOT enclosed. Unsupported domains fail;
the caller must retain that failure and must not replace the sampled endpoint.
The frozen sampled_hepta_kernel_v3.py remains unchanged.
"""

import math

from .sampled_hepta_kernel_v3 import PARAMETERS, tangents, terms


SERIES_TERMS = 12


def _profile(spec, endpoint):
    if not math.isfinite(endpoint) or endpoint >= spec.b:
        raise ValueError("Finite strict survivor endpoint required")
    known = terms(spec)
    eta = spec.b - endpoint
    beta, q, kappa = spec.mu / spec.sigma ** 2, 1 / (2 * spec.s ** 2), spec.d / spec.s ** 2
    if (eta / spec.s > .25 or kappa * eta > 1 or abs(beta) * eta > 1
            or min(known["hit"], known["survival"]) < 1e-10):
        raise ArithmeticError("Outside the declared near-barrier research domain")
    beta_derivatives = {"x": 0., "b": 0., "mu": 1 / spec.sigma ** 2,
                        "sigma": -2 * spec.mu / spec.sigma ** 3, "dt": 0., "reset": 0.}
    rows = {}
    z = (spec.b - spec.m) / spec.s
    for name, (dm, dd, ds, db, _, _) in tangents(spec).items():
        dkappa = kappa * (dd / spec.d - 2 * ds / spec.s)
        dq = -2 * q * ds / spec.s
        log_g = -ds / spec.s - z * (db - dm) / spec.s + z * z * ds / spec.s
        log_c = log_g + dkappa / kappa
        a_theta = log_c + known["hit_gradient"][name] / known["survival"]
        rows[name] = {"barrier_derivative": db, "beta_derivative": beta_derivatives[name],
                      "q_derivative": dq, "kappa_derivative": dkappa, "a_theta": a_theta}
    m_bound = abs(beta) + (2 * q + kappa * kappa / 3) * eta
    if not all(math.isfinite(v) for row in rows.values() for v in row.values()):
        raise ArithmeticError("Nonfinite near-barrier coefficients")
    return {"eta": eta, "beta": beta, "q": q, "kappa": kappa,
            "m_bound": m_bound, "parameters": rows, "survival": known["survival"]}


def first_order_transport(spec, endpoint, *, maximum_error=None):
    """G_theta = b_theta + eta*A_theta/2 plus a proved O(eta^2) error bound."""
    profile = _profile(spec, endpoint); eta = profile["eta"]; m = profile["m_bound"]
    values, bounds = {}, {}
    for name, row in profile["parameters"].items():
        n = (abs(row["beta_derivative"])
             + (abs(row["q_derivative"]) + abs(row["kappa_derivative"]) * profile["kappa"] / 3) * eta)
        values[name] = row["barrier_derivative"] + eta * row["a_theta"] / 2
        bounds[name] = eta * eta * math.exp(m * eta) * (abs(row["a_theta"]) * m / 6 + n / 3)
    if maximum_error is not None:
        if not math.isfinite(maximum_error) or maximum_error <= 0:
            raise ValueError("Positive finite analytic error limit required")
        if max(bounds.values()) > maximum_error:
            raise ArithmeticError("First-order truncation bound exceeds the declared limit")
    return {"method": "first_order_barrier_series", "gradient": values,
            "analytic_error_bound": bounds, "profile": profile, "panels": 0,
            "roundoff_certified": False, "exact_input_mass_and_derivatives_assumed": True}


def _sinhc_components(z):
    """Positive series for log(sinh(z)/z) and z*coth(z)-1, including z=0.

    Return conditional exact-arithmetic truncation bounds; no cancellation of
    nearly equal hyperbolic functions and no unproved small-z floor.
    """
    if not math.isfinite(z) or not 0 <= z <= 1:
        raise ArithmeticError("The registered hyperbolic series domain is [0,1]")
    terms_here, weighted, term = [], [], 1.
    for index in range(1, SERIES_TERMS + 1):
        term *= z * z / ((2 * index) * (2 * index + 1))
        terms_here.append(term); weighted.append(2 * index * term)
    extra = math.fsum(terms_here); numerator = math.fsum(weighted)
    denominator = 1 + extra
    next_term = term * z * z / ((2 * SERIES_TERMS + 2) * (2 * SERIES_TERMS + 3))
    tail_denominator = next_term / (1 - z * z / ((2 * SERIES_TERMS + 4) * (2 * SERIES_TERMS + 5)))
    tail_numerator = (2 * (SERIES_TERMS + 1) * next_term
                      / (1 - z * z / (2 * (SERIES_TERMS + 1) * (2 * SERIES_TERMS + 5))))
    return {"log_sinhc": math.log1p(extra), "z_coth_z_minus_one": numerator / denominator,
            "log_error": tail_denominator,
            "coth_error": tail_numerator / denominator + numerator * tail_denominator / denominator ** 2}


def _quadrature_bounds(profile, panels):
    """Cauchy bound on the fourth derivative of an entire remainder integrand."""
    eta, beta, q, kappa = (profile[k] for k in ("eta", "beta", "q", "kappa"))
    # Radius R=1 about v in [0,1], hence |complex v|<=2 and |h|<=rho.
    radius, size, rho = 1., 2., 2 * eta
    envelope_exp = math.exp((abs(beta) + kappa) * rho + q * rho ** 2 + abs(beta) * eta + q * eta ** 2)
    components = _sinhc_components(kappa * eta)
    log_error = 2 * components["log_error"]
    bounds = {}
    for name, row in profile["parameters"].items():
        amplitude = size * envelope_exp * (
            abs(row["a_theta"]) * eta * (size + 1) * (abs(beta) + 2 * q * rho + kappa / 2)
            + (abs(row["beta_derivative"]) + abs(row["kappa_derivative"]) / 2) * rho
            + abs(row["q_derivative"]) * rho ** 2)
        simpson = 2 * eta * amplitude / (15 * radius ** 4 * panels ** 4)
        n = (abs(row["beta_derivative"])
             + (abs(row["q_derivative"]) + abs(row["kappa_derivative"]) * kappa / 3) * eta)
        d_error = abs(row["kappa_derivative"] / kappa) * components["coth_error"]
        series = eta * math.exp(profile["m_bound"] * eta + log_error) * (
            (abs(row["a_theta"]) + n * eta) * log_error + d_error)
        bounds[name] = {"simpson": simpson, "hyperbolic_series": series, "total": simpson + series}
    return bounds


def near_barrier_transport(spec, endpoint, *, maximum_error=1e-9, max_panels=256, prefer_series=True):
    """Bounded first-order or cancellation-free composite-Simpson approximation.

    The finite formula introduces at most the reported analytic error assuming
    exact input coefficients and arithmetic; actual floating-point error still
    needs independent qualification. No endpoint/probability clipping occurs.
    """
    if (not math.isfinite(maximum_error) or maximum_error <= 0
            or type(max_panels) is not int or max_panels < 4 or max_panels % 2):
        raise ValueError("Positive finite error limit and even panel cap >=4 required")
    first = first_order_transport(spec, endpoint)
    if prefer_series and max(first["analytic_error_bound"].values()) <= maximum_error:
        return first
    profile = first["profile"]; eta, beta, q, kappa = (profile[k] for k in ("eta", "beta", "q", "kappa"))
    panels = 4
    while True:
        bounds = _quadrature_bounds(profile, panels)
        if max(row["total"] for row in bounds.values()) <= maximum_error:
            break
        if panels == max_panels:
            raise ArithmeticError("Stable quadrature cap cannot meet the declared analytic error limit")
        panels = min(2 * panels, max_panels)
    at_eta = _sinhc_components(kappa * eta)
    log_f_eta = -beta * eta - q * eta ** 2 + at_eta["log_sinhc"]
    sums = {name: [] for name in PARAMETERS}
    for index in range(panels + 1):
        v = index / panels; h = eta * v
        components = _sinhc_components(kappa * h)
        log_ratio = -beta * h - q * h * h + components["log_sinhc"] - log_f_eta
        ratio_minus_one, ratio = math.expm1(log_ratio), math.exp(log_ratio)
        weight = 1 if index in (0, panels) else 4 if index % 2 else 2
        for name, row in profile["parameters"].items():
            d_log_f = (-row["beta_derivative"] * h - row["q_derivative"] * h * h
                       + row["kappa_derivative"] / kappa * components["z_coth_z_minus_one"])
            remainder = v * (row["a_theta"] * ratio_minus_one + ratio * d_log_f)
            sums[name].append(weight * remainder)
    gradients = {name: first["gradient"][name] + eta * math.fsum(sums[name]) / (3 * panels)
                 for name in PARAMETERS}
    if not all(math.isfinite(value) for value in gradients.values()):
        raise ArithmeticError("Nonfinite stable transport result")
    return {"method": "stable_tail_integral_simpson", "gradient": gradients,
            "analytic_error_bound": {name: row["total"] for name, row in bounds.items()},
            "error_components": bounds, "profile": profile, "panels": panels,
            "roundoff_certified": False, "exact_input_mass_and_derivatives_assumed": True}
