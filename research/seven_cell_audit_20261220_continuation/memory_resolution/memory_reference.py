"""Independent rational state solve and integer enclosing gap bounds."""

import math
from fractions import Fraction


def require(condition, message):
    if not condition:
        raise ValueError(message)


def rounded(value):
    return (2 * value.numerator + value.denominator) // (2 * value.denominator)


def solve(states, ticks, damping, rotation):
    # Solve in physical units; the native implementation uses integer products.
    scale = 1 << 24
    delta = Fraction(ticks, 256)
    a = 1 + delta * Fraction(damping, 256)
    b = delta * Fraction(rotation, 256)
    determinant = a * a + b * b
    answer = []
    for x, y in states:
        px, py = Fraction(x, scale), Fraction(y, scale)
        answer.append(
            [
                rounded(scale * (a * px - b * py) / determinant),
                rounded(scale * (b * px + a * py) / determinant),
            ]
        )
    return answer


def factors(ticks, damping, rotation, fraction_bits):
    a, b = 65536 + ticks * damping, ticks * rotation
    denominator = a * a + b * b
    scale = 1 << fraction_bits
    low = math.isqrt((scale * scale * 65536 * 65536) // denominator)
    high = low + 1
    require(
        low * low * denominator
        <= scale * scale * 65536 * 65536
        < high * high * denominator
        and high < scale,
        "strict outward q enclosure",
    )
    return low, high, scale


def next_bounds(lower, upper, low, high, scale):
    # Bounds are in integer state-coordinate units, with fixed K denominator.
    error = 3 * scale // 2
    return (
        max(0, low * lower // scale - error),
        (high * upper + scale - 1) // scale + error,
    )


def describe(ticks, damping, rotation, step):
    delta, lam, omega = ticks / 256, damping / 256, rotation / 256
    a, b = 1 + delta * lam, delta * omega
    denominator = a * a + b * b
    q = 1 / math.sqrt(denominator)
    angle = math.atan2(b, a)
    elapsed = step * delta
    be_radius, ode_radius = q**step, math.exp(-lam * elapsed)
    return {
        "elapsed": elapsed,
        "unquantized_be_radius_binary64": be_radius,
        "continuous_radius_binary64": ode_radius,
        "unquantized_be_x_binary64": be_radius * math.cos(step * angle),
        "unquantized_be_y_binary64": be_radius * math.sin(step * angle),
        "continuous_x_binary64": ode_radius * math.cos(omega * elapsed),
        "continuous_y_binary64": ode_radius * math.sin(omega * elapsed),
        "effective_damping_binary64": math.log(denominator) / (2 * delta),
        "effective_rotation_binary64": angle / delta,
    }
