"""Categorical recursive utility with a smooth, basis-invariant risk driver.

This is a finite-event reference, not a neural decoder or a continuous-limit
claim. Returned continuation derivatives are adjoint weights, not probabilities.
"""

from dataclasses import dataclass
import math

import numpy as np


@dataclass(frozen=True)
class Step:
    value: float
    probabilities: np.ndarray
    mean: float
    variance: float
    normalized_variance: float
    continuation_gradient: np.ndarray
    logit_gradient: np.ndarray
    parameter_gradient: dict
    denominator: float
    denominator_margin: float
    comparison_margin: float
    residual: float
    residual_error_indicator: float
    iterations: int


def implicit_residual(value, base, feedback):
    """Avoid subtracting y and tanh(y) near a critically flat root."""
    if abs(value) < .001:
        square = value * value
        remainder = value * square * (1 / 3 + square * (
            -2 / 15 + square * (17 / 315 + square * (-62 / 2835))))
    else:
        remainder = value - math.tanh(value)
    return (1 - feedback) * value + feedback * remainder - base


def categorical_step(values, logits, *, duration, alpha, beta, constant,
                     value_bounds):
    """Solve y = E[v] + h * (alpha*tanh(y) - beta*s/(1+s) + constant).

    s = Var_p(v)/h, p = softmax(logits). The declared interval admits the whole
    continuation domain, not only this root: h*abs(alpha)<1 and
    2*beta*(upper-lower)<1 imply uniqueness and comparison. Gradients include
    probability normalization and duration-dependent innovation normalization.
    Numerical residuals are float diagnostics, not interval-arithmetic bounds.
    """
    values = np.asarray(values, dtype=np.float64)
    logits = np.asarray(logits, dtype=np.float64)
    if (values.ndim != 1 or logits.shape != values.shape
            or not 2 <= values.size <= 65536
            or not np.isfinite(values).all() or not np.isfinite(logits).all()):
        raise ValueError("finite equally sized categorical vectors required")
    low, high = value_bounds
    scalars = (duration, alpha, beta, constant, low, high, high - low)
    if not all(math.isfinite(float(x)) for x in scalars):
        raise ValueError("finite parameters and continuation interval required")
    if duration <= 0 or beta < 0 or low > high:
        raise ValueError("invalid duration, risk coefficient or interval")
    if np.any(values < low) or np.any(values > high):
        raise ValueError("continuation outside its declared admission interval")
    denominator_margin = 1 - duration * abs(alpha)
    comparison_margin = 1 - 2 * (beta * (high - low))
    if (not math.isfinite(denominator_margin)
            or not math.isfinite(comparison_margin)
            or denominator_margin <= 0 or comparison_margin <= 0):
        raise ValueError("global uniqueness or comparison admission failed")

    with np.errstate(over="ignore", under="ignore", invalid="ignore"):
        mass = np.exp(logits - np.max(logits))
    probabilities = mass / math.fsum(mass)
    if not np.isfinite(probabilities).all() or np.any(probabilities <= 0):
        raise ValueError("softmax support lost at float64 precision")
    mean = math.fsum(probabilities * values)
    centered = values - mean
    variance = math.fsum(probabilities * centered * centered)
    normalized = variance / duration
    if not math.isfinite(normalized):
        raise ValueError("innovation variance exceeds float64 range")
    saturation = normalized / (1 + normalized)
    inverse_square = (1 / (1 + normalized)) ** 2
    base = mean + duration * (constant - beta * saturation)
    radius = duration * abs(alpha)
    left, right = base - radius, base + radius
    if not all(math.isfinite(x) for x in (base, left, right)):
        raise ValueError("implicit root bracket exceeds float64 range")
    iterations = 0
    value = base
    for iterations in range(1, 129):
        value = left + (right - left) / 2
        residual = implicit_residual(value, base, duration * alpha)
        if abs(residual) / denominator_margin <= 8e-15 * max(1., abs(value)):
            break
        if value == left or value == right:
            raise ArithmeticError("float64 bracket exhausted before conditioned accuracy")
        if residual > 0:
            right = value
        else:
            left = value
    else:
        raise ArithmeticError("implicit scalar root did not converge")

    tangent = math.tanh(value)
    denominator = (1 - duration * alpha) + duration * alpha * tangent * tangent
    continuation = probabilities * (1 - 2 * (beta * centered) * inverse_square)
    continuation /= denominator
    # Multiply by beta before squaring large centered values. Admission bounds
    # beta*abs(centered), while centered**2 itself need not fit in float64.
    scaled = centered / (1 + normalized)
    risk_logit = (beta * scaled) * scaled
    risk_logit -= ((beta * variance) / (1 + normalized)) / (1 + normalized)
    logit = probabilities * (centered - risk_logit)
    logit /= denominator
    driver = alpha * tangent - beta * saturation + constant
    derivatives = {
        "duration": (driver + (beta * saturation) / (1 + normalized)) / denominator,
        "alpha": duration * tangent / denominator,
        "beta": -duration * saturation / denominator,
        "constant": duration / denominator,
    }
    residual = implicit_residual(value, base, duration * alpha)
    if (not np.isfinite(continuation).all() or not np.isfinite(logit).all()
            or not all(math.isfinite(x) for x in derivatives.values())
            or not math.isfinite(residual)):
        raise ArithmeticError("returned derivative exceeds float64 range")
    return Step(value, probabilities, mean, variance, normalized,
                continuation, logit, derivatives, denominator,
                denominator_margin, comparison_margin, residual,
                abs(residual) / denominator_margin, iterations)
