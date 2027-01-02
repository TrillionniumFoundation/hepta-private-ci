"""Finite exact-arithmetic contract for a separated-model control head.

This is a research reference. It has no IO, model loading, owner or action port.
scaled_z means sqrt(2D) * Z, never an observed posterior or a task gradient.
"""
from fractions import Fraction as Q


def posterior_box_action(*, scaled_z, posterior_gradient, posterior, drift_gap,
                         energy_scale, caps, active, constraint="independent_boxes"):
    if constraint != "independent_boxes":
        raise ValueError("a shared constraint requires its own optimizer")
    if type(posterior) is not Q or not 0 <= posterior <= 1:
        raise ValueError("posterior must be a rational probability")
    if type(posterior_gradient) is not Q:
        raise ValueError("posterior derivative is missing")
    if type(energy_scale) is not Q or energy_scale <= 0:
        raise ValueError("positive energy scale required")
    if not 1 <= len(scaled_z) <= 4:
        raise ValueError("finite reference extent")
    if not (len(scaled_z) == len(drift_gap) == len(caps) == len(active)):
        raise ValueError("coordinate extent mismatch")
    if any(type(x) is not Q for seq in (scaled_z, drift_gap, caps) for x in seq):
        raise ValueError("rational coordinates required")
    if any(x < 0 for x in caps) or any(type(x) is not bool for x in active):
        raise ValueError("invalid action domain")
    q = posterior * (1 - posterior)
    return tuple(
        min(cap, max(-cap, -(z + q * gap * posterior_gradient) / energy_scale))
        if enabled else Q(0)
        for z, gap, cap, enabled in zip(scaled_z, drift_gap, caps, active)
    )
