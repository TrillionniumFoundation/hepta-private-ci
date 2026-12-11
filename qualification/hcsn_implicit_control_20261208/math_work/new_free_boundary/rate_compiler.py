"""Direct intrinsic-cost compilation from a tonic firing-rate target.

Only the positive-gap, negative-drift stationary regime is admitted. The
continuous first-passage mean is g/(-mu), followed by exactly delay refractory.
"""
from dataclasses import replace
import math

from model import Solution


def stationary_rate(solution):
    p = solution.contract
    if solution.regime == "release_into_stopping_region":
        return 1/p.delay
    if p.drift >= 0:
        return 0.
    return 1/(p.delay+solution.gap/(-p.drift))


def compile_rate(contract, target_rate):
    if not math.isfinite(target_rate) or target_rate <= 0:
        raise ValueError("A strictly positive finite rate target is required")
    if contract.drift >= 0:
        raise ValueError("Positive-gap tonic compilation requires strictly negative drift")
    gap = (-contract.drift)*(1/target_rate-contract.delay)
    if gap <= 0:
        raise ValueError("Rate target reaches or exceeds the refractory ceiling")
    template = Solution(contract)
    boundary = contract.reset_level-gap
    cost = template.cost_for_boundary(boundary)
    compiled = Solution(replace(contract, reset_cost=cost))
    if compiled.regime != "positive_reset_gap":
        raise ArithmeticError("Compiled rate target did not retain a positive active gap")
    return {"contract": compiled.contract, "solution": compiled,
            "target_rate": target_rate, "achieved_rate": stationary_rate(compiled),
            "compiled_cost": cost, "target_boundary": boundary,
            "boundary_residual": compiled.boundary-boundary}
