"""Independent arbitrary-precision affine stopped-time moment references.

Only analytic normal-CDF formulas are used. No production kernel, NumPy,
Torch, quadrature or moment-channel implementation is imported. Positive q
uses high-precision subtraction; q=0 uses explicit moment/entrance formulas.
"""

import mpmath


def _context(dps):
    if type(dps) is not int or not 50 <= dps <= 500:
        raise ValueError("reference precision must be an integer in [50, 500]")
    context = mpmath.mp.clone()
    context.dps = dps
    return context


def _number(context, value, name):
    result = context.mpf(str(value))
    if not context.isfinite(result):
        raise ValueError(f"reference {name} must be finite and real")
    return result


def _strings(context, mapping, dps):
    return {
        name: context.nstr(value, n=dps, strip_zeros=False)
        for name, value in mapping.items()
    }


def affine_reference(x, a, sigma, duration, discount, dps=100):
    """Return decimal F/G/A/B/M/C/P and x derivatives in a private context.

    A is the right entrance derivative of survival; B is minus the right
    entrance derivative of discounted hit mass. M is the stopped-time moment
    and C its entrance derivative. A/C stays fixed when differentiating x.
    Inputs are interpreted through decimal text, including str of floats.
    """
    ctx = _context(dps)
    x = _number(ctx, x, "x")
    a = _number(ctx, a, "a")
    sigma = _number(ctx, sigma, "sigma")
    duration = _number(ctx, duration, "duration")
    q = _number(ctx, discount, "discount")
    if x <= 0 or sigma <= 0 or duration <= 0 or q < 0:
        raise ValueError("positive x/sigma/duration and nonnegative q required")
    root_two = ctx.sqrt(2)
    root_two_pi = ctx.sqrt(2 * ctx.pi)

    def cdf(value):
        return ctx.erfc(-value / root_two) / 2

    def pdf(value):
        return ctx.exp(-(value**2) / 2) / root_two_pi

    scale, sigma2 = sigma * ctx.sqrt(duration), sigma**2
    za = a * duration / scale
    lower, upper = (-x - a * duration) / scale, (-x + a * duration) / scale
    reflection = ctx.exp(-2 * a * x / sigma2)
    reflected_cdf, direct_cdf = reflection * cdf(upper), cdf(lower)
    F = direct_cdf + reflected_cdf
    F_x = -pdf(lower) / scale + reflection * (
        -2 * a * cdf(upper) / sigma2 - pdf(upper) / scale
    )
    A = 2 * (pdf(za) / scale + a * cdf(za) / sigma2)
    if q == 0:
        G, B, G_x = F, A, F_x
        if a == 0:
            z = x / scale
            M = 2 * x * ctx.sqrt(duration) / sigma * (pdf(z) - z * cdf(-z))
            M_x = 2 * ctx.sqrt(duration) / sigma * (pdf(z) - 2 * z * cdf(-z))
            C = ctx.sqrt(2 * duration / ctx.pi) / sigma
        else:
            M = x / a * (reflected_cdf - direct_cdf)
            M_x = (reflected_cdf - direct_cdf) / a - 2 * x * reflected_cdf / sigma2
            C = ctx.erf(abs(a) * ctx.sqrt(duration) / (sigma * root_two)) / abs(a)
        route = "explicit zero-discount stopped moment and erf entrance"
    else:
        b = ctx.sqrt(a**2 + 2 * q * sigma2)
        zb = b * duration / scale
        first_arg, second_arg = (b * duration - x) / scale, (-b * duration - x) / scale
        first_exp = ctx.exp(-(a + b) * x / sigma2)
        second_exp = ctx.exp((b - a) * x / sigma2)
        G = first_exp * cdf(first_arg) + second_exp * cdf(second_arg)
        G_x = first_exp * (
            -(a + b) * cdf(first_arg) / sigma2 - pdf(first_arg) / scale
        ) + second_exp * ((b - a) * cdf(second_arg) / sigma2 - pdf(second_arg) / scale)
        B = 2 * pdf(zb) / scale + (a + b * ctx.erf(zb / root_two)) / sigma2
        M, M_x, C = (F - G) / q, (F_x - G_x) / q, (B - A) / q
        route = "analytic F/G and A/B with arbitrary-precision subtraction"
    if not all(ctx.isfinite(value) and value > 0 for value in (F, G, A, B, M, C)):
        raise ArithmeticError("reference range or precision is insufficient")
    P, P_x = F + A * M / C, F_x + A * M_x / C
    values = {
        "F": F,
        "G": G,
        "A": A,
        "B": B,
        "M": M,
        "C": C,
        "P": P,
        "F_x": F_x,
        "G_x": G_x,
        "M_x": M_x,
        "P_x": P_x,
        "contact_chi": A / (sigma2 * C),
    }
    if not all(ctx.isfinite(value) for value in values.values()):
        raise ArithmeticError("nonfinite analytic reference output")
    if not 0 < P < 1 or P_x >= 0:
        raise ArithmeticError("reference range/derivative or precision is insufficient")
    return {
        "schema": "hepta.hcsn.affine-moment-reference.v1",
        "dps": dps,
        "route": route,
        "input_interpretation": "decimal text, including str of each supplied float",
        "inputs": _strings(
            ctx,
            {"x": x, "a": a, "sigma": sigma, "duration": duration, "discount": q},
            dps,
        ),
        **_strings(ctx, values, dps),
    }


def phi_reference(z, dps=100):
    """Independent high-precision phi and phi-1 with an exact zero case."""
    ctx = _context(dps)
    z = _number(ctx, z, "z")
    if z < 0:
        raise ValueError("reference phi argument must be nonnegative")
    phi = ctx.mpf(1) if z == 0 else -ctx.expm1(-z) / z
    return {
        "dps": dps,
        **_strings(ctx, {"z": z, "phi": phi, "phi_minus_one": phi - 1}, dps),
    }
