"""Bounded real sigmoid/tanh enclosures; no claim about Torch rounding.

Component only: a future caller must bind the original interval_math bytes,
reserve whole-block COUNTS, preserve failures, and provide the source/data/runtime
closure. This module is not a CLI or a replacement physical forward.
"""
import interval_math as im

G = 1 << 160
CUT = 160 * G
INPUT_BITS = 4096
INTERNAL_BITS = 16384
SIGMOID_TICKS = 222
TANH_TICKS = 226


def need(condition, code):
    if not condition:
        raise ValueError(code)


def checked(value, bits=INPUT_BITS):
    need(type(value) is im.Interval and type(value.lo) is type(value.hi) is int
         and value.lo <= value.hi, "original_grid_interval_type")
    need(max(abs(value.lo).bit_length(), abs(value.hi).bit_length()) <= bits,
         "bridge_interval_bit_profile")
    need(im.BITS == 160 and im.SCALE == G, "fixed_original_interval_grid")
    return value


def intersect(value, lower, upper):
    checked(value, INTERNAL_BITS)
    lo, hi = max(value.lo, lower), min(value.hi, upper)
    need(lo <= hi, "nonempty_proved_range_intersection")
    return im.Interval(lo, hi)


def sigmoid(value, checkpoint):
    """At most 222 original ticks; caller records partial COUNTS on failure."""
    need(callable(checkpoint), "bridge_checkpoint")
    checkpoint()
    checked(value)
    if value.hi <= -CUT:
        answer = im.Interval(0, 1)
    elif value.lo >= CUT:
        answer = im.Interval(G - 1, G)
    elif value.lo <= -CUT and value.hi >= CUT:
        answer = im.Interval(0, G)
    elif value.lo == value.hi == 0:
        answer = im.Interval(G // 2, G // 2)
    else:
        clipped = im.Interval(max(-CUT, value.lo), min(CUT, value.hi))
        exponent = (-clipped).over(8)
        need(-20 * G <= exponent.lo <= exponent.hi <= 20 * G,
             "strict_subdomain_of_original_exp")
        out = checked(im.exp(exponent), INTERNAL_BITS)
        need(out.lo > 0, "original_exp_positive_lower")
        for _ in range(3):
            out = checked(out * out, INTERNAL_BITS)
            need(out.lo >= 0, "nonnegative_range_extension_square")
        answer = im.ONE / (im.ONE + out)
        answer = im.Interval(0 if value.lo < -CUT else answer.lo,
                             G if value.hi > CUT else answer.hi)
        answer = intersect(answer, 0, G)
    checkpoint()
    return checked(answer)


def tanh(value, checkpoint):
    """2 sigmoid(2x)-1, bounded component, at most 226 original ticks."""
    checked(value, INPUT_BITS - 1)
    result = sigmoid(value.times(2), checkpoint).times(2) - im.ONE
    return checked(intersect(result, -G, G))


def square_unit(value):
    """Square of an interval known to be contained in [-1,1]."""
    checked(value)
    need(-G <= value.lo <= value.hi <= G, "unit_square_operand")
    return intersect(value * value, 0, G)


def tanh_derivative(hidden):
    return checked(intersect(im.ONE - square_unit(hidden), 0, G))


def loss_derivative(image, target):
    """Enclosure of 2(y-t)y(1-y); no derivative of a machine function."""
    checked(image); checked(target)
    need(0 <= image.lo <= image.hi <= G and 0 <= target.lo == target.hi <= G,
         "unit_image_and_exact_target")
    result = ((image - target) * image * (im.ONE - image)).times(2)
    bound = (8 * G + 26) // 27
    return checked(intersect(result, -bound, bound))
