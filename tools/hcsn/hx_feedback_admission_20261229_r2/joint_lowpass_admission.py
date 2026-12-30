"""Common weighted L1 admission for fixed HX binary readiness plus lowpass.

The declared modes are q'_jk = lambda_k * (R_j - q_jk), with R in {0,1},
q initially in [0,1], and y_j = sum_k alpha_jk q_jk. This is not the raw
theta convolution. All returned bounds are exact rational values; they do
not qualify floating-point evaluation of the stochastic process or HIA.
"""
from collections.abc import Sequence
from fractions import Fraction
import hashlib
import math
from numbers import Integral
from pathlib import Path

import numpy as np

from . import model as hx

PROFILE = "fixed-hx-binary-readiness-normalized-lowpass-v1"
INPUT_PROFILE = "bounded-lossless-binary64-v2"
HX_MODEL_SHA256 = "3a9e9b30dd006030c8cc89b680acd5b01426cbab2679bfcb38f09a14ee1594b2"
MAX_CELLS = 128
MAX_MODES = 256
RHO = Fraction(1, 2)
COLUMN_BOUND = Fraction(2, 5)


def _binary64(value):
    if isinstance(value, (bool, np.bool_, complex, np.complexfloating)):
        raise ValueError("supported real scalar required; bool and complex are rejected")
    if isinstance(value, Integral):
        original = Fraction(int(value))
    elif isinstance(value, Fraction):
        original = value
    elif isinstance(value, (float, np.floating)):
        if not np.isfinite(value):
            raise ValueError("finite binary64 numeric parameters required")
        numerator, denominator = value.as_integer_ratio()
        original = Fraction(int(numerator), int(denominator))
    else:
        raise ValueError("supported real scalar required; arbitrary float coercion is rejected")
    try:
        number = float(value)
    except (TypeError, ValueError, OverflowError) as error:
        raise ValueError("finite binary64 numeric parameters required") from error
    if not math.isfinite(number):
        raise ValueError("finite binary64 numeric parameters required")
    exact = Fraction(number)
    if exact != original:
        raise ValueError("lossy binary64 conversion is not permitted")
    return exact


def _length(value, name, minimum, maximum, dimensions):
    if (isinstance(value, (str, bytes, bytearray))
            or not isinstance(value, (Sequence, np.ndarray))):
        raise ValueError(f"{name} must be a finite indexable sequence or ndarray")
    if isinstance(value, np.ndarray) and value.ndim != dimensions:
        raise ValueError(f"{name} must have {dimensions} dimensions")
    try:
        size = len(value)
    except (TypeError, OverflowError) as error:
        raise ValueError(f"{name} must have a finite bounded length") from error
    if not minimum <= size <= maximum:
        raise ValueError(f"{name} length must be within [{minimum}, {maximum}]")
    return size


def joint_lowpass_admission(weights, rates, alpha, *, profile=PROFILE):
    """Admit final binary64 parameters under one explicitly bounded profile.

    Raises ValueError for an invalid or unsupported profile. No normalization,
    clipping, weight edit, or replacement of a nonpositive rate is performed.
    The common norm depends on rates/alpha, never on the admitted W. Its
    decay rate and weights remain Fraction even below/above binary64 range.
    Scalars must be Integral, Fraction, float or numpy.floating, exactly
    representable in binary64. Bool/complex and unsized iterables are rejected.
    All container lengths and shapes are checked before scalar conversion.
    """
    if profile != PROFILE:
        raise ValueError("unsupported profile; raw theta convolution is not lowpass")
    if hashlib.sha256(Path(hx.__file__).read_bytes()).hexdigest() != HX_MODEL_SHA256:
        raise ValueError("fixed HX source identity mismatch")
    if (hx.RECOVERY, hx.LIPSCHITZ, hx.TARGET_MARGIN) != (
        RHO, Fraction(2189, 1600), Fraction(1, 10)
    ):
        raise ValueError("unsupported HX admission constants")
    n = _length(weights, "weights", 1, MAX_CELLS, 2)
    modes = _length(rates, "rates", 1, MAX_MODES, 1)
    _length(alpha, "alpha", n, n, 2)
    for j in range(n):
        _length(weights[j], "weights row", n, n, 1)
        _length(alpha[j], "alpha row", modes, modes, 1)
    exact = tuple(tuple(_binary64(weights[i][j]) for j in range(n)) for i in range(n))
    lam = tuple(_binary64(rates[k]) for k in range(modes))
    mixing = tuple(tuple(_binary64(alpha[j][k]) for k in range(modes)) for j in range(n))
    base = hx.admission(exact, Fraction(1, 10))
    if not base["admitted"]:
        raise ValueError("fixed HX readiness column budget is not admitted")
    if any(rate <= 0 for rate in lam):
        raise ValueError("one through 256 strictly positive finite rates required")
    if any(any(value < 0 for value in row) or sum(row) != 1 for row in mixing):
        raise ValueError("each alpha row must be nonnegative and sum exactly to one")

    c = min(Fraction(1, 20), min(lam) / 20)
    v, residuals = [], []
    for row in mixing:
        lower = tuple(value * COLUMN_BOUND / (rate - c)
                      for value, rate in zip(row, lam))
        residual = RHO - c - sum(rate * value for rate, value in zip(lam, lower))
        if residual < Fraction(11, 380):
            raise ArithmeticError("common lowpass margin construction failed")
        v.append(tuple(value + residual / (2 * modes * rate)
                       for value, rate in zip(lower, lam)))
        residuals.append(residual)
    v = tuple(v)
    column = tuple(hx.LIPSCHITZ * value for value in base["column_l1"])
    readiness = tuple(RHO - c - sum(rate * value for rate, value in zip(lam, row))
                      for row in v)
    memory = tuple(tuple((rate - c) * value - coefficient * column[j]
                         for rate, value, coefficient in zip(lam, row, mixing[j]))
                   for j, row in enumerate(v))
    if (any(value <= 0 for row in v for value in row)
            or any(value <= 0 for value in readiness)
            or any(value <= 0 for row in memory for value in row)):
        raise ArithmeticError("joint weighted column inequalities failed")
    return {
        "schema": "hepta.hcsn.joint-lowpass-admission.v2",
        "admitted": True,
        "profile": profile,
        "input_profile": INPUT_PROFILE,
        "hx_model_sha256": HX_MODEL_SHA256,
        "weights": exact,
        "rates": lam,
        "alpha": mixing,
        "rho": RHO,
        "common_column_bound": COLUMN_BOUND,
        "c": c,
        "w": (Fraction(1),) * n,
        "v": v,
        "margins": {
            "construction_residual": tuple(residuals),
            "readiness_columns": readiness,
            "memory_columns": memory,
        },
        "scope": "Real-arithmetic common weighted L1 bound for the declared binary/lowpass process; not raw theta, HIA, or learning quality.",
    }


def json_record(value):
    """Return JSON-safe rational strings and metadata, never float diagnostics."""
    if isinstance(value, Fraction):
        return str(value)
    if isinstance(value, dict):
        return {key: json_record(item) for key, item in value.items()}
    if isinstance(value, (tuple, list)):
        return [json_record(item) for item in value]
    if value is None or isinstance(value, (str, int, bool)):
        return value
    raise TypeError("admission JSON contains unsupported non-exact metadata")
