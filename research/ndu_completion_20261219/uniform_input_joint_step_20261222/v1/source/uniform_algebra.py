"""Wide-input enclosures of the original finite implicit NDU; source only."""
from fractions import Fraction as F
import interval_math as im
import joint_interval_primitives as jp

ROOT_ROUNDS = 48
COUNTS = {}


def need(ok, label):
    if not ok:
        raise ValueError(label)


def tick(name, n=1):
    COUNTS[name] = COUNTS.get(name, 0) + n


def exact(value):
    if type(value) is float:
        return F.from_float(value)
    if type(value) in (int, F):
        return F(value)
    raise TypeError("exact_or_saved_binary64")


def box(lower, upper):
    lower, upper = exact(lower), exact(upper)
    need(lower <= upper, "ordered_exact_endpoints")
    return im.Interval(im.Interval.fraction(lower).lo, im.Interval.fraction(upper).hi)


def point(value):
    return jp.point(value)


def tanh_range(value):
    # Monotone endpoint extension, intersected with its proved analytic range.
    low = jp.tanh_interval(im.Interval(value.lo, value.lo))
    high = low if value.lo == value.hi else jp.tanh_interval(im.Interval(value.hi, value.hi))
    return im.Interval(max(-im.SCALE, low.lo), min(im.SCALE, high.hi))


def sigmoid_range(value):
    low = jp.sigmoid_interval(im.Interval(value.lo, value.lo))
    high = low if value.lo == value.hi else jp.sigmoid_interval(im.Interval(value.hi, value.hi))
    return im.Interval(max(0, low.lo), min(im.SCALE, high.hi))


def tanh(value):
    out = tanh_range(value.value)
    factor = im.ONE - jp.square(out)
    return jp.Jet(out, tuple(factor * g for g in value.gradient))


def sigmoid(value):
    out = sigmoid_range(value.value)
    factor = out * (im.ONE - out)
    return jp.Jet(out, tuple(factor * g for g in value.gradient))


def root_box(mean, noise, duration, alpha, beta, additive, check=lambda: None):
    """Enclose every root in the input box; never require a tiny root width."""
    tick("root_box_calls")
    need(duration.lower() > 0, "positive_duration")
    need(1 - duration.upper() * alpha.absolute().upper() >= jp.MIN_DENOMINATOR,
         "uniform_positive_residual_slope")
    offset = duration * (alpha.absolute() + beta.absolute() + additive.absolute())
    start_lo, start_hi = (mean - offset).lo, (mean + offset).hi
    noise_tanh = tanh_range(noise)

    def residual(integer):
        check()
        tick("root_residual_evaluations")
        value = im.Interval(integer, integer)
        return value - mean - duration * (alpha * tanh_range(value) +
                                          beta * noise_tanh + additive)

    # Only an upper-negative residual can advance the common lower bound.
    lower, search_hi = start_lo, start_hi
    for _ in range(ROOT_ROUNDS):
        middle = (lower + search_hi) // 2
        if residual(middle).hi < 0:
            lower = middle
        else:
            search_hi = middle
    # Only a lower-positive residual can reduce the common upper bound.
    search_lo, upper = start_lo, start_hi
    for _ in range(ROOT_ROUNDS):
        middle = (search_lo + upper) // 2
        if residual(middle).lo > 0:
            upper = middle
        else:
            search_lo = middle
    need(lower <= upper, "nonempty_wide_root_enclosure")
    return im.Interval(lower, upper)


class UniformAlgebra:
    """One derivative channel is d/dlambda along a saved shared step."""
    kind = "continuous_feature_and_step_rectangle"
    constant = staticmethod(jp.Jet.constant)
    tanh = staticmethod(tanh)
    sigmoid = staticmethod(sigmoid)

    def __init__(self, old, displacement, feature, time_span, check=lambda: None):
        self.old = tuple(map(exact, old))
        self.step = tuple(map(exact, displacement))
        need(len(self.old) == len(self.step) == 7, "seven_saved_parameters")
        need(all(v == 0 for v in self.step[4:]), "three_preferences_frozen")
        lo, hi = map(exact, feature)
        ta, tb = map(exact, time_span)
        need(-1 <= lo <= hi <= 1, "continuous_feature_domain")
        need(0 <= ta <= tb <= 1, "unit_saved_step_domain")
        self.feature, self.time = box(lo, hi), box(ta, tb)
        self.check, self.events = check, []

    def variable(self, value, index):
        need(type(index) is int and 0 <= index < 7, "parameter_index")
        need(exact(value) == self.old[index], "same_saved_shared_theta")
        value = point(self.old[index]) + self.time * point(self.step[index])
        derivative = point(self.step[index])
        if index == 0:
            value = self.feature * value
            derivative = self.feature * derivative
        return jp.Jet(value, (derivative,) + (im.ZERO,) * 6)

    def event(self, positive, negative, probability, duration_value, model, budget, identifier):
        self.check()
        tick("events")
        need(budget in (1, 2, 3), "original_remaining_budget")
        alpha, beta, additive = model
        duration = point(duration_value)
        fields = ((duration, F(29, 100), F(51, 100), "duration"),
                  (probability.value, F(7, 50), F(43, 50), "probability"),
                  (alpha.value, -F(31, 100), F(31, 100), "alpha"),
                  (beta.value, -F(13, 100), F(13, 100), "beta"),
                  (additive.value, -F(1, 25), F(1, 25), "additive"),
                  (positive.value, -F(5, 4), F(9, 4), "positive_child"),
                  (negative.value, -F(5, 4), F(9, 4), "negative_child"))
        for value, lo, hi, name in fields:
            jp.within(value, lo, hi, "uniform_" + name)
        one, h = jp.Jet.constant(1), jp.Jet.constant(duration)
        mean = probability * positive + (one - probability) * negative
        noise = jp.sqrt(probability * (one - probability) / h) * (positive - negative)
        value = root_box(mean.value, noise.value, duration, alpha.value, beta.value,
                         additive.value, self.check)
        ty, tz = tanh_range(value), tanh_range(noise.value)
        denominator = im.ONE - duration * alpha.value * (im.ONE - jp.square(ty))
        need(denominator.lower() >= jp.MIN_DENOMINATOR, "uniform_implicit_denominator")
        gradients = []
        for i in range(7):
            direct = alpha.gradient[i] * ty + beta.gradient[i] * tz
            direct = direct + beta.value * (im.ONE - jp.square(tz)) * noise.gradient[i]
            direct = direct + additive.gradient[i]
            gradients.append((mean.gradient[i] + duration * direct) / denominator)
        need(all(g.lo == g.hi == 0 for g in gradients[1:]), "only_direction_channel")
        out = jp.Jet(value, tuple(gradients))
        self.events.append(dict(history=identifier,remaining_budget=budget,
            value=value.record(),direction=gradients[0].record(),denominator=denominator.record()))
        return out
