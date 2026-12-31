"""One finite coordinate edit, with a global finite-CTMC NDU remainder."""

from fractions import Fraction as F

from .model import LIMIT, count, weights
from .solver import RISK

SCALE = 1 << 31
KAPPA_PLUS_EPSILON = F(41, 40)


def candidate_weights(value, coordinate, delta, *, counters=None):
    """Preserve the declared rational input profile after a finite edit."""
    value = weights(value)
    changed = list(value)
    changed[coordinate] += delta
    count(counters, "candidate_profile_checks")
    try:
        return {"status": "accepted", "weights": weights(tuple(changed))}
    except (TypeError, ValueError) as exception:
        count(counters, "candidate_profile_rejections")
        return {"status": "profile_rejected", "coordinate": coordinate,
                "reason": str(exception)}


def propose(generator, duration, response, *, counters=None):
    """Select the largest proved gain among eight analytic coordinate proposals.

No edited-point forward, gradient descent or unknown-label fit is used here.
The supplied response intervals must belong to this exact generator/payoff.
"""
    count(counters, "proposal_attempts")
    origin = response.get("origin", {})
    if (origin.get("weights") != generator.weights
            or origin.get("external") != generator.external
            or origin.get("duration") != duration or origin.get("joint") is not True
            or origin.get("method") != "Q192_uniformization"
            or len(response["derivatives"]) != 8):
        raise ValueError("response must bind this exact joint generator and time")
    span = response["range"]
    candidates, rejections = [], []
    for k, derivative in enumerate(response["derivatives"]):
        count(counters, "coordinate_proposals")
        gradient = derivative["F"]
        if gradient.lo <= 0 <= gradient.hi:
            continue
        sign = 1 if gradient.lo > 0 else -1
        slope = gradient.lo if sign > 0 else -gradient.hi
        a, b = generator.a[k], generator.b[k]
        hessian = duration*b*(span/2+RISK*span*span/4)
        hessian += duration*duration*a*a*(span/2+RISK*span*span/2+RISK*span**4/16)
        room = LIMIT-sign*generator.weights[k]
        if room <= 0 or hessian <= 0:
            continue
        limit = min(room/2, slope/hessian)
        magnitude = F((limit.numerator*SCALE)//limit.denominator, SCALE)
        if magnitude <= 0:
            continue
        delta = sign*magnitude
        gain = slope*magnitude-hessian*magnitude*magnitude/2
        if gain <= 0:
            continue
        candidate = candidate_weights(generator.weights, k, delta, counters=counters)
        if candidate["status"] != "accepted":
            rejections.append(candidate)
            continue
        candidates.append({"coordinate": k, "weights": candidate["weights"], "delta": delta,
                           "F_gain_lower": gain, "U_gain_lower": gain/KAPPA_PLUS_EPSILON,
                           "hessian_upper": hessian, "gradient_interval": gradient})
    count(counters, "proposal_completed")
    if not candidates:
        return {"status": "no_change", "candidates": (), "profile_rejections": tuple(rejections)}
    selected = max(candidates, key=lambda row: (row["F_gain_lower"], -row["coordinate"]))
    return {"status": "accepted", "selected": selected, "candidates": tuple(candidates),
            "profile_rejections": tuple(rejections)}
