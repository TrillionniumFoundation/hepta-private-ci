"""Closed-form ridge trust-region proposals for a frozen Laya final row.

This module never imports Torch, differentiates a network, chooses validation
examples, or certifies an emitted F32 program. The actual model and original
parent-anchored norm gate must independently check every serialized proposal.
"""
from __future__ import annotations
import math
import time
import numpy as np

MAX_ROWS = 256
MAX_COLUMNS = 768
RIDGE = 1e-6
RADIUS_RESERVE = 1e-4
MAX_BRACKET_STEPS = 80
BISECTION_STEPS = 80

def finite_array(value, ndim):
    a = np.asarray(value, dtype=np.float64)
    if a.ndim != ndim or not np.isfinite(a).all():
        raise ValueError("finite exact-rank input required")
    return a

def trust_region_ridge(design, target, radius, *, ridge=RIDGE):
    """min .5||D delta-r||^2 + ridge/2||delta||^2, ||delta|| <= radius.

    The one SVD and scalar secular equation solve a strictly convex quadratic
    in ideal arithmetic. Report numerical KKT residuals; never claim an exact
    F32 or global neural optimum. The zero radius has its own singleton case.
    Exhausting the fixed scalar budget does not waive active-constraint checks.
    """
    started, cpu = time.monotonic(), time.process_time()
    d, r = finite_array(design, 2), finite_array(target, 1)
    if not 1 <= d.shape[0] <= MAX_ROWS or not 1 <= d.shape[1] <= MAX_COLUMNS or r.shape != d.shape[:1]:
        raise ValueError("fixed design shape bounds")
    if not math.isfinite(radius) or radius < 0 or not math.isfinite(ridge) or ridge <= 0:
        raise ValueError("positive ridge and nonnegative finite radius")

    def checked(value):
        if not np.isfinite(value).all():
            raise ArithmeticError("nonfinite numerical evidence")
        return value

    def checked_norm(value):
        return float(checked(np.linalg.norm(value)))

    if radius == 0:
        delta = np.zeros(d.shape[1], dtype=np.float64)
        residual_squared = float(checked(r @ r))
        return delta, dict(status="SINGLETON_ZERO_RADIUS", svd_calls=0,
            scalar_bracket_steps=0, scalar_bisection_steps=0,
            radius=radius, ridge=ridge, displacement_norm=0.0,
            residual_squared=residual_squared, multiplier=None,
            neural_derivatives=0, optimizer_steps=0,
            cpu_seconds=time.process_time()-cpu, wall_seconds=time.monotonic()-started)
    u, s, vt = np.linalg.svd(d, full_matrices=False)
    checked(u); checked(s); checked(vt)
    cross = checked(u.T @ r)
    numerator = checked(s * cross)
    diagonal = checked(s*s + ridge)
    rhs_norm = checked_norm(checked(d.T @ r))

    def point(lam):
        denominator = checked(diagonal + lam)
        return checked(vt.T @ checked(numerator / denominator))

    delta = point(0.0); norm = checked_norm(delta)
    bracket = bisect = 0
    lower = upper = 0.0
    if norm > radius:
        upper = max(ridge, float(checked(rhs_norm/radius)))
        if upper <= 0:
            raise ArithmeticError("finite secular upper bracket")
        while checked_norm(point(upper)) > radius:
            upper *= 2; bracket += 1
            if bracket > MAX_BRACKET_STEPS or not math.isfinite(upper):
                raise ArithmeticError("secular bracket bound")
        for _ in range(BISECTION_STEPS):
            middle = float(checked(lower + (upper-lower)/2))
            if middle in (lower, upper):
                break
            if checked_norm(point(middle)) > radius:
                lower = middle
            else:
                upper = middle
            bisect += 1
        delta = point(upper)
    lam = upper
    norm = checked_norm(delta)
    residual = checked(d @ delta-r)
    regularizer = float(checked(ridge+lam))
    stationarity = checked(d.T @ residual+regularizer*delta)
    scale = max(1.0, rhs_norm, float(checked(regularizer*norm)))
    kkt = float(checked(checked_norm(stationarity)/scale))
    displacement_squared = float(checked(delta @ delta))
    radius_squared = float(checked(radius*radius))
    residual_squared = float(checked(residual @ residual))
    objective = float(checked((residual_squared+ridge*displacement_squared)/2))
    complementarity = float(checked(abs(lam*(displacement_squared-radius_squared))))
    active_error = complementarity_relative = 0.0
    if lam > 0:
        active_error = float(checked(abs(norm/radius-1.0)))
        complementarity_scale = float(checked(lam*radius_squared))
        if complementarity_scale <= 0:
            raise ArithmeticError("unrepresentable active complementarity evidence")
        complementarity_relative = float(checked(complementarity/complementarity_scale))
        if active_error > 2e-8 or complementarity_relative > 2e-8:
            raise ArithmeticError("active sphere or complementarity validation failed")
    if norm > radius*(1+2e-12) or kkt > 2e-8:
        raise ArithmeticError("numerical KKT or primal validation failed")
    return delta, dict(status="NUMERICAL_KKT_CHECKED_NOT_EXACT_F32", svd_calls=1,
        scalar_bracket_steps=bracket, scalar_bisection_steps=bisect,
        radius=radius, ridge=ridge, displacement_norm=norm,
        residual_squared=residual_squared, regularized_objective=objective,
        multiplier=lam, stationarity_relative_l2=kkt,
        complementarity_abs=complementarity,
        complementarity_relative=complementarity_relative,
        active_constraint_checked=lam > 0,
        active_radius_relative_error=active_error,
        neural_derivatives=0, optimizer_steps=0,
        cpu_seconds=time.process_time()-cpu, wall_seconds=time.monotonic()-started)

def label_design(features, labels, parent_row):
    """One declared target: centered one-hot scores of amplitude one."""
    g = finite_array(features, 3); parent = finite_array(parent_row, 1)
    y = np.asarray(labels)
    if g.shape != (32,7,768) or parent.shape != (768,) or y.shape != (32,) or y.dtype.kind not in "iu" or ((y<0)|(y>=7)).any():
        raise ValueError("original32 seven-class final-row design")
    centered = g-g.mean(axis=1,keepdims=True)
    target = np.eye(7,dtype=np.float64)[y]-1.0/7.0
    d = centered.reshape(224,768)
    r = target.reshape(224)-d @ parent
    return d, r

def remaining_last_row_radius(norm_report, *, layer_limit=.005, global_limit=.0025):
    """Consume every unchanged module's displacement from the ORIGINAL parent."""
    layers = norm_report["layers"]
    if set(layers) != {"scorer.1","scorer.3","act_head.2"}:
        raise ValueError("three original effective-weight layers required")
    if norm_report.get("within_profile") is not True:
        raise ValueError("incumbent must pass its original parent-anchored gate")
    values = []
    for name, row in layers.items():
        den, num = float(row["base_squared"]), float(row["delta_squared"])
        if not math.isfinite(den) or den <= 0 or not math.isfinite(num) or num < 0:
            raise ValueError("finite nonzero original parent norm")
        values.append((name,den,num))
    total = sum(den for _,den,_ in values)
    other = sum(num for name,_,num in values if name != "scorer.3")
    last = next(den for name,den,_ in values if name == "scorer.3")
    squared = min(layer_limit*layer_limit*last, global_limit*global_limit*total-other)
    if squared <= 0:
        raise ValueError("no residual final-row radius")
    return math.sqrt(squared)*(1-RADIUS_RESERVE), dict(
        parent_anchor_unchanged=True, global_parent_norm_squared=total,
        other_layers_delta_squared=other, raw_radius_squared=squared,
        relative_radius_reserve=RADIUS_RESERVE,
        final_emitted_F32_gate_still_required=True)

def frozen_prior(labels):
    y=np.asarray(labels)
    if y.shape!=(32,) or y.dtype.kind not in "iu" or ((y<0)|(y>=7)).any():
        raise ValueError("train-only prior requires original32 labels")
    return (np.bincount(y,minlength=7).astype(np.float64)+1)/(len(y)+7)

def metrics(probabilities, labels):
    p=finite_array(probabilities,2); y=np.asarray(labels)
    if p.shape[1]!=7 or y.shape!=p.shape[:1] or y.dtype.kind not in "iu" or ((y<0)|(y>=7)).any() or (p<0).any() or (p>1).any() or np.max(np.abs(p.sum(1)-1))>1e-5:
        raise ValueError("seven-class metric input")
    selected=p[np.arange(len(y)),y]
    nll=-np.log(np.maximum(selected,np.finfo(np.float64).tiny))
    brier=((p-np.eye(7)[y])**2).sum(1)
    return dict(rows=len(y),mean_nll=float(nll.mean()),mean_brier=float(brier.mean()),
        correct=int((p.argmax(1)==y).sum()),nll_by_row=nll.tolist(),
        brier_by_row=brier.tolist(),argmax=p.argmax(1).tolist())
