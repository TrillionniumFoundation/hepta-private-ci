"""Independent high-precision analysis of the pinned near_integral expression.

No Torch model is executed here. Decimal point evaluation illustrates an
analytic Taylor-remainder bound; it is not an interval arithmetic proof.
"""

from decimal import Decimal as D, localcontext
import math

import numpy as np
from scipy.linalg import expm

from .upstream_snapshot.qualification_reference import channels_scalar


PARAMETERS = (
    ("negative_outside", "0x1.354fe758c4fa5p-3"),
    ("negative_inside", "0x1.354fee9a7e47dp-3"),
    ("positive_inside", "0x1.366b453dfc4a1p-3"),
    ("positive_outside", "0x1.366b4c7e682c6p-3"),
)


def parameter_comparison():
    """Use realizable width-one, dt_min=dt_max=1, constant-drive parameters.

    Set drive.weight=0 and drive.bias to the declared binary64 value. Time
    preactivation may be zero. Readiness=0 and boundary=3/8 are valid states.
    The source polynomial uses Python's binary64 literal 1/6, not exact 1/6.
    """
    reports = []
    with localcontext() as context:
        context.prec = 110
        beta, tau = D(".75"), D(1)
        sixth = D.from_float(1 / 6)
        sixth_error = D(1) / 6 - sixth
        threshold = D.from_float(1e-4)
        for label, drive_hex in PARAMETERS:
            drive = float.fromhex(drive_hex)
            y = D.from_float(.825) - D.from_float(drive)
            hit = (D(".625") + y / 2) * (-2 * y).exp()
            lam = D(".5") + hit
            gap = (lam - beta) * tau
            db, da = (-beta * tau).exp(), (-lam * tau).exp()
            equilibrium = D(".5") / lam
            exact_factor = (D(1) - (-gap).exp()) / gap
            ideal_p3 = D(1) - gap / 2 + gap * gap / 6 - gap**3 / 24
            source_p3 = D(1) + gap * (-D(".5") + gap * (sixth - gap / 24))
            remainder_bound = abs(gap).exp() * gap**4 / 120
            literal_bound = sixth_error * gap * gap
            factor_bound = remainder_bound + literal_bound
            near = abs(gap) < threshold
            if near:
                source_factor_with_db = db * source_p3
            else:
                decay = db if gap >= 0 else da
                source_factor_with_db = decay * (D(1) - (-abs(gap)).exp()) / abs(gap)
            kappa = beta * hit / 4
            ode_g = kappa * tau * db * exact_factor
            source_g = kappa * tau * source_factor_with_db
            evaluated_difference = ode_g - source_g
            intrinsic_difference = evaluated_difference if near else D(0)
            intrinsic_bound = kappa * tau * db * factor_bound if near else D(0)

            # Independent binary64 formula versus matrix-exponential ODE.
            # This is not a call to affine_coefficients or a Torch parity run.
            call_f, put_f, hit_f = channels_scalar(.825 - drive)
            lam_f = .5 + hit_f
            gap_f = lam_f - .75
            db_f, da_f = math.exp(-.75), math.exp(-lam_f)
            near_f = abs(gap_f) < 1e-4
            if near_f:
                integral_f = db_f * (1 + gap_f * (-.5 + gap_f * (1 / 6 - gap_f / 24)))
            else:
                integral_f = (db_f if gap_f >= 0 else da_f) * (
                    -math.expm1(-abs(gap_f)) / abs(gap_f)
                )
            g_f = .75 * .25 * hit_f * integral_f
            eq_f = .5 / lam_f
            steady_f = (3 * call_f + 9 * put_f + 4 * eq_f * hit_f) / 16
            rb_f = -math.expm1(-.75) * steady_f - g_f * eq_f
            ra_f = -math.expm1(-lam_f) * eq_f
            source_a_f = np.array(((db_f, g_f, rb_f), (0., da_f, ra_f), (0., 0., 1.)))
            generator_f = np.array(((-.75, .75 * .25 * hit_f,
                                     .75 * (3 * call_f + 9 * put_f) / 16),
                                    (0., -lam_f, .5), (0., 0., 0.)))
            ode_a_f = expm(generator_f)
            reports.append({
                "label": label,
                "drive_pre_binary64_hex": drive_hex,
                "dt_min": "1", "dt_max": "1", "time_pre": "0",
                "gap_real_at_binary64_parameter": str(gap),
                "near_branch_high_precision": near,
                "near_branch_binary64_reference": near_f,
                "one_sixth_literal_error": str(sixth_error),
                "ideal_rational_p3_remainder": str(exact_factor - ideal_p3),
                "source_p3_factor_error": str(exact_factor - source_p3),
                "factor_remainder_upper_bound": str(remainder_bound),
                "factor_literal_error_bound": str(literal_bound),
                "factor_total_upper_bound": str(factor_bound),
                "ode_g_high_precision": str(ode_g),
                "source_g_high_precision": str(source_g),
                "ode_g_minus_source_g_evaluation": str(evaluated_difference),
                "intrinsic_g_truncation_difference": str(intrinsic_difference),
                "intrinsic_g_upper_bound": str(intrinsic_bound),
                "source_minus_ode_boundary_at_ready_zero": str(intrinsic_difference * equilibrium),
                "source_minus_ode_hidden_gate_half_out_one": str(3 * intrinsic_difference * equilibrium),
                "binary64_formula_vs_expm_max_abs": float(np.max(np.abs(source_a_f - ode_a_f))).hex(),
                "decimal_precision": context.prec,
                "actual_torch_model_executed": False,
            })
    return reports
