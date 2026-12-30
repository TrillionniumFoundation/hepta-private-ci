"""Private exact finite-support gate after original child and moment validation.

This tests existence of some probabilities, never the unknown true probabilities.
It does not replace the supplied MomentBox or the original outward enclosure.
"""
from .types import EmptyMomentSet, MAX_CHILDREN


def require_child_moment_compatibility(domain, child_critics, attempt):
    """Accept only a nonempty moment-box intersection with the finite critic hull.

    domain and the critic values must come from prepare_moments and skeleton.
    The return is a mathematical feasible point, not calibration or authority.
    """
    attempt.tick("finite_support_actions")
    if type(child_critics) is not tuple or not 1 <= len(child_critics) <= MAX_CHILDREN:
        raise ValueError("one to eight validated child critics required")
    points = []
    for value in child_critics:
        attempt.tick("finite_support_points")
        points.append(value)
    points = sorted(set(points))
    first, last = points[0], points[-1]
    witness = None
    if len(points) == 1:
        second = first * first
        if domain.a <= first <= domain.b and domain.c2 <= second <= domain.d2:
            witness = first, second
    else:
        slope = first + last
        if slope >= 0:
            raise ArithmeticError("validated distinct critics in [-4,0] required")
        mean = min(domain.b, last, (domain.c2 + first * last) / slope)
        if mean >= max(domain.a, first):
            for left, right in zip(points, points[1:]):
                attempt.tick("finite_support_segments")
                if left <= mean <= right:
                    lower = (left + right) * mean - left * right
                    if lower <= domain.d2:
                        witness = mean, max(domain.c2, lower)
                    break
            else:
                raise ArithmeticError("feasible mean escaped the finite support intervals")
    attempt.checkpoint()
    if witness is None:
        raise EmptyMomentSet("moment rectangle misses the finite child critic hull")
    return witness
