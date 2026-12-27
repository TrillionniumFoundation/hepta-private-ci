"""Explicit fixed-rate optimizer arms for the preregistered T5 comparison."""
import math
from types import MappingProxyType

from native_updates import S

EXPECTED = {
    "raw": {"normalization": "none", "learning_rate_q32": S // 16},
    "l2_normalized": {"normalization": "aggregate_gradient_l2", "learning_rate_q32": S // 64},
}


def native_protocol(protocol, optimizer):
    config = protocol["optimizers"][optimizer]
    if config != EXPECTED.get(optimizer):
        raise ValueError("Optimizer differs from the frozen arm")
    selected = dict(protocol)
    selected["learning_rate_q32"] = config["learning_rate_q32"]
    selected["selected_optimizer"] = optimizer
    return MappingProxyType(selected)


def controlled_gradient(gradient, optimizer):
    if optimizer not in EXPECTED or len(gradient) != 2:
        raise ValueError("Unknown optimizer or gradient dimension")
    if not all(math.isfinite(x) for x in gradient):
        raise ValueError("Nonfinite aggregate gradient")
    norm = math.hypot(*gradient)
    if optimizer == "raw":
        return list(gradient), norm
    if norm == 0:
        return [0.0, 0.0], norm
    return [x / norm for x in gradient], norm


def unclamped_ascent_q32(value, learning_rate):
    # The first multiplication by -S negates the rounded minimization input;
    # the last multiplication by S is exact in this bounded input domain.
    product = -round(-value * S) * learning_rate
    magnitude = abs(product) // S
    return -magnitude if product < 0 else magnitude


def require_equal_step(delta_q32, rate, tolerance, zero_gradient):
    target = 0 if zero_gradient else rate
    lower = max(0, target - tolerance) if target else 0
    upper = target + tolerance if target else 0
    squared = sum(x * x for x in delta_q32)
    if not lower * lower <= squared <= upper * upper:
        raise AssertionError("Actual integer step violates the equal-length interval")
