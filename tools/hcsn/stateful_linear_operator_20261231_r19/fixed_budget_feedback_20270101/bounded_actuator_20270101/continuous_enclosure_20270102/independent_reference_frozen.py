"""Independent first-passage/constant-control references for bounded HCSN.
Only mpmath and the standard library are imported. No candidate/R19 helper.
horizon below is active time; physical_window retains initial refractory wait.
These are high-precision numerical values, not interval error certificates.
"""
from fractions import Fraction
import math
from mpmath import mp


def _scalar(ctx, value):
    if type(value) not in (int, float, str, Fraction):
        raise ValueError("builtin finite scalar or Fraction required")
    if isinstance(value, str) and len(value) > 256:
        raise ValueError("scalar text too long")
    try:
        if isinstance(value, Fraction):
            out = ctx.mpf(value.numerator) / value.denominator
        elif type(value) is float:
            n, d = value.as_integer_ratio()
            out = ctx.mpf(n) / d
        else:
            out = ctx.mpf(value)
    except (ValueError, OverflowError) as exc:
        raise ValueError("finite scalar required") from exc
    if not ctx.isfinite(out):
        raise ValueError("finite scalar required")
    return out


def _law(beta, diffusion, horizon, start, control, dps):
    if type(dps) is not int or not 40 <= dps <= 150:
        raise ValueError("integer dps in [40,150] required")
    ctx = mp.clone()
    ctx.dps = dps + 24
    original = (beta, diffusion, horizon, start, control)
    b, diffusion, t, x, u = [_scalar(ctx, v) for v in original]
    if diffusion <= 0 or t < 0 or x <= 0:
        raise ValueError("D>0, horizon>=0 and start>0 required")
    if t == 0:
        z, one = ctx.mpf(0), ctx.mpf(1)
        return ctx, (b, diffusion, t, x, u), dict(
            probability=z, survival=one, active_time=z, hit_time_moment=z,
            density=z, probability_x=z, probability_xx=z, probability_drift=z)
    d = b-u
    guard = 24
    for ratio in (abs(d)*ctx.sqrt(t/diffusion), x/ctx.sqrt(diffusion*t)):
        if 0 < ratio < 1:
            guard = max(guard, 24 + int(ctx.ceil(-ctx.log10(ratio))))
    if guard > 512:
        raise ArithmeticError("cancellation guard exceeds 512 digits")
    ctx.dps = dps + guard
    b, diffusion, t, x, u = [_scalar(ctx, v) for v in original]
    d = b-u
    sigma = ctx.sqrt(2*diffusion*t)
    z, w = (d*t-x)/sigma, (-d*t-x)/sigma
    phi = ctx.exp(-z*z/2)/ctx.sqrt(2*ctx.pi)
    a = ctx.erfc(-z/ctx.sqrt(2))/2
    image = ctx.exp(d*x/diffusion)*ctx.erfc(-w/ctx.sqrt(2))/2
    probability = a+image
    survival = ctx.erfc(z/ctx.sqrt(2))/2-image
    first = d*image/diffusion-2*phi/sigma
    second = ((d/diffusion)**2*image-d*phi/(diffusion*sigma)
              -2*z*phi/(sigma*sigma))
    moment = (2*x*t*phi/sigma-x*x*a/diffusion if d == 0
              else x*(a-image)/d)
    active = t*survival+moment
    if (not 0 < probability <= 1 or not 0 < survival <= 1 or first >= 0
            or not 0 < active <= t or moment <= 0
            or abs(probability+survival-1) > ctx.power(10, -dps)):
        raise ArithmeticError("positive first-passage quantity unresolved")
    return ctx, (b, diffusion, t, x, u), dict(
        probability=probability, survival=survival, active_time=active,
        hit_time_moment=moment, density=x*phi/(t*sigma),
        probability_x=first, probability_xx=second,
        probability_drift=x*image/diffusion)


def _pack(ctx, values, dps):
    result = {name: float(value) for name, value in values.items()}
    if any(not math.isfinite(value) for value in result.values()):
        raise ArithmeticError("binary64 convenience output not representable")
    result["decimal_strings"] = {
        name: ctx.nstr(value, dps) for name, value in values.items()}
    result["decimal_precision"] = dps
    result["working_guard_digits"] = ctx.dps-dps
    return result


def constant_reference(beta, diffusion, horizon, start, control, temperature,
                       hit_cost, dual, *, dps=80, risk_flags=(0, 1)):
    """E[c*1_hit + integral lambda*u^2/(4D)] and its fixed-dual value.

    probability is hit probability. overflow_probability incorporates current
    resource flags; a constant already-overflow penalty must not change feedback.
    """
    if (type(risk_flags) not in (list, tuple) or len(risk_flags) != 2
            or any(type(v) is not int for v in risk_flags)
            or tuple(risk_flags) not in ((0, 0), (0, 1), (1, 1))):
        raise ValueError("two monotone integer binary flags required")
    ctx, physical, law = _law(beta, diffusion, horizon, start, control, dps)
    _, diffusion, _, _, u = physical
    temperature, cost, dual = [_scalar(ctx, v) for v in (temperature, hit_cost, dual)]
    if temperature <= 0 or dual < 0:
        raise ValueError("positive temperature and nonnegative dual required")
    energy = temperature*u*u*law["active_time"]/(4*diffusion)
    q = risk_flags[0]+(risk_flags[1]-risk_flags[0])*law["probability"]
    original = cost*law["probability"]+energy
    values = dict(law, energy=energy, original_value=original,
                  penalized_value=original+dual*q, overflow_probability=q)
    return _pack(ctx, values, dps)


def risk_floor(beta, diffusion, horizon, start, bound, *, dps=80):
    """Exact-real minimum first-hit risk; constant u=+bound attains it."""
    ctx, physical, law = _law(beta, diffusion, horizon, start, bound, dps)
    if physical[4] < 0:
        raise ValueError("nonnegative actuator bound required")
    return _pack(ctx, law, dps)


def free_action_reference(beta, diffusion, horizon, start, temperature, event_cost,
                          *, dps=80):
    """Unbounded event-cost field. This is not the bounded optimum."""
    ctx, physical, law = _law(beta, diffusion, horizon, start, 0, dps)
    _, diffusion, t, _, _ = physical
    temperature, cost = [_scalar(ctx, v) for v in (temperature, event_cost)]
    if temperature <= 0:
        raise ValueError("positive temperature required")
    ratio, change = ctx.exp(-cost/temperature), ctx.expm1(-cost/temperature)
    h = law["survival"]+ratio*law["probability"]
    value = -temperature*ctx.log(h) if cost and t else ctx.mpf(0)
    first = -temperature*change*law["probability_x"]/h
    return _pack(ctx, dict(value=value, probability=ratio*law["probability"]/h,
                           value_x=first,
                           probability_x=ratio*law["probability_x"]/h**2,
                           action=2*diffusion*change*law["probability_x"]/h), dps)


def clip_limit_action(beta, diffusion, horizon, start, bound, *, dps=80):
    """Infinite-dual clipped-free limit, not the bounded-risk floor control."""
    ctx, physical, law = _law(beta, diffusion, horizon, start, 0, dps)
    diffusion, bound = physical[1], _scalar(ctx, bound)
    if bound < 0:
        raise ValueError("nonnegative actuator bound required")
    raw = -2*diffusion*law["probability_x"]/law["survival"]
    return _pack(ctx, dict(action=min(bound, max(ctx.mpf(0), raw)),
                           unclipped_survival_action=raw), dps)


def killed_density(beta, diffusion, horizon, start, control, target, *, dps=80):
    """Constant-control killed Gaussian, independently implemented."""
    ctx, physical, _ = _law(beta, diffusion, horizon, start, control, dps)
    b, diffusion, t, x, u = physical
    y = _scalar(ctx, target)
    if t <= 0 or y < 0:
        raise ValueError("positive horizon and nonnegative target required")
    density = ctx.mpf(0)
    if y:
        density = ctx.exp(-(y-x+(b-u)*t)**2/(4*diffusion*t))
        density *= -ctx.expm1(-x*y/(diffusion*t))/ctx.sqrt(4*ctx.pi*diffusion*t)
    return _pack(ctx, dict(density=density), dps)


def physical_window(horizon, start, reset, refractory, *, kind="active"):
    """Exact clocks; start is distance for active, age for refractory.

    This adapter, unlike the raw first-hit formula, rejects a multi-event horizon.
    Fractions in the result preserve the supplied binary64/decimal clock values.
    """
    values = (horizon, start, reset, refractory)
    if any(type(v) not in (int, float, str, Fraction) for v in values):
        raise ValueError("finite exactly-convertible physical scalars required")
    try:
        t, x, reset, h = map(Fraction, values)
    except (ValueError, OverflowError, ZeroDivisionError) as exc:
        raise ValueError("finite physical scalars required") from exc
    if t < 0 or h <= 0 or reset <= 0 or t > h:
        raise ValueError("single-event adapter requires 0<=horizon<=refractory")
    if kind == "active":
        if x <= 0:
            raise ValueError("positive active distance required")
        return dict(active_time=t, start=x, wait=Fraction(0), atom=None)
    if kind != "refractory" or not 0 <= x < h:
        raise ValueError("refractory age must be in [0,h)")
    wait = h-x
    atom = (dict(kind="refractory", coordinate=x+t) if t < wait
            else dict(kind="active", coordinate=reset) if t == wait else None)
    return dict(active_time=max(Fraction(0), t-wait), start=reset,
                wait=min(t, wait), atom=atom)


def far_field_reference(beta, diffusion, horizon, start, far_boundary, bound,
                        temperature, event_cost, *, dps=80):
    """Continuous half-line tails only; no grid or binary64 discretization bound."""
    ctx, physical, _ = _law(beta, diffusion, horizon, start, 0, dps)
    _, diffusion_mp, t, x, _ = physical
    far, bound_mp, lam, cost = [
        _scalar(ctx, v) for v in (far_boundary, bound, temperature, event_cost)]
    if far <= x or bound_mp < 0 or lam <= 0:
        raise ValueError("L>start, bound>=0, temperature>0 required")
    upward = Fraction(bound)-Fraction(beta)
    inward = Fraction(beta)+Fraction(bound)
    distance = Fraction(far_boundary)-Fraction(start)
    _, _, exit_law = _law(upward, diffusion, horizon, distance, 0, dps)
    _, _, return_law = _law(inward, diffusion, horizon, far_boundary, 0, dps)
    leaving, returning = exit_law["probability"], return_law["probability"]
    return _pack(ctx, dict(
        upper_exit_probability_bound=leaving,
        return_probability_bound=returning,
        value_boundary_comparison_bound=abs(cost)*returning,
        optimal_value_tail_bound=abs(cost)*leaving*returning,
        same_policy_risk_tail_bound=leaving*returning,
        bounded_extension_cost_tail_bound=leaving*(
            lam*bound_mp*bound_mp*t/(4*diffusion_mp)+abs(cost)*returning)), dps)
