"""Outward dyadic bounds for a fixed two-state model and an actual policy step."""
from fractions import Fraction
from math import isqrt


def ceil_div(numerator, denominator):
    if denominator <= 0:
        raise ValueError("Positive denominator required")
    return -((-numerator) // denominator)


class Bounds:
    def __init__(self, bits=32):
        if type(bits) is not int or not 3 <= bits <= 48:
            raise ValueError("Supported dyadic precision is 3..48 bits")
        self.bits, self.S = bits, 1 << bits

    def valid(self, interval):
        if len(interval) != 2 or any(type(v) is not int for v in interval) or interval[0] > interval[1]:
            raise ValueError("Ordered integer endpoints required")
        return interval

    def rational(self, numerator, denominator=1):
        return (numerator * self.S // denominator, ceil_div(numerator * self.S, denominator))

    def add(self, x, y):
        return (x[0] + y[0], x[1] + y[1])

    def subtract(self, x, y):
        return (x[0] - y[1], x[1] - y[0])

    def multiply(self, x, y):
        products = [a * b for a in x for b in y]
        return (min(products) // self.S, ceil_div(max(products), self.S))

    def scale(self, x, numerator, denominator=1):
        products = [v * numerator for v in x]
        return (min(products) // denominator, ceil_div(max(products), denominator))

    def intersect(self, x, y):
        result = (max(x[0], y[0]), min(x[1], y[1]))
        return self.valid(result)

    def mix(self, probability, success, failure):
        self.valid(probability)
        if probability[0] < 0 or probability[1] > self.S:
            raise ValueError("Mixture probability outside [0,1]")
        lower = [p * success[0] + (self.S - p) * failure[0] for p in probability]
        upper = [p * success[1] + (self.S - p) * failure[1] for p in probability]
        return (min(lower) // self.S, ceil_div(max(upper), self.S))

    def utility(self, reward, continuation, gamma):
        # beta=3/5 and |gamma|<=3/20 make phi(z) increasing on [-1,1].
        gn, gd = gamma.numerator, gamma.denominator
        denominator = 5 * gd * self.S
        def numerator(z):
            return 3 * gd * self.S * z + 5 * gn * z * z
        phi = (numerator(continuation[0]) // denominator,
               ceil_div(numerator(continuation[1]), denominator))
        return self.intersect(self.add(reward, phi), (-self.S, self.S))

    def continuation_derivative(self, z, gamma):
        gn, gd = gamma.numerator, gamma.denominator
        values = [3 * gd * self.S + 10 * gn * v for v in z]
        return (min(values) // (5 * gd), ceil_div(max(values), 5 * gd))


def validate_model(model, arithmetic):
    s = arithmetic.S
    if len(model["p0"]) != 2 or any(len(row) != 2 for row in model["p0"]):
        raise ValueError("Two states and actions required")
    for row in model["p0"]:
        for interval in row:
            arithmetic.valid(interval)
            if interval[0] < 0 or interval[1] > s:
                raise ValueError("Transition probability outside [0,1]")
    arithmetic.valid(model["mu0"])
    if model["mu0"][0] < 0 or model["mu0"][1] > s:
        raise ValueError("Initial probability outside [0,1]")
    if len(model["reward"]) != 2 or any(len(row) != 2 for row in model["reward"]) or len(model["terminal"]) != 2:
        raise ValueError("Malformed reward or terminal dimensions")
    for row in model["reward"]:
        for interval in row:
            arithmetic.valid(interval)
            if interval[0] < -s // 4 or interval[1] > s // 4:
                raise ValueError("Reward bound required for value invariant")
    for interval in model["terminal"]:
        arithmetic.valid(interval)
        if interval[0] < -s or interval[1] > s:
            raise ValueError("Terminal outside invariant value domain")


def value_gradient_box(model, theta_box, horizon, gamma, arithmetic=None):
    a = arithmetic or Bounds()
    if type(horizon) is not int or not 1 <= horizon <= 512:
        raise ValueError("Bounded positive horizon required")
    if not isinstance(gamma, Fraction) or abs(gamma) > Fraction(3, 20):
        raise ValueError("Exact bounded gamma required")
    validate_model(model, a)
    if len(theta_box) != 2:
        raise ValueError("Two policy parameters required")
    for theta in theta_box:
        a.valid(theta)
        if theta[0] < -(9 * a.S // 10) or theta[1] > 9 * a.S // 10:
            raise ValueError("Policy outside declared box")
    pi1 = [a.scale(a.add(theta, (a.S, a.S)), 1, 2) for theta in theta_box]
    values = model["terminal"][:]
    gradients = [[(0, 0), (0, 0)] for _ in range(2)]
    for _ in range(horizon):
        current, current_gradients = [], []
        for state in range(2):
            action_values = [a.mix(model["p0"][state][action], values[0], values[1]) for action in range(2)]
            z = a.mix(pi1[state], action_values[1], action_values[0])
            reward = a.mix(pi1[state], model["reward"][state][1], model["reward"][state][0])
            k = a.continuation_derivative(z, gamma)
            local = a.scale(a.add(a.subtract(model["reward"][state][1], model["reward"][state][0]),
                                 a.multiply(k, a.subtract(action_values[1], action_values[0]))), 1, 2)
            row = []
            for coordinate in range(2):
                action_gradients = [a.mix(model["p0"][state][action], gradients[0][coordinate], gradients[1][coordinate])
                                    for action in range(2)]
                propagated = a.multiply(k, a.mix(pi1[state], action_gradients[1], action_gradients[0]))
                row.append(a.add(local if coordinate == state else (0, 0), propagated))
            current.append(a.utility(reward, z, gamma)); current_gradients.append(row)
        values, gradients = current, current_gradients
    return {"value": a.mix(model["mu0"], values[0], values[1]),
            "gradient": [a.mix(model["mu0"], gradients[0][i], gradients[1][i]) for i in range(2)],
            "scale": a.S}


def actual_step_lower_bound(model, before, after, horizon, gamma, arithmetic=None):
    a = arithmetic or Bounds()
    if len(before) != 2 or len(after) != 2 or any(type(v) is not int for v in list(before) + list(after)):
        raise ValueError("Actual represented two-coordinate endpoints required")
    rectangle = [(min(x, y), max(x, y)) for x, y in zip(before, after)]
    enclosed = value_gradient_box(model, rectangle, horizon, gamma, a)
    delta = [y - x for x, y in zip(before, after)]
    numerator = sum((interval[0] if d >= 0 else interval[1]) * d
                    for interval, d in zip(enclosed["gradient"], delta))
    return {"gain_lower_numerator": numerator, "gain_lower_denominator": a.S * a.S,
            "path_gradient_box": enclosed["gradient"], "actual_delta_q32": delta, "scale": a.S}


def radius_units(count, arithmetic=None, log_upper=22):
    a = arithmetic or Bounds()
    if type(count) is not int or count < 0 or type(log_upper) is not int or log_upper <= 0:
        raise ValueError("Nonnegative count and positive integer log bound required")
    if count == 0:
        return a.S
    target = ceil_div(log_upper * a.S * a.S, 2 * count)
    root = isqrt(target)
    if root * root < target:
        root += 1
    return min(a.S, root)


def bernoulli_interval(successes, count, arithmetic=None, log_upper=22):
    a = arithmetic or Bounds()
    if type(successes) is not int or type(count) is not int or not 0 <= successes <= count:
        raise ValueError("Valid Bernoulli counts required")
    if count == 0:
        return (0, a.S)
    center = a.rational(successes, count)
    radius = radius_units(count, a, log_upper)
    return a.intersect((center[0] - radius, center[1] + radius), (0, a.S))


def signed_feedback_interval(successes, count, arithmetic=None, log_upper=22):
    # Observations are exactly +/- 1/5, not arbitrary continuous rewards.
    a = arithmetic or Bounds()
    probability = bernoulli_interval(successes, count, a, log_upper)
    return a.scale(a.subtract(a.scale(probability, 2), (a.S, a.S)), 1, 5)
