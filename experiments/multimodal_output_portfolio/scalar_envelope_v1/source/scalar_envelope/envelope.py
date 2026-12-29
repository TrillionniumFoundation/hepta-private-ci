"""Seven-parameter F64 envelope at the adopted scalar solution.

Sensitivity to a reported profile is not permission to change real prices,
budgets, preferences or clocks to manufacture an apparent task improvement.
"""
from collections.abc import Mapping
from dataclasses import asdict
import math
from . import scalar_control as core

FIELDS = ("budget", "deadline_probability", "dt", "discount",
          "utility_curvature", "risk_weight", "service_cost")
BISECTION_STEPS = 40
ROOT_TOLERANCE = 4e-14
ACCEPTED_STATUSES = ("observed_left_boundary", "observed_interior_bracket")


def _emit(observer, event, payload):
    if observer is not None:
        observer(event, payload)


def profile(values):
    if isinstance(values, core.Profile):
        return values
    if isinstance(values, Mapping):
        if set(values) != set(FIELDS):
            raise ValueError("exactly the seven named profile fields required")
        return core.Profile(**values)
    row = tuple(values)
    if len(row) != len(FIELDS):
        raise ValueError("exactly seven profile coordinates required")
    return core.Profile(**dict(zip(FIELDS, row)))


def solve_profile(values, observer=None):
    p = profile(values)
    _emit(observer, "core_solve_begin", {"profile": asdict(p)})
    result = core.solve(p, bisection_steps=BISECTION_STEPS,
                        root_tolerance=ROOT_TOLERANCE)
    _emit(observer, "core_solve_complete", result)
    if result["status"] not in ACCEPTED_STATUSES:
        error = ArithmeticError("scalar solution did not meet the fixed status gate")
        error.diagnostics = result
        raise error
    return result


def observed_partials(values, result):
    """Partial p derivative with observed u,v fixed; no interval certificate."""
    p = profile(values)
    if result.get("profile") != asdict(p) or result.get("status") not in ACCEPTED_STATUSES:
        raise ValueError("solution must belong to this admitted profile")
    row = result["final_reduced"]
    u, v, value = result["u"], result["v"], result["value"]
    if row["u"] != u or row["v"] != v:
        raise ValueError("inconsistent scalar result")
    late, deadline = row["late_value"], row["deadline_value"]
    alpha = p.alpha
    denominator = -math.expm1(-alpha)
    cexp = math.exp(-alpha)

    def curve_and_alpha_partial(share):
        exponential = math.exp(-alpha*share)
        numerator = -math.expm1(-alpha*share)
        output = numerator/denominator
        partial = (share*exponential*denominator-numerator*cexp)/(denominator*denominator)
        return output, partial

    g0, ga0 = curve_and_alpha_partial(u)
    g1, ga1 = curve_and_alpha_partial(u+v)
    td = 2*(1-4*g0)*ga0
    tc = 2*(1-g1)*ga1-6*g0*ga0
    z = deadline-late
    norm = math.sqrt(p.deadline_probability*(1-p.deadline_probability)/p.dt)*abs(z)
    scale = math.hypot(1.0, norm)
    risk = norm*(norm/(scale+1.0))
    wd = p.deadline_probability*(1-p.risk_weight*(1-p.deadline_probability)*z/scale)
    wl = (1-p.deadline_probability)*(1+p.risk_weight*p.deadline_probability*z/scale)
    h0, h1 = core.h_slope(value,p), core.h_slope(late,p)
    if not all(math.isfinite(x) and x > 0 for x in (h0,h1,wd,wl)):
        raise ArithmeticError("positive finite implicit slopes and weights required")
    ll, lv = core.logcosh(late), core.logcosh(value)
    k = 51/160
    numerators = (
        math.fsum((k*wd*td, wl*(k*tc-p.service_cost*v)/h1, -4*p.service_cost*u)),
        z-p.risk_weight*(1-2*p.deadline_probability)*z*z/(2*scale),
        math.fsum((-(p.discount*value+p.utility_curvature*lv),
                   -wl*(p.discount*late+p.utility_curvature*ll)/h1,
                   -p.risk_weight*risk*risk/(2*scale))),
        -p.dt*(value+wl*late/h1),
        -p.dt*(lv+wl*ll/h1),
        -p.dt*risk,
        -p.budget*(4*u+wl*v/h1),
    )
    gradient = tuple(x/h0 for x in numerators)
    if not all(math.isfinite(x) for x in gradient):
        raise ArithmeticError("nonfinite envelope derivative")
    return gradient


def evaluate(values, observer=None):
    p = profile(values)
    _emit(observer, "envelope_begin", {"profile": asdict(p)})
    result = solve_profile(p, observer)
    gradient = observed_partials(p, result)
    report = {"profile": asdict(p), "value": result["value"],
              "gradient_fields": FIELDS, "gradient": gradient,
              "u": result["u"], "v": result["v"], "status": result["status"],
              "formal_envelope_gradient_certificate": False,
              "semantics": "reported-profile sensitivity; not task improvement"}
    _emit(observer, "envelope_complete", report)
    return {"value": result["value"], "gradient": gradient, "solution": result,
            "formal_envelope_gradient_certificate": False}
