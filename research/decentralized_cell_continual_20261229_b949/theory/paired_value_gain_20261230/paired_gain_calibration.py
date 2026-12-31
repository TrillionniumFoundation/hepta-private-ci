"""Exact bounded-sample intervals for paired NDU moment differences.

Coverage requires a fixed IID paired law conditional on the full pre-freeze
history, frozen candidates, fresh validation prefixes and one global failure
budget that is never reset. Same marginals or new IDs do not establish IID.
This module authenticates no sampling premise, permission or useful-work claim.
"""
from dataclasses import dataclass
from fractions import Fraction as F
from math import isqrt
from paired_value_gain import Interval, paired_backup_gain, net_gain, rational
from paired_moment_gain import paired_phi_gain

MAX_SAMPLES = 65536
MAX_INTEGER = (1 << 63) - 1


def _integer(value, maximum, name):
    if type(value) is not int or not 1 <= value <= maximum:
        raise ValueError(name + " must be a bounded positive integer")
    return value


def rational_radius(proposal, count, delta, precision=24):
    """Outward radius for a unit-width statistic, jointly over proposal/time."""
    _integer(proposal, MAX_INTEGER, "proposal")
    _integer(count, MAX_SAMPLES, "count")
    _integer(precision, 64, "precision")
    rational(delta)
    if not 0 < delta < 1 or max(delta.numerator.bit_length(), delta.denominator.bit_length()) > 128:
        raise ValueError("bounded exact failure probability required")
    ratio = F(6 * proposal * (proposal + 1) * count * (count + 1), 1) / delta
    exponent = max(0, ratio.numerator.bit_length() - ratio.denominator.bit_length())
    if ratio.denominator << exponent < ratio.numerator:
        exponent += 1
    # ratio <= 2**exponent and ln(2) < 7/10; no floating log or sqrt.
    square = F(7 * exponent, 20 * count)
    scale = 1 << precision
    numerator = square.numerator * scale * scale
    ceiling = (numerator + square.denominator - 1) // square.denominator
    root = isqrt(ceiling)
    if root * root < ceiling:
        root += 1
    return F(root, scale), exponent, square


def _clip(polygon, signed_distance):
    if not polygon:
        return []
    result = []
    previous = polygon[-1]
    before = signed_distance(previous)
    for current in polygon:
        after = signed_distance(current)
        if (before >= 0) != (after >= 0):
            fraction = before / (before - after)
            result.append(tuple(a + fraction * (b - a) for a, b in zip(previous, current)))
        if after >= 0:
            result.append(current)
        previous, before = current, after
    return list(dict.fromkeys(result))


def mean_square_difference(old_mean, mean_difference, magnitude):
    """Exact range of (mu0+d)**2-mu0**2 on the coherent mean polygon."""
    rational(magnitude)
    if magnitude <= 0:
        raise ValueError("positive magnitude required")
    old = old_mean.intersect(Interval(-magnitude, F(0)))
    change = mean_difference.intersect(Interval(-magnitude, magnitude))
    polygon = [(old.lo, change.lo), (old.hi, change.lo),
               (old.hi, change.hi), (old.lo, change.hi)]
    polygon = _clip(polygon, lambda p: p[0] + p[1] + magnitude)
    polygon = _clip(polygon, lambda p: -p[0] - p[1])
    if not polygon:
        raise ValueError("no coherent pair of bounded means")
    def value(point):
        x, y = point
        return 2 * x * y + y * y
    candidates = [value(point) for point in polygon]
    for first, last in zip(polygon, polygon[1:] + polygon[:1]):
        x, y = first
        dx, dy = last[0] - x, last[1] - y
        quadratic = 2 * dx * dy + dy * dy
        linear = 2 * (x * dy + y * dx + y * dy)
        if quadratic:
            position = -linear / (2 * quadratic)
            if 0 < position < 1:
                candidates.append(value((x + position * dx, y + position * dy)))
    return Interval(min(candidates), max(candidates))


def variance_difference(old_mean, mean_change, second_moment_change, magnitude):
    squares = mean_square_difference(old_mean, mean_change, magnitude)
    cap = magnitude * magnitude / 4
    return second_moment_change.subtract(squares).intersect(Interval(-cap, cap))


@dataclass(frozen=True)
class PairedMomentBounds:
    proposal: int
    sample_count: int
    global_failure_probability: F
    magnitude: F
    old_mean: Interval
    mean_difference: Interval
    second_moment_difference: Interval
    variance_difference: Interval
    unit_width_radius: F
    log2_ceiling: int
    radius_square_upper: F


def paired_moment_bounds(old, new, *, scale, magnitude_units, proposal, delta):
    """Bounded integer-grid pairs; names and IDs cannot authenticate freshness."""
    _integer(scale, 1 << 32, "scale")
    _integer(magnitude_units, MAX_INTEGER, "magnitude_units")
    if type(old) is not tuple or type(new) is not tuple or len(old) != len(new):
        raise ValueError("equal-length paired tuples required")
    count = _integer(len(old), MAX_SAMPLES, "count")
    radius, exponent, square = rational_radius(proposal, count, delta)
    total_old = total_change = total_squares = 0
    for left, right in zip(old, new):
        if (type(left) is not int or type(right) is not int
                or not -magnitude_units <= left <= 0
                or not -magnitude_units <= right <= 0):
            raise ValueError("bounded integer-grid observation required")
        total_old += left
        total_change += right - left
        total_squares += right * right - left * left
    magnitude = F(magnitude_units, scale)
    denominator = count * scale
    mean0 = F(total_old, denominator)
    change = F(total_change, denominator)
    squares = F(total_squares, count * scale * scale)
    old_interval = Interval(mean0 - magnitude * radius,
                            mean0 + magnitude * radius).intersect(Interval(-magnitude, F(0)))
    change_radius = 2 * magnitude * radius
    change_interval = Interval(change - change_radius, change + change_radius).intersect(
        Interval(-magnitude, magnitude))
    square_radius = 2 * magnitude * magnitude * radius
    square_interval = Interval(squares - square_radius, squares + square_radius).intersect(
        Interval(-magnitude * magnitude, magnitude * magnitude))
    return PairedMomentBounds(proposal, count, delta, magnitude, old_interval,
        change_interval, square_interval,
        variance_difference(old_interval, change_interval, square_interval, magnitude),
        radius, exponent, square)


def calibrated_backup_gain(bounds, profile, *, beta, old_fee, fee_difference, root_cost_difference):
    """Centered Phi=mu-beta*(sqrt(1+variance)-1), then signed clip and root cost."""
    if profile.magnitude != bounds.magnitude or old_fee.lo < 0:
        raise ValueError("same NDU magnitude and nonnegative old fee required")
    phi = paired_phi_gain(bounds.mean_difference, bounds.variance_difference,
                         magnitude=bounds.magnitude, beta=beta)
    maximum_old_penalty = beta * bounds.magnitude * bounds.magnitude / 8
    old_argument = Interval(bounds.old_mean.lo - maximum_old_penalty - old_fee.hi,
                            bounds.old_mean.hi - old_fee.lo)
    return net_gain(paired_backup_gain(old_argument, phi.subtract(fee_difference), profile),
                    root_cost_difference)
