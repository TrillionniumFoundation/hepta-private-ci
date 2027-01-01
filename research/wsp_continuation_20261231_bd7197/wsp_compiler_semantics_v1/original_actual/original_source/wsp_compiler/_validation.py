from __future__ import annotations

from numbers import Integral


def validate_positive_int(value: int, name: str) -> int:
    if isinstance(value, bool) or not isinstance(value, Integral) or value < 1:
        raise ValueError(f"{name} must be a positive integer, got {value!r}")
    return int(value)


def validate_width(width: int) -> int:
    return validate_positive_int(width, "width")


def integer_bounds(width: int, signed: bool) -> tuple[int, int]:
    if signed:
        return -(1 << (width - 1)), (1 << (width - 1)) - 1
    return 0, (1 << width) - 1


def validate_integer(value: int, width: int, signed: bool, name: str) -> int:
    if isinstance(value, bool) or not isinstance(value, Integral):
        raise ValueError(f"{name} must be an integer, got {value!r}")
    value = int(value)
    low, high = integer_bounds(width, signed)
    if value < low or value > high:
        kind = "signed" if signed else "unsigned"
        raise ValueError(
            f"{name}={value} is outside the {kind} {width}-bit range ({low}..{high})"
        )
    return value
