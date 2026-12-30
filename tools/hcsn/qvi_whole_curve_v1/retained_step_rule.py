"""Exact scalar acceptance algebra, conditional on independently certified inputs."""
from fractions import Fraction as F


def choose_retained_step(a, curvature, epsilon_eff, radius, actual_step=None):
    """a=certified lower directional slope; curvature>=sup negative second slope.
    All inputs must be exact rational bounds for one already-certified full
    direction/region/objective. This routine does not certify that provenance,
    evaluate a policy, estimate a Hessian, or modify parameters.
    For a unit parameter direction, a=ghat dot u-e and curvature=L.
    For a declared C2 physical curve, use its true f'(0) lower bound and its
    full-curve f'' bound; do not label that result an operator Hessian.
    """
    a, curvature, epsilon_eff, radius = map(F, (a, curvature, epsilon_eff, radius))
    if curvature < 0 or epsilon_eff < 0:
        return {"status": "INVALID_BOUND_CONTRACT", "reason": "negative error or curvature upper bound"}
    if radius <= 0:
        return {"status": "NO_CERTIFIED_POSITIVE_STEP", "reason": "no positive certified domain radius"}
    if a <= 0:
        return {"status": "NO_CERTIFIED_POSITIVE_STEP", "reason": "nonpositive lower directional slope"}
    def lower(r):
        return a * r - curvature * r * r / 2 - epsilon_eff
    best = radius if curvature == 0 else min(a / curvature, radius)
    best_margin = lower(best)
    if best_margin <= 0:
        return {"status": "NO_CERTIFIED_POSITIVE_STEP", "best_step": best,
                "best_lower_margin": best_margin,
                "reason": "maximum of supplied quadratic lower bound is not strictly positive"}
    result = {"status": "POSITIVE_REAL_STEP_PROPOSED_NOT_APPLIED", "best_step": best,
              "best_lower_margin": best_margin, "radius": radius,
              "scope": "conditional exact scalar algebra; no parameter application or numerical certificate"}
    if actual_step is None:
        return result
    actual = F(actual_step)
    if not 0 < actual <= radius:
        return result | {"status": "ACTUAL_STEP_REJECTED", "actual_step": actual,
                         "reason": "actual represented step outside certified ray interval"}
    margin = lower(actual)
    return result | {
        "status": "ACTUAL_SCALAR_STEP_ACCEPTED_CONDITIONALLY" if margin > 0 else "ACTUAL_STEP_REJECTED",
        "actual_step": actual, "actual_lower_margin": margin,
        "actual_parameter_ray_identity": "must be verified separately after projection and rounding",
    }
