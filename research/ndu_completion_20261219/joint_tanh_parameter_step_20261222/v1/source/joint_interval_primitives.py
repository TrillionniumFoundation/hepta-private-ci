"""Outward primitive enclosures for the original seven-parameter finite NDU."""
from dataclasses import dataclass
from fractions import Fraction
from math import isqrt

import interval_math as im

DIMENSION = 7
COUNTS = {}
MIN_DENOMINATOR = Fraction(8419, 10000)
TARGET_BITS_BY_BUDGET = {1: 120, 2: 112, 3: 104}
MAX_ROOT_ITERATIONS = 192


def need(ok, label):
    if not ok:
        raise ValueError(label)


def tick(name, amount=1):
    COUNTS[name] = COUNTS.get(name, 0) + amount


def point(value):
    if type(value) is im.Interval:
        return value
    if type(value) is int:
        return im.Interval.ratio(value)
    if type(value) is float:
        return im.Interval.binary64(value)
    if type(value) is Fraction:
        return im.Interval.fraction(value)
    raise TypeError("explicit_exact_or_binary64_constant_required")


def square(value):
    tick("square_calls")
    products = (value.lo * value.lo, value.hi * value.hi)
    low = 0 if value.lo <= 0 <= value.hi else min(products) // im.SCALE
    return im.Interval(low, im.ceil_div(max(products), im.SCALE))


def sqrt_interval(value):
    tick("integer_sqrt_calls")
    need(value.lo >= 0, "nonnegative_square_root_domain")
    low = isqrt(value.lo * im.SCALE)
    high = isqrt(value.hi * im.SCALE)
    if high * high < value.hi * im.SCALE:
        high += 1
    return im.Interval(low, high)


def tanh_interval(value):
    tick("tanh_interval_calls")
    exponential = im.exp(value.times(2))
    return (exponential - im.ONE) / (exponential + im.ONE)


def sigmoid_interval(value):
    tick("sigmoid_interval_calls")
    return im.ONE / (im.ONE + im.exp(-value))


@dataclass(frozen=True, slots=True)
class Jet:
    value: im.Interval
    gradient: tuple

    def __post_init__(self):
        need(type(self.value) is im.Interval and type(self.gradient) is tuple
             and len(self.gradient) == DIMENSION
             and all(type(g) is im.Interval for g in self.gradient), "seven_component_interval_jet")

    @classmethod
    def constant(cls, value):
        return cls(point(value), (im.ZERO,) * DIMENSION)

    @classmethod
    def variable(cls, value, index):
        need(type(index) is int and 0 <= index < DIMENSION, "parameter_index")
        return cls(point(value), tuple(im.ONE if i == index else im.ZERO for i in range(DIMENSION)))

    def __add__(self, other):
        return Jet(self.value + other.value,
                   tuple(a + b for a, b in zip(self.gradient, other.gradient)))

    def __neg__(self):
        return Jet(-self.value, tuple(-g for g in self.gradient))

    def __sub__(self, other):
        return self + (-other)

    def __mul__(self, other):
        return Jet(self.value * other.value,
                   tuple(a * other.value + self.value * b
                         for a, b in zip(self.gradient, other.gradient)))

    def __truediv__(self, other):
        need(other.value.lo > 0, "positive_jet_divisor")
        denominator = square(other.value)
        return Jet(self.value / other.value,
                   tuple((a * other.value - self.value * b) / denominator
                         for a, b in zip(self.gradient, other.gradient)))

    def record(self):
        return {"value": self.value.record(), "gradient": [g.record() for g in self.gradient]}


def tanh(value):
    out = tanh_interval(value.value)
    factor = im.ONE - square(out)
    return Jet(out, tuple(factor * g for g in value.gradient))


def sigmoid(value):
    out = sigmoid_interval(value.value)
    factor = out * (im.ONE - out)
    return Jet(out, tuple(factor * g for g in value.gradient))


def sqrt(value):
    need(value.value.lo > 0, "positive_differentiable_square_root")
    out = sqrt_interval(value.value)
    denominator = out.times(2)
    return Jet(out, tuple(g / denominator for g in value.gradient))


def within(value, lower, upper, name):
    need(value.lower() >= lower and value.upper() <= upper, "declared_domain:" + name)


def root_enclosure(mean, noise, duration, alpha, beta, additive, target_bits):
    tick("implicit_root_calls")
    need(type(target_bits) is int and target_bits in TARGET_BITS_BY_BUDGET.values(), "fixed_root_width_plan")
    need(duration.lower() > 0 and 1 - duration.upper() * alpha.absolute().upper()
         >= MIN_DENOMINATOR, "root_uniform_monotonicity_domain")
    offset = duration * (alpha.absolute() + beta.absolute() + additive.absolute())
    lo, hi = (mean - offset).lo, (mean + offset).hi
    tolerance = 1 << (im.BITS - target_bits)
    noise_tanh = tanh_interval(noise)
    iterations = 0
    for iteration in range(MAX_ROOT_ITERATIONS):
        if hi - lo <= tolerance:
            break
        mid = (lo + hi) // 2
        middle = im.Interval(mid, mid)
        residual = middle - mean - duration * (alpha * tanh_interval(middle)
                                               + beta * noise_tanh + additive)
        old = (lo, hi)
        if residual.lo > 0:
            hi = min(hi, mid)
        elif residual.hi < 0:
            lo = max(lo, mid)
        else:
            left_radius = im.ceil_div(max(residual.hi, 0) * 10000, 8419)
            right_radius = im.ceil_div(max(-residual.lo, 0) * 10000, 8419)
            lo, hi = max(lo, mid - left_radius), min(hi, mid + right_radius)
        tick("implicit_root_iterations")
        iterations = iteration + 1
        need(lo <= hi, "nonempty_root_enclosure")
        need((lo, hi) != old or hi - lo <= tolerance, "fixed_precision_root_unresolved")
    need(hi - lo <= tolerance, "fixed_root_iteration_limit")
    return im.Interval(lo, hi), iterations


def event(v_plus, v_minus, probability, duration_value, alpha, beta, additive, remaining_budget):
    """h is fixed per action; all seven parameter dependencies use the same Jet."""
    tick("event_calls")
    need(type(remaining_budget) is int and remaining_budget in TARGET_BITS_BY_BUDGET, "original_finite_budget")
    duration = point(duration_value)
    within(duration, Fraction(29, 100), Fraction(51, 100), "duration")
    within(probability.value, Fraction(7, 50), Fraction(43, 50), "probability")
    within(alpha.value, Fraction(-31, 100), Fraction(31, 100), "alpha")
    within(beta.value, Fraction(-13, 100), Fraction(13, 100), "beta")
    within(additive.value, Fraction(-1, 25), Fraction(1, 25), "additive")
    within(v_plus.value, Fraction(-5, 4), Fraction(9, 4), "child_plus")
    within(v_minus.value, Fraction(-5, 4), Fraction(9, 4), "child_minus")
    one, h = Jet.constant(1), Jet.constant(duration)
    mean = probability * v_plus + (one - probability) * v_minus
    noise = sqrt(probability * (one - probability) / h) * (v_plus - v_minus)
    y, iterations = root_enclosure(mean.value, noise.value, duration, alpha.value,
                                  beta.value, additive.value, TARGET_BITS_BY_BUDGET[remaining_budget])
    ty, tz = tanh_interval(y), tanh_interval(noise.value)
    fy = im.ONE - duration * alpha.value * (im.ONE - square(ty))
    need(fy.lower() >= MIN_DENOMINATOR, "uniform_implicit_denominator")
    gradients = []
    for i in range(DIMENSION):
        direct = alpha.gradient[i] * ty + beta.gradient[i] * tz
        direct = direct + beta.value * (im.ONE - square(tz)) * noise.gradient[i] + additive.gradient[i]
        gradients.append((mean.gradient[i] + duration * direct) / fy)
    tick("implicit_gradient_components", DIMENSION)
    output = Jet(y, tuple(gradients))
    evidence = {"iterations": iterations, "target_bits": TARGET_BITS_BY_BUDGET[remaining_budget],
                "root": y.record(), "denominator": fy.record(), "noise": noise.value.record()}
    return output, evidence
