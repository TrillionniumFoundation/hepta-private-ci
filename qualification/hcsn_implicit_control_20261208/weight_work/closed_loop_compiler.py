"""Direct compiler for a contracting implicit dual-value neuron controller.

The compiled parameters are the affine input drive and the two feedback gains
of u = U*tanh((d(x) + w_C rho Cbar(u) + w_J rho Jbar(u))/U).
The value fields come from the actual reset generator; their target-control
values make the weight constraints linear. A weighted l1 gain constraint
enforces a supplied *global analytic* derivative bound, not a grid test.

The finite active-set enumeration solves a small convex projection by linear
algebra only. It does not acquire target controls, alter an encoder, or claim
that a finite set of targets specifies arbitrary new tasks.
"""
from __future__ import annotations

from dataclasses import dataclass
from itertools import product
import numpy as np


@dataclass(frozen=True)
class CompiledController:
    parameters: np.ndarray
    maximum_preactivation_residual: float
    contraction_bound: float
    minimum_delta_l2: float
    design_rank: int
    active_constraints: tuple[int, ...]
    inspected_systems: int
    requested_contraction_budget: float
    optimization_contraction_budget: float


class CompilationRefused(ValueError):
    pass


def _finite(name, value):
    out = np.asarray(value, dtype=float)
    if not np.isfinite(out).all():
        raise CompilationRefused(f"{name} must be finite")
    return out


def target_preactivation(controls, limit):
    u = _finite("target controls", controls)
    if not np.isfinite(limit) or limit <= 0 or np.any(abs(u) >= limit):
        raise CompilationRefused("Targets must be strictly inside the control range")
    return limit*np.arctanh(u/limit)


def compile_controller(design, preactivation, original, call_bound, event_bound,
                       maximum_contraction=.8, maximum_delta_l2=np.inf,
                       equality_tolerance=2e-10):
    """Minimum Euclidean change under exact rows and global gain admissibility.

    Last two columns of design must be rho Cbar(target_u), rho Jbar(target_u).
    All earlier columns define the permitted input drive, including an optional
    intercept. Supplied global bounds are binding mathematical prerequisites;
    this generic solver cannot establish their provenance.

    The l1 ball on the last two gains is the union of four sign polytopes. In
    each, there are three inequalities. Enumerating their eight active sets
    includes the optimal projection. At most 32 least-squares systems are used.
    The floating-point solve uses an explicitly reported, slightly smaller
    budget. A final strict check enforces the caller's requested budget, so a
    returned candidate is accepted by a controller using that same budget.
    This does not clip gains or silently break the target equations. The
    minimum-change statement applies to the reported optimization budget;
    numerical refusal is not an infeasibility proof for the outer budget.
    """
    a = _finite("design", design)
    t = _finite("preactivation", preactivation)
    theta0 = _finite("original", original)
    if a.ndim != 2 or a.shape[1] < 2 or a.shape[0] < 1:
        raise CompilationRefused("Expected nonempty design with two feedback columns")
    if t.shape != (a.shape[0],) or theta0.shape != (a.shape[1],):
        raise CompilationRefused("Shape mismatch")
    constants = _finite("bounds", [call_bound,event_bound,maximum_contraction,equality_tolerance])
    if min(constants[0],constants[1],constants[3]) <= 0 or not 0 <= maximum_contraction < 1:
        raise CompilationRefused("Positive derivative bounds/tolerance and contraction < 1 required")
    if np.isnan(maximum_delta_l2) or maximum_delta_l2 < 0:
        raise CompilationRefused("Invalid trust budget")
    # An absolute tolerance is used in preactivation units after field scaling.
    # No high target magnitude is permitted to hide a bad small row.
    best = None
    inspected = 0
    d = a.shape[1]
    margin = 64*np.finfo(float).eps*max(1.,maximum_contraction)
    optimization_budget = max(0.,maximum_contraction-margin)
    for sign_c, sign_j in product((-1.,1.), repeat=2):
        inequalities = np.zeros((3,d))
        inequalities[0,-2] = -sign_c
        inequalities[1,-1] = -sign_j
        inequalities[2,-2:] = (sign_c*call_bound,sign_j*event_bound)
        upper = np.array([0.,0.,optimization_budget])
        for mask in product((False,True), repeat=3):
            ids = tuple(i for i,active in enumerate(mask) if active)
            c = np.vstack([a, inequalities[list(ids)]]) if ids else a
            b = np.r_[t,upper[list(ids)]] if ids else t
            inspected += 1
            try:
                with np.errstate(over='raise',invalid='raise',divide='raise'):
                    rhs=b-c@theta0
                    delta,_,_,_ = np.linalg.lstsq(c,rhs,rcond=1e-12)
                    theta = theta0+delta
            except (FloatingPointError,np.linalg.LinAlgError):
                continue
            if not np.isfinite(theta).all():
                continue
            with np.errstate(over='ignore',invalid='ignore'):
                residual = float(np.max(abs(a@theta-t)))
                violation = float(np.max(inequalities@theta-upper))
            # Outward margins are numerical, not interval-arithmetic bounds.
            if not np.isfinite([residual,violation]).all() or residual > equality_tolerance or violation > equality_tolerance:
                continue
            actual_gain_bound=float(call_bound*abs(theta[-2])+event_bound*abs(theta[-1]))
            if actual_gain_bound>maximum_contraction or actual_gain_bound>=1:
                continue
            norm = float(np.hypot.reduce(theta-theta0))
            if not np.isfinite(norm):
                continue
            if best is None or norm < best[0]:
                best=(norm,theta,residual,ids)
    if best is None:
        raise CompilationRefused("Target rows incompatible with contraction domain")
    norm,theta,residual,ids=best
    gain_bound = float(call_bound*abs(theta[-2])+event_bound*abs(theta[-1]))
    if gain_bound >= 1 or gain_bound > maximum_contraction:
        raise CompilationRefused("Contraction not numerically resolved")
    if norm > maximum_delta_l2:
        raise CompilationRefused("The resolved minimum-change candidate exceeds the trust budget")
    theta.flags.writeable=False
    return CompiledController(theta,residual,gain_bound,norm,int(np.linalg.matrix_rank(a)),ids,inspected,
                              float(maximum_contraction),float(optimization_budget))


def fixed_point_error_bound(preactivation_residual, contraction):
    if not np.isfinite([preactivation_residual,contraction]).all() or preactivation_residual<0 or not 0<=contraction<1:
        raise ValueError("Invalid perturbation bound")
    return float(preactivation_residual/(1-contraction))
