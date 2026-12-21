"""Conditional hold-segment model; no empirical or native execution claims."""

from fractions import Fraction


def _validate(q: Fraction, r: Fraction, horizon: int) -> None:
    if type(q) is not Fraction or type(r) is not Fraction:
        raise TypeError("rates must be exact Fraction values")
    if type(horizon) is not int or not 0 <= horizon <= 4096:
        raise ValueError("horizon must be an integer in [0, 4096]")
    if q < 0 or r < 0 or q + r > 1:
        raise ValueError("invalid categorical action rates")
    if any(x.bit_length() > 64 for v in (q, r) for x in (v.numerator, v.denominator)):
        raise ValueError("rate representation exceeds reference resource limit")


def retention(q: Fraction, r: Fraction, horizon: int) -> dict[str, Fraction]:
    """Zero-mean iid payloads, correct initial write, then true HOLD events."""
    _validate(q, r, horizon)
    s = q + r
    h = 1 - s
    if s == 0:
        empty = Fraction(0)
        correct_first = correct_latest = Fraction(1)
        mse_first = mse_latest = Fraction(0)
        native_calls = Fraction(5)
    else:
        survival = h**horizon
        empty = r / s * (1 - survival)
        correct_first = (1 - r) ** horizon
        correct_latest = survival
        mse_first = 2 * (1 - correct_first) - empty
        mse_latest = (r + 2 * q) / s * (1 - survival)
        native_calls = 5 + 2 * horizon * s + q * r / s * (
            horizon - (1 - survival) / s
        )
    return {
        "empty": empty,
        "correct_first": correct_first,
        "correct_latest": correct_latest,
        "mse_first_over_variance": mse_first,
        "mse_latest_over_variance": mse_latest,
        "native_calls": native_calls,
        "logical_work": horizon + 2 + 2 * native_calls,
    }
