"""Independent Lambert candidate plus binary interval residual enclosure.

The point calculations use 160 and 250 decimal digits. A separate mpmath.iv
250-digit arithmetic path bounds their residual and geometry. A difference of
two point calculations is retained as a diagnostic, never used as an error bound.
"""

from decimal import Context, Decimal, ROUND_CEILING, ROUND_FLOOR

import mpmath as mp


NAMES = ("drift", "diffusion", "discount", "refractory", "reset_level",
         "reward_slope", "event_cost")


def geometry(physics, context):
    p = {key: context.mpf(float(physics[key])) for key in NAMES}
    mu, sigma, rho, refractory, H, slope, cost = (p[key] for key in NAMES)
    radical = context.sqrt(mu * mu + 2 * sigma * sigma * rho)
    lam = ((mu + radical) / (sigma * sigma) if physics["drift"] >= 0
           else 2 * rho / (radical - mu))
    q = context.exp(-rho * refractory)
    eps = 1 - q
    return p, lam, q, eps


def _point(physics, center, digits):
    with mp.workdps(digits):
        p, lam, q, eps = geometry(physics, mp.mp)
        delta = (eps * (1 + lam * (p["reset_level"] - mp.mpf(float(center))
                                   + p["drift"] / p["discount"]))
                 + lam * p["discount"] * p["event_cost"] / p["reward_slope"])
        if delta <= 0:
            z = delta / eps
            method = "linear_immediate_cycle"
        else:
            A = delta + q
            W = mp.lambertw(-q * mp.exp(-A), 0)
            if mp.im(W) != 0:
                raise ArithmeticError("Independent real-principal Lambert candidate became nonreal")
            z = A + mp.re(W)
            method = "principal_lambert"
        boundary = p["reset_level"] - z / lam
        derivative = eps / (eps + q * (-mp.expm1(-max(z, mp.mpf(0)))))
        return {"z": z, "boundary": boundary, "derivative": derivative,
                "method": method, "digits": digits}


def _exact_dyadic_decimal(raw):
    """Convert mpmath 1.3 binary endpoints exactly before directed formatting."""
    sign, mantissa, exponent, bits = raw
    if bits < 0 or abs(exponent) > 20000:
        raise ArithmeticError("Oracle endpoint is nonfinite or exceeds serialization budget")
    if exponent >= 0:
        return Decimal((-1 if sign else 1) * (mantissa << exponent))
    coefficient = mantissa * (5 ** (-exponent))
    return Decimal((sign, tuple(int(x) for x in str(coefficient)), exponent))


def interval_strings(value):
    # The tuple representation is explicitly pinned to mpmath 1.3.0 below.
    low, high = [_exact_dyadic_decimal(endpoint) for endpoint in value._mpi_]
    return [str(Context(prec=270, rounding=ROUND_FLOOR).plus(low)),
            str(Context(prec=270, rounding=ROUND_CEILING).plus(high))]


def enclose(physics, center):
    """Bound the true stationary scalar boundary using independent arithmetic.

Given an arbitrary real trial z0, monotonic g' >= epsilon gives
|z* - z0| <= |g(z0)-delta|/epsilon. All terms on the right are independently
outward-enclosed by iv; this also covers point-oracle truncation and geometry.
"""
    if mp.__version__ != "1.3.0":
        raise RuntimeError("Qualification oracle pins mpmath 1.3.0 endpoint encoding")
    lower = _point(physics, center, 160)
    higher = _point(physics, center, 250)
    context = type(mp.iv)()
    context.dps = 250
    p, lam, q, eps = geometry(physics, context)
    if not eps.a > 0 or not lam.a > 0:
        raise ArithmeticError("Independent oracle geometry did not separate from zero")
    delta = (eps * (1 + lam * (p["reset_level"] - context.mpf(float(center))
                               + p["drift"] / p["discount"]))
             + lam * p["discount"] * p["event_cost"] / p["reward_slope"])
    trial = context.mpf(higher["z"])
    zero = context.mpf(0)
    positive = context.mpf([max(trial.a, zero), max(trial.b, zero)])
    residual = eps * trial + q * (positive + context.exp(-positive) - 1) - delta
    radius = (abs(residual).b / eps.a).b
    z = trial + context.mpf([-radius, radius])
    boundary = p["reset_level"] - z / lam
    positive_z = context.mpf([max(z.a, zero), max(z.b, zero)])
    derivative = eps / (eps + q * (1 - context.exp(-positive_z)))
    derivative = context.mpf([max(eps.a, derivative.a),
                              min(context.mpf(1), derivative.b)])
    with mp.workdps(250):
        difference = abs(higher["boundary"] - lower["boundary"])
        scale = max(mp.mpf(1), abs(higher["boundary"]))
        strings = lambda item: {key: mp.nstr(item[key], item["digits"] + 10)
                                for key in ("z", "boundary", "derivative")}
        return {"boundary_interval": interval_strings(boundary),
                "derivative_interval": interval_strings(derivative),
                "root_interval": interval_strings(z),
                "root_residual_interval": interval_strings(residual),
                "root_radius_interval": interval_strings(radius),
                "epsilon_interval": interval_strings(eps),
                "lambda_interval": interval_strings(lam),
                "point160": {**strings(lower), "method": lower["method"]},
                "point250": {**strings(higher), "method": higher["method"]},
                "two_precision_difference": mp.nstr(difference, 260),
                "two_precision_relative_to_unit_scale": mp.nstr(difference / scale, 260),
                "oracle_interval_digits": 250,
                "serialized_decimal_digits": 270,
                "basis": "mpmath 1.3.0 iv basic/sqrt/exp outward arithmetic; global signed-root residual bound; exact dyadic endpoints formatted outward to 270 Decimal digits",
                "library_limit": "mpmath documents iv as experimental; comparison remains conditional on its interval-operation contract"}


def centers(physics):
    """Generate eight fixed cases; called only after publication/source checks."""
    import math

    with mp.workdps(250):
        p, lam, q, eps = geometry(physics, mp.mp)
        H, rho, mu = p["reset_level"], p["discount"], p["drift"]
        c_star = H + mu / rho + 1 / lam + rho * p["event_cost"] / (p["reward_slope"] * eps)
        seam = float(c_star)
        cases = [{"case": "rounded_seam", "center": seam, "nominal_z": "0"},
                 {"case": "seam_next_float_below", "center": math.nextafter(seam, -math.inf), "nominal_z": None},
                 {"case": "seam_next_float_above", "center": math.nextafter(seam, math.inf), "nominal_z": None}]
        for text in ("1e-6", "1", "50", "1e6"):
            z = mp.mpf(text)
            drive = eps * z + q * (z + mp.expm1(-z))
            c = c_star - drive / (eps * lam)
            cases.append({"case": "positive_z_" + text, "center": float(c), "nominal_z": text})
        separation = max(mp.mpf(1) / lam, 16 * mp.mpf(math.ulp(seam)))
        cases.append({"case": "separated_immediate_cycle", "center": float(c_star + separation),
                      "nominal_z": mp.nstr(-lam * separation, 260)})
        for case in cases:
            case.update({"center_hex": case["center"].hex(),
                         "c_star_250": mp.nstr(c_star, 260),
                         "center_matches_rounded_seam": case["center"] == seam,
                         "actual_c_star_minus_binary64_center": mp.nstr(c_star - mp.mpf(case["center"]), 260)})
        return cases
