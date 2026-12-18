"""Registered compute-clock utility; physical budgets are separate integers."""
from fractions import Fraction
import math

KAPPA = math.log(2.0) / 32
UTILITY_RATE = 1.0 / 256
RIDGE = 1e-3
TRAIN_RISK_COUNT = 64
EVALUATION_RISKS = (0.0, 0.125, 1.0, 2.0)
EVALUATION_BUDGETS = (2, 4, 16)


def risk(eta):
    eta = float(eta)
    if not math.isfinite(eta) or not 0 <= eta <= 2:
        raise ValueError("Effective risk must be finite in [0,2]")
    return eta


def clock(calls):
    if type(calls) is not int or not 0 <= calls <= 16:
        raise ValueError("Compute duration must be physical batch NFE")
    exponent = -KAPPA * calls
    return math.exp(exponent), UTILITY_RATE * math.expm1(exponent) / KAPPA


def g(eta, reward):
    eta, reward = risk(eta), float(reward)
    if not math.isfinite(reward) or not -0.125 <= reward <= 1:
        raise ValueError("Reward exceeds the bounded return profile")
    return reward if eta == 0 else -math.expm1(-eta * reward) / eta


def outcome(calls, quality):
    quality = float(quality)
    if not math.isfinite(quality) or not 0 <= quality <= 1:
        raise ValueError("Complete whole-batch quality in [0,1] required")
    discount, reward = clock(calls)
    return reward + discount * quality


def project(value, eta):
    value, eta = float(value), risk(eta)
    if not math.isfinite(value):
        raise ValueError("Nonfinite critic prediction is not repaired")
    upper = 1.0
    if eta:
        exact = Fraction(15, 16) / Fraction.from_float(eta)
        upper = float(min(Fraction(1), exact))
        if Fraction.from_float(upper) > exact:
            upper = math.nextafter(upper, -math.inf)
    return max(-0.125, min(upper, value))


def continuation_target(eta, calls, child_return):
    discount, reward = clock(calls)
    return g(eta, reward) + discount * math.exp(-risk(eta) * reward) * g(
        risk(eta) * discount, child_return)
