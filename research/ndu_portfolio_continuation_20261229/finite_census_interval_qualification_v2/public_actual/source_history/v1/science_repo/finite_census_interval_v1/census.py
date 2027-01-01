"""Finite recorded-score census bounds; no policy selection or data access."""
from fractions import Fraction
from .interval_fixed import (
    SCALE, Interval, ZERO, ONE, add, sub, neg, mul, scale,
    divide_integer, point, rational, square, sqrt_bounds, intersect, integer,
)
from .elementary import inverse

PAYOFF_BOX = Interval(-SCALE, 0)
VARIANCE_BOX = Interval(0, SCALE // 4)
FEE_LIMIT = rational(1, 32)

class MissingCosts(ValueError):
    pass

def _unit_loss(value):
    if not isinstance(value, Interval) or value.lo < 0 or value.hi > SCALE:
        raise ValueError("recorded loss interval within [0,1] required")
    return value

def payoff(image_loss, video_losses, count):
    """Image score must represent actual delivery; missing outputs need valid intervals."""
    _unit_loss(image_loss)
    if type(count) is not int or count not in range(5) or len(video_losses) != 4:
        raise ValueError("four future targets and emitted count in 0..4 required")
    for value in video_losses:
        _unit_loss(value)
    video = rational(4 - count)
    for value in video_losses[:count]:
        video = add(video, value)
    result = neg(add(divide_integer(image_loss, 2), divide_integer(video, 8)))
    return intersect(result, PAYOFF_BOX)

def moments(payoffs, weights):
    """Weights are exact rational pairs; never renormalize successful captures."""
    if not 1 <= len(payoffs) <= 30 or len(payoffs) != len(weights):
        raise ValueError("one through thirty fixed weighted captures required")
    exact_weights = []
    for numerator, denominator in weights:
        integer(numerator)
        integer(denominator)
        if numerator < 0 or denominator <= 0:
            raise ValueError("nonnegative exact rational weight required")
        exact_weights.append(Fraction(numerator, denominator))
    if sum(exact_weights, Fraction(0)) != 1:
        raise ValueError("fixed weights must sum to one exactly")
    mean, second = ZERO, ZERO
    for value, weight in zip(payoffs, exact_weights):
        if (not isinstance(value, Interval) or value.lo < -SCALE or value.hi > 0):
            raise ValueError("payoff support [-1,0] required")
        w = rational(weight.numerator, weight.denominator)
        mean = add(mean, mul(w, value))
        second = add(second, mul(w, square(value)))
    mean = intersect(mean, PAYOFF_BOX)
    second = intersect(second, Interval(0, SCALE))
    mean_square = square(mean)
    variance = Interval(max(0, second.lo - mean_square.hi),
                        min(SCALE // 4, second.hi - mean_square.lo))
    return {"mean": mean, "second_moment": second, "variance": variance}

def risk_backup(mean, variance):
    if mean.lo < -SCALE or mean.hi > 0 or variance.lo < 0 or variance.hi > SCALE // 4:
        raise ValueError("bounded census moments required")
    penalty = mul(rational(1, 10), sub(sqrt_bounds(add(ONE, variance)), ONE))
    return sub(mean, penalty)

def deterministic_fees(generation_fees, setup_fee, conditional_deterministic):
    if conditional_deterministic is not True:
        raise MissingCosts("random fees require the joint causal information recursion")
    if setup_fee is None or any(x is None for x in generation_fees):
        raise MissingCosts("unknown host or failure costs remain unknown")
    if len(generation_fees) != 8:
        raise ValueError("eight generation fees required")
    for fee in [*generation_fees, setup_fee]:
        if not isinstance(fee, Interval) or fee.lo < 0 or fee.hi > FEE_LIMIT.lo:
            raise ValueError("fixed nonnegative fee intervals at most 1/32 required")

def value(moment_bounds, generation_fees, setup_fee, *, conditional_deterministic):
    """Eight generation inverses and one setup inverse; terminal risk charged once."""
    deterministic_fees(generation_fees, setup_fee, conditional_deterministic)
    utility = inverse(sub(risk_backup(moment_bounds["mean"], moment_bounds["variance"]),
                          generation_fees[7]))
    for index in range(6, -1, -1):
        utility = inverse(sub(utility, generation_fees[index]))
    return inverse(sub(utility, setup_fee))

def regret(values, selected_index):
    """Post-seal finite-catalog regret enclosure for an already recorded choice."""
    if (not 1 <= len(values) <= 15 or type(selected_index) is not int
            or not 0 <= selected_index < len(values)):
        raise ValueError("recorded choice in a common finite catalog required")
    if any(not isinstance(x, Interval) for x in values):
        raise TypeError("utility intervals required")
    chosen = values[selected_index]
    return Interval(max(0, max(x.lo for x in values) - chosen.hi),
                    max(0, max(x.hi for x in values) - chosen.lo))

def record_moments(bounds):
    return {name: interval.record() for name, interval in bounds.items()}
