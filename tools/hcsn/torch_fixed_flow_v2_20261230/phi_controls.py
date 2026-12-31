"""Independent Decimal controls for the v2 scalar exponential ratio.

Only qualification uses Decimal. It is part of the Python standard library;
the production graph remains PyTorch-only. No fitting or data is involved.
"""
from decimal import Decimal, localcontext
import math

import torch

from . import operator


def control_specs():
    cutoff = 2.**-8
    return [
        ("zero", 0.),
        ("tiny_2m100", 2.**-100),
        ("tiny_2m52", 2.**-52),
        ("small_2m30", 2.**-30),
        ("small_2m16", 2.**-16),
        ("cutoff_left_neighbor", math.nextafter(cutoff, 0.)),
        ("cutoff", cutoff),
        ("cutoff_right_neighbor", math.nextafter(cutoff, math.inf)),
        ("regular_one_eighth", .125),
        ("regular_one", 1.),
        ("largest_profile_z", 32.),
    ]


def decimal_reference(stored_z):
    """80-digit arithmetic for the exact stored binary64 argument.

    At 0<=z<=1, independently integrate the exponential power series through
    96 terms: phi=sum((-z)^k/(k!*(k+1))) and
    phi'=-sum((-z)^k/(k!*(k+2))). This avoids cancellation in a tiny-z
    quotient. This is not the degree-eight Horner approximation being tested.
    At z>1, Decimal.exp provides the well-conditioned quotient formulas.
    Returned decimals are high precision references, not directed intervals.
    """
    with localcontext() as ctx:
        ctx.prec = 80
        z = Decimal.from_float(stored_z)
        if z <= 1:
            term, value, slope = Decimal(1), Decimal(0), Decimal(0)
            for k in range(96):
                value += term / Decimal(k + 1)
                slope -= term / Decimal(k + 2)
                term *= -z / Decimal(k + 1)
        else:
            survival = (-z).exp()
            value = (1 - survival) / z
            slope = ((1 + z) * survival - 1) / z**2
        return +value, +slope


def run(check, protocol):
    cases, records = control_specs(), []
    check("predeclared_phi_control_names", [name for name, _ in cases]
          == protocol["phi_control_names"])
    for name, z in cases:
        argument = torch.tensor(z, dtype=torch.float64, requires_grad=True)
        value = operator._phi(argument)
        check("phi_graph_retained", value.requires_grad and value.grad_fn is not None, name)
        slope, = torch.autograd.grad(value, argument)
        finite = bool(torch.isfinite(value.detach()) & torch.isfinite(slope.detach()))
        check("phi_value_and_slope_finite", finite, name)
        if not finite:
            raise ArithmeticError("nonfinite scalar phi control: " + name)
        reference_value, reference_slope = decimal_reference(z)
        actual_value, actual_slope = float(value.detach()), float(slope.detach())
        with localcontext() as ctx:
            ctx.prec = 80
            value_error = abs(Decimal.from_float(actual_value) - reference_value)
            slope_error = abs(Decimal.from_float(actual_slope) - reference_slope)
        check("phi_value_vs_Decimal80", value_error <= Decimal(str(protocol["phi_value_tolerance"])), name)
        check("phi_first_derivative_vs_Decimal80", slope_error <= Decimal(str(protocol["phi_derivative_tolerance"])), name)
        if z == 0:
            check("phi_zero_value_exact", actual_value == 1.)
            check("phi_zero_first_derivative_exact", actual_slope == -.5)
        records.append({"name": name, "z": z, "z_hex": z.hex(),
                        "branch": "Taylor8" if z <= operator.PHI_CUTOFF else "expm1",
                        "value": actual_value, "first_derivative": actual_slope,
                        "Decimal80_value": str(reference_value),
                        "Decimal80_first_derivative": str(reference_slope),
                        "value_absolute_error": str(value_error),
                        "first_derivative_absolute_error": str(slope_error)})
    return records
