"""Independent short-flow oracle: polynomial integration and explicit hidden paths."""
from fractions import Fraction
from functools import lru_cache
from itertools import product
from math import comb

MAX_OBSERVATIONS = 7


@lru_cache(maxsize=8192)
def moment(alpha, beta, successes, failures, upper_half):
    """Expand (1-x)^(beta+failures-1); do not use the forward ratio table."""
    u, v = alpha + successes, beta + failures
    lower, upper = (Fraction(1, 2), Fraction(1)) if upper_half else (Fraction(0), Fraction(1, 2))
    answer = sum((Fraction((-1) ** j * comb(v - 1, j), u + j) *
                  (upper ** (u + j) - lower ** (u + j))
                  for j in range(v)), Fraction())
    if answer <= 0:
        raise ArithmeticError("positive exact integral required")
    return answer


def enumerate_joint(observations, shapes):
    pa, pb, ha, hb = shapes
    n = len(observations)
    if n == 0:
        return {(-1, 0, 0): Fraction(1, 2), (1, 0, 0): Fraction(1, 2)}, 0
    scale = 2 * moment(pa, pb, 0, 0, True) * moment(ha, hb, 0, 0, False)
    joint = {}
    paths = 0
    for hidden in product((-1, 1), repeat=n):
        paths += 1
        flips = sum(hidden[i] != hidden[i - 1] for i in range(1, n))
        correct = sum(z == y for z, y in zip(hidden, observations))
        weight = (moment(pa, pb, correct, n - correct, True) *
                  moment(ha, hb, flips, n - 1 - flips, False) / scale)
        key = hidden[-1], flips, correct
        joint[key] = joint.get(key, Fraction()) + weight
    return joint, paths


def snapshot(observations, shapes=(1, 1, 1, 1)):
    if type(observations) is not tuple or len(observations) > MAX_OBSERVATIONS:
        raise ValueError("short immutable observation tuple required")
    if any(type(y) is not int or y not in (-1, 1) for y in observations):
        raise ValueError("binary exact observations required")
    if type(shapes) is not tuple or len(shapes) != 4 or any(
            type(x) is not int or not 1 <= x <= 8 for x in shapes):
        raise ValueError("bounded integer Beta shapes required")
    joint, paths = enumerate_joint(observations, shapes)
    plus_next, future_paths = enumerate_joint(observations + (1,), shapes)
    evidence = sum(joint.values(), Fraction())
    joint = {key: value / evidence for key, value in joint.items()}
    pa, pb, ha, hb = shapes
    t = len(observations)
    mean_p = mean_h = mean_pz = mean_hz = mean_ph = Fraction()
    for (sign, flips, correct), weight in joint.items():
        p = (moment(pa, pb, correct + 1, t - correct, True) /
             moment(pa, pb, correct, t - correct, True))
        h_trials = max(0, t - 1)
        h = (moment(ha, hb, flips + 1, h_trials - flips, False) /
             moment(ha, hb, flips, h_trials - flips, False))
        mean_p += weight * p
        mean_h += weight * h
        mean_pz += weight * p * sign
        mean_hz += weight * h * sign
        mean_ph += weight * p * h
    plus = sum((w for (z, _, _), w in joint.items() if z == 1), Fraction())
    mean_z = 2 * plus - 1
    return dict(joint=joint, evidence=evidence,
                forecast_plus=sum(plus_next.values(), Fraction()) / evidence,
                posterior_plus=plus, posterior_p_mean=mean_p, posterior_h_mean=mean_h,
                covariance_p_sign=mean_pz - mean_p * mean_z,
                covariance_h_sign=mean_hz - mean_h * mean_z,
                covariance_p_h=mean_ph - mean_p * mean_h,
                enumerated_paths=paths + future_paths)
