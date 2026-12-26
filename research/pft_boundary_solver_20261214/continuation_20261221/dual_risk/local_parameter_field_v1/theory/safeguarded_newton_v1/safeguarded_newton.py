"""Bounded safeguarded Newton for the frozen convex coefficient problem.
Ordinary binary64 diagnostics, not directed error bounds. No model or I/O.
"""
import math
import time
import numpy as np
from scipy.special import expit

INNER_LIMIT = 64
OUTER_LIMIT = 64
DOUBLING_LIMIT = 64
INNER_RESIDUAL = 1e-12


def _real_vector(value, name):
    raw = np.asarray(value)
    if np.iscomplexobj(raw):
        raise ValueError(name + " must be real")
    out = np.asarray(raw, dtype=np.float64)
    if out.ndim != 1 or not out.size or not np.all(np.isfinite(out)):
        raise ValueError(name + " must be a nonempty finite vector")
    return out


def _sigmoid(x):
    return expit(x)


def assess(b, s, d, alpha, multiplier):
    """Same b-coordinate quality gates as the published comparison."""
    z = s - d * b
    p = _sigmoid(z)
    loss = float(np.sum(np.logaddexp(0.0, z)))
    energy = .5 * float(np.dot(b, b))
    residual = b - multiplier * d * p
    lower = energy + multiplier * (loss-alpha) - .5 * float(residual @ residual)
    gap = energy-lower
    relative = gap / max(abs(energy), 1e-30)
    finite = bool(np.all(np.isfinite(b)) and all(math.isfinite(v) for v in
                  (loss, energy, lower, gap, relative, multiplier)))
    minimum = float(np.min(b))
    stationarity = float(np.max(np.abs(residual)))
    checks = {
        "loss_violation_within_numerical_comparison_tolerance": loss-alpha <= 1e-10,
        "coordinates_nonnegative_within_numerical_comparison_tolerance": minimum >= -1e-12,
        "stationarity_small": stationarity <= 1e-7,
        "relative_gap_small": -1e-10 <= relative <= 1e-6,
    }
    strict = bool(finite and loss <= alpha)
    quality = bool(finite and all(checks.values()))
    return {
        "finite": finite, "loss": loss, "loss_minus_alpha": loss-alpha,
        "energy": energy, "minimum_coordinate": minimum,
        "stationarity_inf": stationarity, "multiplier": multiplier,
        "floating_dual_lower": lower, "floating_primal_dual_gap": gap,
        "floating_relative_gap": relative, "strict_loss_feasible": strict,
        "quality_pass": quality, "accepted": bool(strict and quality),
        "path_probability": math.exp(-loss) if finite else None, "checks": checks,
    }


def _inner(lam, s, d, limit, counters):
    """Numerically bracket each unique b-lam*d*sigmoid(s-d*b) root."""
    high = lam * d
    if not np.all(np.isfinite(high)):
        raise ArithmeticError("inner_bracket_overflow")
    low = np.zeros_like(d)
    b = np.minimum(np.maximum(s / d, 0.0), high)
    for iteration in range(limit):
        p = _sigmoid(s-d*b)
        g = b-lam*d*p
        counters["inner_vector_evaluations"] += 1
        counters["inner_scalar_evaluations"] += int(b.size)
        if not np.all(np.isfinite(g)):
            raise ArithmeticError("nonfinite_inner_residual")
        active = np.abs(g) > INNER_RESIDUAL
        if not np.any(active):
            return b, p, g
        high = np.where(active & (g > 0), np.minimum(high,b), high)
        low = np.where(active & (g < 0), np.maximum(low,b), low)
        derivative = 1.0+lam*d*d*p*(1.0-p)
        proposed = b-g/derivative
        use_newton = (active & np.isfinite(proposed) &
                      (proposed > low) & (proposed < high))
        if iteration % 3 == 2:
            use_newton[:] = False
        midpoint = low + .5*(high-low)
        next_b = np.where(active, np.where(use_newton,proposed,midpoint), b)
        counters["inner_newton_coordinate_steps"] += int(np.sum(use_newton))
        counters["inner_bisection_coordinate_steps"] += int(np.sum(active & ~use_newton))
        if np.array_equal(next_b,b):
            raise ArithmeticError("inner_stagnation_before_residual_gate")
        b = next_b
    raise ArithmeticError("inner_iteration_limit")


def solve(s, q, alpha, *, max_inner=INNER_LIMIT, max_outer=OUTER_LIMIT,
          max_doublings=DOUBLING_LIMIT):
    """Return a diagnostic solution; never mutate or install a FIELD.
    Limit overrides may only reduce the published resource caps.
    """
    start = time.perf_counter()
    s = _real_vector(s,"s")
    q = _real_vector(q,"q")
    if s.shape != q.shape or np.any(q <= 0):
        raise ValueError("q must match s and be strictly positive")
    if np.iscomplexobj(alpha) or not math.isfinite(float(alpha)):
        raise ValueError("alpha must be a finite real scalar")
    alpha = float(alpha)
    limits = [(max_inner,INNER_LIMIT,1),(max_outer,OUTER_LIMIT,0),
              (max_doublings,DOUBLING_LIMIT,0)]
    if any(type(v) is not int or not lo <= v <= cap for v,cap,lo in limits):
        raise ValueError("resource limits must be integers within fixed caps")
    d = np.sqrt(q)
    counters = {name:0 for name in (
        "inner_vector_evaluations","inner_scalar_evaluations",
        "inner_newton_coordinate_steps","inner_bisection_coordinate_steps",
        "lambda_attempts","lambda_evaluations","bracket_evaluations","outer_evaluations",
        "outer_newton_proposals","outer_bisection_proposals","outer_feasible_side_proposals",
        "outer_ambiguous_residual_intervals","assessment_evaluations")}
    best = None
    last = None
    bracket = [0.0,None]

    def finish(point, status):
        okay = bool(point is not None and point["assessment"]["accepted"])
        return {
            "accepted":okay, "status":status, "failure":None if okay else status,
            "assessment":None if point is None else point["assessment"],
            "scaled_coefficients_b":None if point is None else point["b"].tolist(),
            "amplitudes":None if point is None else (d*point["b"]).tolist(),
            "lambda_bracket":bracket, "counters":dict(counters),
            "boundary_derivative":None if point is None else point.get("derivative"),
            "root_loss_error_diagnostic":None if point is None else point.get("root_loss_error_diagnostic"),
            "elapsed_seconds":time.perf_counter()-start,
            "autograd_gradient_calls":0,"backbone_evaluations":0,
            "model_parameter_writes":0,
            "arithmetic_scope":"Ordinary F64; residual interval is not an outward-rounded enclosure.",
        }

    if alpha <= 0:
        return finish(None,"nonpositive_alpha_has_no_finite_solution")
    zero = np.zeros_like(d)
    initial = assess(zero,s,d,alpha,0.0)
    counters["assessment_evaluations"] += 1
    if initial["accepted"]:
        return finish({"b":zero,"assessment":initial},"zero_solution")

    def evaluate(lam):
        nonlocal best,last
        counters["lambda_attempts"] += 1
        b,p,g = _inner(lam,s,d,max_inner,counters)
        counters["lambda_evaluations"] += 1
        assessment = assess(b,s,d,alpha,lam)
        counters["assessment_evaluations"] += 1
        if not assessment["finite"]:
            raise ArithmeticError("nonfinite_assessment")
        denominator = 1.0+lam*d*d*p*(1.0-p)
        derivative = -float(np.sum(d*d*p*p/denominator))
        # Exact-arithmetic bound follows from g' >= 1 and |dL/db_i| <= d_i.
        # Ordinary F64 evaluation is a diagnostic, not an interval proof.
        loss_error = float(np.sum(d*np.abs(g)))
        if not math.isfinite(derivative) or not math.isfinite(loss_error):
            raise ArithmeticError("nonfinite_outer_diagnostic")
        point = {"b":b,"assessment":assessment,"derivative":derivative,
                 "root_loss_error_diagnostic":loss_error}
        last = point
        if assessment["strict_loss_feasible"]:
            if best is None or assessment["energy"] < best["assessment"]["energy"]:
                best = point
        return point

    try:
        with np.errstate(over="raise",invalid="raise",divide="raise"):
            high = 1.0
            for doubling in range(max_doublings+1):
                point = evaluate(high)
                counters["bracket_evaluations"] += 1
                if point["assessment"]["accepted"]:
                    bracket[1] = high
                    return finish(point,"accepted_during_bracketing")
                if (point["assessment"]["loss"]+
                        point["root_loss_error_diagnostic"] <= alpha):
                    break
                if doubling == max_doublings:
                    return finish(best or last,"lambda_bracket_limit")
                high *= 2.0
            low = 0.0
            bracket[:] = [low,high]
            lam = low+.5*(high-low)
            for iteration in range(max_outer):
                point = evaluate(lam)
                counters["outer_evaluations"] += 1
                aa = point["assessment"]
                if aa["accepted"]:
                    return finish(point,"accepted_outer_point")
                error = point["root_loss_error_diagnostic"]
                ambiguous = False
                if aa["loss"]+error <= alpha:
                    high = lam
                elif aa["loss"]-error > alpha:
                    low = lam
                else:
                    ambiguous = True
                    counters["outer_ambiguous_residual_intervals"] += 1
                bracket[:] = [low,high]
                midpoint = low+.5*(high-low)
                derivative = point["derivative"]
                proposal = math.nan
                if derivative < 0:
                    proposal = lam-(aa["loss"]-alpha)/derivative
                if ambiguous and not aa["strict_loss_feasible"]:
                    # Do not assign a sign to an unresolved inner error band.
                    # Move towards the retained feasible high endpoint instead.
                    proposal = lam+.5*(high-lam)
                use_proposal = (iteration % 3 != 2 and math.isfinite(proposal)
                              and low < proposal < high and proposal != lam)
                if use_proposal:
                    next_lam = proposal
                    key = ("outer_feasible_side_proposals" if ambiguous and
                           not aa["strict_loss_feasible"] else "outer_newton_proposals")
                    counters[key] += 1
                else:
                    next_lam = midpoint
                    counters["outer_bisection_proposals"] += 1
                if not low < next_lam < high or next_lam == lam:
                    return finish(best or last,"outer_stagnation")
                lam = next_lam
            return finish(best or last,"outer_iteration_limit")
    except (ArithmeticError,OverflowError) as exc:
        return finish(best or last,str(exc))
