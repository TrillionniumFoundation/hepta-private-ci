"""Validation shared by the finite readout scalar interfaces.

These are ordinary binary64 conversions, not exact or outward-rounded bounds.
Non-real inputs are rejected before conversion can discard information.
"""
from decimal import Decimal
import math
from numbers import Real
import numpy as np


def _finite_real(value, name):
    message = name + " must be a finite real scalar"
    if isinstance(value, (bool, np.bool_)):
        raise ValueError(message)
    if isinstance(value, np.ndarray):
        if value.ndim != 0 or value.dtype.kind not in "iuf":
            raise ValueError(message)
        value = value.item()
    if not isinstance(value, (Real, Decimal, np.integer, np.floating)):
        raise ValueError(message)
    try:
        result = float(value)
    except (TypeError, ValueError, OverflowError) as error:
        raise ValueError(message) from error
    if not math.isfinite(result):
        raise ValueError(message)
    return result


def _positive(value, name):
    result = _finite_real(value, name)
    if result <= 0:
        raise ValueError(name + " must be positive and finite")
    return result


def _nonnegative(value, name):
    result = _finite_real(value, name)
    if result < 0:
        raise ValueError(name + " must be a finite nonnegative scalar")
    return result
