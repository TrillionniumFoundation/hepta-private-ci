"""Independent 70-digit scalar moments; no import from the CE implementation."""
from fractions import Fraction
import mpmath as mp


def number(value):
    if isinstance(value, Fraction):
        return mp.mpf(value.numerator)/value.denominator
    if isinstance(value, float):
        numerator, denominator = value.as_integer_ratio()
        return mp.mpf(numerator)/denominator
    return mp.mpf(value)


def evaluate_law(eta, rows):
    with mp.workdps(70):
        if sum((Fraction(p) for p, _ in rows), Fraction(0)) != 1:
            raise ValueError("Independent mass is not exactly one")
        if any(p < 0 for p, _ in rows):
            raise ValueError("Independent negative probability")
        risk = number(eta)
        mean = mp.fsum(number(p)*number(x) for p, x in rows)
        if risk == 0:
            return {"ce": mean, "log_moment": mp.mpf(0), "mean": mean}
        moment = mp.fsum(number(p)*mp.exp(-risk*number(x)) for p, x in rows)
        logarithm = mp.log(moment)
        return {"ce": -logarithm/risk, "log_moment": logarithm, "mean": mean}


def tv_bound(eta, width, distance):
    with mp.workdps(70):
        eta, width, distance = map(number, (eta, width, distance))
        if eta == 0:
            return width*distance
        return mp.log1p(mp.expm1(eta*width)*distance)/eta
