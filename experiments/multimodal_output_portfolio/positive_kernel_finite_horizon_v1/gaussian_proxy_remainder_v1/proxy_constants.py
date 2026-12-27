"""Source-only exact envelope arithmetic for fixed Gaussian proxy bounds.

No u, Gaussian integral, sample, root, target, model or policy is evaluated.
The algebraic gates do not authenticate actual derivative or law bounds.
Only explicit Fraction operands are accepted. Outputs remain exact words;
use the already-pinned project_exact before JSON serialization.
"""
from dataclasses import dataclass
from fractions import Fraction as F


@dataclass(frozen=True)
class Envelopes:
    d: int
    m: int
    scope_id: str
    M0: F
    M1: F
    M2: F
    M3: F
    M4: F
    B: F
    s: F
    v: F
    nu: F
    tau: F
    tau_min: F
    L: F
    R_A: F


def _q(value, name, *, positive=False):
    if type(value) is not F:
        raise TypeError(name + " must be an explicit Fraction, never float")
    if value < 0 or (positive and value == 0):
        raise ValueError(name + " outside the declared nonnegative domain")
    return value


def _validate(e):
    if type(e) is not Envelopes:
        raise TypeError("Explicit Envelopes required")
    if (type(e.d) is not int or type(e.m) is not int
            or e.d <= 0 or e.m <= 0):
        raise ValueError("Fixed positive state/noise dimensions required")
    if type(e.scope_id) is not str or not e.scope_id:
        raise ValueError("Explicit fixed-problem scope label required")
    for name in ("M0", "M1", "M2", "M3", "M4", "B", "s",
                 "v", "nu", "tau", "tau_min", "L", "R_A"):
        _q(getattr(e, name), name, positive=name in ("tau", "tau_min"))
    if e.tau < e.tau_min:
        raise ValueError("Actual tau below the certified lower bound")
    if 27 * e.L * e.L < 16 * e.nu * e.nu:
        raise ValueError("L does not cover radial Hamiltonian Lipschitz bound")
    if e.R_A < e.s * e.M1:
        raise ValueError("Declared alpha ball does not cover all bounded Z_h")


def _entropy(e, tau):
    d1 = e.M1 / tau
    d2 = e.M2 / tau + e.M1**2 / tau**2
    d3 = e.M3 / tau + 3 * e.M1 * e.M2 / tau**2 + e.M1**3 / tau**3
    d4 = (e.M4 / tau
          + (4 * e.M1 * e.M3 + 3 * e.M2**2) / tau**2
          + 6 * e.M1**2 * e.M2 / tau**3
          + e.M1**4 / tau**4)
    a1 = e.B * d1 + e.v * d2 / 2
    a2 = e.B**2 * d2 + e.B * e.v * d3 + e.v**2 * d4 / 4
    return {"d1": d1, "d2": d2, "d3": d3, "d4": d4,
            "a1": a1, "a2": a2, "K_E": tau * (a2 + a1**2) / 2}


def constants(e):
    """Conditional constants, not numerical evaluation of any score."""
    _validate(e)
    entropy = _entropy(e, e.tau)
    entropy_uniform = _entropy(e, e.tau_min)
    radius = e.s * e.M1
    kq = (e.B**2 * e.M2 + e.B * e.v * e.M3
          + e.v**2 * e.M4 / 4) / 2
    kz = e.s * (e.B * e.M2 + e.v * e.M3 / 2)
    kd = kq + e.L * kz
    bridge = e.s**2 * e.L**2 * e.M2 / 2
    lead = (abs(F(1) / (2 * e.tau) - e.nu) * radius**2
            + e.nu * min(radius**2, F(2, 3) * radius**4))
    return {
        "schema": "ndu.gaussian-proxy.constants.source-only.v1",
        "scope_id": e.scope_id, "fixed_dimensions": (e.d, e.m),
        "R": radius, "R_A": e.R_A, "L": e.L,
        "K_Q": kq, "K_Z": kz, "K_D": kd,
        "K_E": entropy["K_E"],
        "K_E_uniform_tau_ge_lower": entropy_uniform["K_E"],
        "K_bridge": bridge,
        "K_direct_entropic_remainder": kd + entropy["K_E"],
        "leading_model_coefficient": lead,
        "entropy_fixed_tau": entropy,
        "tau": e.tau, "tau_lower": e.tau_min,
        "fixed_gaussian_and_derivative_premises_authenticated": False,
        "alpha_ball_coverage_external_premise": True,
        "continuation_integral_root_model_execution_performed": False,
    }


def score_budget(e, *, h, alpha_net_delta, beta_support_deficit,
                 soft_score_error, positive_integral_score_error,
                 entropic_integral_score_error):
    """Compare fixed positive-drift grid/soft score with entropic score.

    beta_support_deficit bounds the linear support-function loss over all
    required Z_h-alpha. A sufficient choice is delta_b*(R+R_A).
    Scalar endpoint exactness needs an external proof; zero is not inferred.
    soft_score_error is an externally certified SCORE bound, not tau.
    This function uses the actual fixed e.tau, not a variable-temperature law.
    """
    _q(h, "h", positive=True)
    for name, value in (
        ("alpha_net_delta", alpha_net_delta),
        ("beta_support_deficit", beta_support_deficit),
        ("soft_score_error", soft_score_error),
        ("positive_integral_score_error", positive_integral_score_error),
        ("entropic_integral_score_error", entropic_integral_score_error),
    ):
        _q(value, name)
    c = constants(e)
    parts = {
        "direct_entropic": (
            h * c["leading_model_coefficient"]
            + h**2 * c["K_direct_entropic_remainder"]),
        "positive_direct_bridge": h**2 * c["K_bridge"],
        "grid": h * max(beta_support_deficit, 2 * e.L * alpha_net_delta),
        "soft": soft_score_error,
        "positive_integral": positive_integral_score_error,
        "entropic_integral": entropic_integral_score_error,
    }
    return {
        "schema": "ndu.gaussian-proxy.pre-root-budget.source-only.v1",
        "layer": "pre-root-score",
        "scope_id": e.scope_id, "fixed_dimensions": (e.d, e.m),
        "h": h, "components": parts,
        "score_error_without_root": sum(parts.values(), F()),
        "inverse_conversion_performed": False,
        "post_fee_included": False,
        "constants": c,
        "grid_integration_and_derivative_certificates_authenticated": False,
    }


def action_error_arguments(budget, *, rho_lower, true_root_residual,
                           post_fee_error):
    """Create kwargs for the frozen finite-horizon action_error, without call.

    This is the ONLY intended layer crossing. The recipient action_error
    multiplies all score terms by 1/(1+h*rho_lower) exactly once and then
    adds post_fee_error with coefficient one. No inverse is performed here.
    If the caller already has a VALUE epsilon, use Action.epsilon directly.
    """
    _q(rho_lower, "rho_lower")
    _q(true_root_residual, "true_root_residual")
    _q(post_fee_error, "post_fee_error")
    if type(budget) is not dict:
        raise TypeError("Explicit pre-root budget required")
    if (budget.get("schema") != "ndu.gaussian-proxy.pre-root-budget.source-only.v1"
            or budget.get("layer") != "pre-root-score"
            or budget.get("inverse_conversion_performed") is not False
            or budget.get("post_fee_included") is not False):
        raise ValueError("Refuse a preconverted or ambiguous value-layer budget")
    h = _q(budget["h"], "h", positive=True)
    parts = budget["components"]
    expected = {"direct_entropic", "positive_direct_bridge", "grid", "soft",
                "positive_integral", "entropic_integral"}
    if type(parts) is not dict or set(parts) != expected:
        raise ValueError("Complete named score components required")
    for name, value in parts.items():
        _q(value, name)
    total = _q(budget["score_error_without_root"], "score sum")
    if total != sum(parts.values(), F()):
        raise ValueError("Score component sum mismatch")
    kwargs = {
        "h": h, "rho_lower": rho_lower,
        "integral_error": parts["positive_integral"] + parts["entropic_integral"],
        "payoff_error": parts["direct_entropic"] + parts["positive_direct_bridge"],
        "game_error": parts["grid"] + parts["soft"],
        "true_root_residual": true_root_residual,
        "post_fee_error": post_fee_error,
    }
    return {
        "schema": "ndu.gaussian-proxy.action-error-arguments.source-only.v1",
        "action_error_kwargs": kwargs,
        "inverse_conversion_performed": False,
        "post_fee_coefficient": F(1),
        "external_F_kappa_nonnegative_and_common_law_authenticated": False,
        "recipient_function_called": False,
    }

