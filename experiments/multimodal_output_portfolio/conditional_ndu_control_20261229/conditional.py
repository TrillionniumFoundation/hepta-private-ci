"""A bounded, fixed-profile controller; no learned decoder or action enumeration."""
import math
import time

import numpy as np
from scipy.optimize import brentq

from ..residual_controller_20261229.policy_residual import (
    PolicyBatch, Profile, support, symmetric_gradient, symmetric_policy,
)


def target_total(alpha, cost):
    """Unique target total for the scalar quadratic loss minus linear cost."""
    if not (math.isfinite(alpha) and 0 < alpha < math.log(2)
            and math.isfinite(cost) and cost >= 0):
        raise ValueError("finite concavity-profile alpha and nonnegative cost required")
    denominator = -math.expm1(-alpha)
    if cost == 0:
        return 1.
    if cost >= 2*alpha/denominator:
        return 0.
    c = math.exp(-alpha)
    z = (c+math.hypot(c, math.sqrt(2*cost/alpha)*denominator))/2
    return float(np.clip(-math.log1p(z-1)/alpha, 0, 1))


class ConditionalController:
    def __init__(self, profile):
        if ((profile.dt, profile.discount, profile.utility_curvature, profile.risk_weight)
                != (.5, .4, .15, .3) or profile.noise_profile != "complete"
                or not .2 <= profile.deadline_probability <= .8):
            raise ValueError("fixed complete-risk driver and deadline in [.2,.8] required")
        self.profile = profile
        self.model = PolicyBatch([profile])
        self.target = target_total(51*profile.budget/160, profile.service_cost*profile.budget)
        self.cache, self.trace = {}, []

    def late_share(self, u):
        if not math.isfinite(u) or not 0 <= u <= .25:
            raise ValueError("early per-coordinate share must lie in [0,1/4]")
        v = max(0., min(self.target-u, 1-4*u))
        if self.target >= 1-3*u:
            return v, "carry", -4.
        if self.target <= u:
            return v, "zero_late", 0.
        return v, "interior", -1.

    def point(self, u):
        u = float(u)
        if u not in self.cache:
            v, face, dv = self.late_share(u)
            q = symmetric_policy(np.array([u, v]))
            result = self.model.evaluate(q[None])
            gu, gv = symmetric_gradient(result["gradient"])[0]
            row = dict(u=u, v=v, face=face, value=float(result["value"][0]),
                derivative=float(gu+gv*dv), partial_u=float(gu), partial_v=float(gv),
                observed_gap=float(result["observed_root_budgeted_gap"][0]))
            self.trace.append(row)
            self.cache[u] = (q, result, row)
        return self.cache[u]


def solve(profile, warm_u=None):
    """Exact-face endpoints or one bracketed derivative root, then a full gap."""
    if warm_u is not None and (not math.isfinite(warm_u) or not 0 <= warm_u <= .25):
        raise ValueError("warm start must be a feasible early share")
    started = time.perf_counter(); controller = ConditionalController(profile)
    left, right = 0., .25
    dl, dr = controller.point(left)[2]["derivative"], controller.point(right)[2]["derivative"]
    iterations = 0
    if dl <= 0:
        u, choice = left, "lower_endpoint"
    elif dr >= 0:
        u, choice = right, "upper_endpoint"
    else:
        if warm_u is not None:
            if left < warm_u < right:
                derivative = controller.point(warm_u)[2]["derivative"]
                if derivative >= 0:
                    left = float(warm_u)
                else:
                    right = float(warm_u)
        if controller.point(left)[2]["derivative"] == 0:
            u, choice = left, "warm_root"
        else:
            u, info = brentq(lambda x: controller.point(x)[2]["derivative"], left, right,
                            xtol=2e-13, rtol=8*np.finfo(float).eps, maxiter=60, full_output=True)
            if not info.converged:
                raise ArithmeticError("conditional derivative root did not converge")
            iterations, choice = int(info.iterations), "interior_root"
    q, result, row = controller.point(u)
    return dict(q=q, result=result, summary=dict(row, target=controller.target, choice=choice,
        iterations=iterations, policy_evaluations=len(controller.cache),
        elapsed_seconds=time.perf_counter()-started,
        observed_gap_target_passed=row["observed_gap"] <= 1e-8,
        root_residual=float(result["root_residual"][0]), late_residual=float(result["late_residual"][0])),
        trace=controller.trace)


def residual_parts(q, gradient):
    """Observed full support decomposition; symmetric face terms kept unclipped."""
    q, gradient = np.asarray(q), np.asarray(gradient)
    if q.shape != (5, 4) or gradient.shape != (5, 4):
        raise ValueError("one complete policy and gradient required")
    u, v = float(q[0, 0]), float(q[1, 0]); unused = 1-4*u-v
    gu, gv = symmetric_gradient(gradient[None])[0]
    linear_support, _ = support(gradient)
    early_dot = float(np.sum(q[0]*gradient[0])); late_dot = float(np.sum(q[1:]*gradient[1:]))
    vertex = int(np.argmax([0., gu/4, gv]))
    if vertex == 0:
        components = dict(early=-gu*u, late=-gv*v)
    elif vertex == 1:
        components = dict(unused=gu*unused/4, late=(gu/4-gv)*v)
    else:
        components = dict(unused=gv*unused, early=(4*gv-gu)*u)
    return dict(support=float(linear_support), early_dot=early_dot, late_dot=late_dot,
        gap=float(linear_support-early_dot-late_dot), early=u, carry=1-4*u, late=v, unused=unused,
        partial_u=float(gu), partial_v=float(gv), supporting_vertex=("idle", "early", "late")[vertex],
        face_components={k:float(x) for k,x in components.items()},
        symmetric_support_error=float(abs(linear_support-max(0., gu/4, gv))),
        policy_symmetry_error=float(abs(q-symmetric_policy(np.array([u, v]))).max()))
